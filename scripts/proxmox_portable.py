#!/usr/bin/python3
"""Stage the verified standalone Kestrel host, with a timed cutover rollback."""
import argparse
import json
import os
from pathlib import Path
import re
import select
import socket
import struct
import subprocess
import time

STATE = Path('/var/lib/kestrel-portability')
INTERFACES = Path('/etc/network/interfaces')
HOSTS = Path('/etc/hosts')
RESOLVER = Path('/etc/resolv.conf')
OLD_ADDRESS = '192.168.0.67/24'
NEW_ADDRESS = '10.10.10.2/24'
TIMER = 'kestrel-portability-rollback'


def interface_block(text, name):
    blocks = list(re.finditer(r'^iface ' + re.escape(name) + r' inet \S+\n(?:[ \t]+[^\n]*\n|\n)*', text, re.M))
    if len(blocks) != 1:
        raise ValueError('Expected exactly one IPv4 stanza for ' + name)
    return blocks[0]


def network_config(original, final=False):
    """Keep bridge ports and unrelated stanzas; move only host IPv4 settings."""
    wan = interface_block(original, 'vmbr0')
    lan = interface_block(original, 'vmbr1')
    if ('address 192.168.0.67/24' not in wan.group()
            or 'gateway 192.168.0.2' not in wan.group()
            or 'bridge-ports nic0' not in wan.group()
            or 'bridge-ports enx00051b6736ec' not in lan.group()
            or not lan.group().startswith('iface vmbr1 inet manual\n')):
        raise ValueError('Host differs from the verified Kestrel topology')
    replacement = lan.group().replace('iface vmbr1 inet manual\n',
        'iface vmbr1 inet static\n\taddress 10.10.10.2/24\n'
        + ('\tgateway 10.10.10.1\n' if final else ''), 1)
    result = original[:lan.start()] + replacement + original[lan.end():]
    if final:
        wan = interface_block(result, 'vmbr0')
        replacement = re.sub(r'^\s*(?:address|gateway) [^\n]+\n', '', wan.group(), flags=re.M)
        replacement = replacement.replace('iface vmbr0 inet static\n', 'iface vmbr0 inet manual\n', 1)
        replacement = replacement.rstrip() + '\n\tpost-up /usr/sbin/sysctl -q -w net.ipv6.conf.vmbr0.disable_ipv6=1\n\n'
        result = result[:wan.start()] + replacement + result[wan.end():]
    return result


def host_config(original):
    lines = []
    found = False
    for line in original.splitlines():
        fields = line.split('#', 1)[0].split()
        if fields and ('pve' in fields[1:] or 'pve.home' in fields[1:]):
            if fields[0] != '192.168.0.67':
                raise ValueError('Unexpected existing hostname address')
            found = True
            lines.append('10.10.10.2 pve.home pve')
        else:
            lines.append(line)
    if not found:
        raise ValueError('Expected the existing Proxmox hostname mapping')
    return '\n'.join(lines) + '\n'


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def write(path, value, mode=0o644):
    temporary = path.with_name(path.name + '.kestrel-tmp')
    temporary.write_text(value)
    temporary.chmod(mode)
    temporary.replace(path)


def save(state):
    write(STATE / 'state.json', json.dumps(state, indent=2) + '\n', 0o600)


def load():
    return json.loads((STATE / 'state.json').read_text())


def address_present(address, device):
    data = json.loads(subprocess.check_output(['ip', '-j', '-4', 'addr', 'show', 'dev', device]))
    return any(item['local'] == address.split('/')[0] for link in data for item in link['addr_info'])


def probe_address():
    mac = bytes.fromhex(Path('/sys/class/net/vmbr1/address').read_text().strip().replace(':', ''))
    target = socket.inet_aton('10.10.10.2')
    packet = b'\xff' * 6 + mac + b'\x08\x06' + struct.pack('!HHBBH', 1, 0x800, 6, 4, 1)
    packet += mac + b'\x00' * 4 + b'\x00' * 6 + target
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x806)) as sock:
        sock.bind(('vmbr1', 0))
        for _ in range(3):
            sock.send(packet)
            deadline = time.monotonic() + 1
            while time.monotonic() < deadline:
                if not select.select([sock], [], [], max(0, deadline - time.monotonic()))[0]:
                    break
                reply = sock.recv(2048)
                if len(reply) >= 42 and reply[22:28] != mac:
                    if reply[28:32] == target or (reply[28:32] == b'\x00' * 4 and reply[38:42] == target):
                        raise RuntimeError('Portable management address is already in use')


def stage():
    if (STATE / 'state.json').exists():
        state = load()
        if state['phase'] == 'staged':
            if INTERFACES.read_text() != state['staged_interfaces'] or not address_present(NEW_ADDRESS, 'vmbr1'):
                raise RuntimeError('Staged network configuration differs from the saved state')
            state['final_interfaces'] = network_config(state['original_interfaces'], final=True)
            state.setdefault('original_wan_ipv6_disabled', Path('/proc/sys/net/ipv6/conf/vmbr0/disable_ipv6').read_text().strip())
            save(state)
        print('Existing portability state:', state['phase'])
        return
    if RESOLVER.is_symlink():
        raise RuntimeError('Resolver file is managed by another service; review first')
    original = INTERFACES.read_text()
    staged = network_config(original)
    final = network_config(original, final=True)
    hosts = HOSTS.read_text()
    final_hosts = host_config(hosts)
    if address_present(NEW_ADDRESS, 'vmbr1'):
        raise RuntimeError('Unmanaged portable address already exists')
    probe_address()
    STATE.mkdir(mode=0o700, exist_ok=True)
    STATE.chmod(0o700)
    state = {'phase': 'staged', 'original_interfaces': original, 'staged_interfaces': staged,
        'final_interfaces': final, 'original_hosts': hosts, 'final_hosts': final_hosts,
        'original_resolver': RESOLVER.read_text(),
        'original_wan_ipv6_disabled': Path('/proc/sys/net/ipv6/conf/vmbr0/disable_ipv6').read_text().strip(),
        'created_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    save(state)
    write(INTERFACES, staged)
    run('ip', 'addr', 'add', NEW_ADDRESS, 'dev', 'vmbr1')
    print('Staged 10.10.10.2; home management address and default route remain active.')


def rollback():
    state = load()
    write(INTERFACES, state['staged_interfaces'])
    write(HOSTS, state['original_hosts'])
    write(RESOLVER, state['original_resolver'])
    if not address_present(OLD_ADDRESS, 'vmbr0'):
        run('ip', 'addr', 'add', OLD_ADDRESS, 'dev', 'vmbr0')
    if not address_present(NEW_ADDRESS, 'vmbr1'):
        run('ip', 'addr', 'add', NEW_ADDRESS, 'dev', 'vmbr1')
    run('ip', 'route', 'replace', 'default', 'via', '192.168.0.2', 'dev', 'vmbr0')
    run('/usr/sbin/sysctl', '-q', '-w', 'net.ipv6.conf.vmbr0.disable_ipv6=' + state.get('original_wan_ipv6_disabled', '0'))
    state['phase'] = 'staged'
    save(state)
    print('Restored home management; portable-side address remains available.')


def auto_rollback():
    if load()['phase'] == 'awaiting_confirmation':
        rollback()
    else:
        print('No unconfirmed cutover remains; automatic rollback skipped.')


def check_gateway():
    # Local DNS is explicitly allowed; upstream-isolation rules need not allow ping.
    with socket.create_connection(('10.10.10.1', 53), timeout=3):
        pass


def commit():
    state = load()
    if state['phase'] != 'staged' or INTERFACES.read_text() != state['staged_interfaces']:
        raise RuntimeError('Stage is missing or the network configuration changed since staging')
    check_gateway()
    run('curl', '--fail', '--silent', '--max-time', '5', 'http://127.0.0.1:13000/healthz')
    unit = TIMER + '-' + str(int(time.time()))
    state['rollback_unit'] = unit
    save(state)
    run('systemd-run', '--collect', '--unit=' + unit, '--on-active=5min', '/usr/local/sbin/kestrel-proxmox-portable', 'auto-rollback')
    try:
        write(INTERFACES, state['final_interfaces'])
        write(HOSTS, state['final_hosts'])
        write(RESOLVER, 'search home.arpa\nnameserver 10.10.10.1\n')
        run('/usr/sbin/sysctl', '-q', '-w', 'net.ipv6.conf.vmbr0.disable_ipv6=1')
        run('ip', 'route', 'replace', 'default', 'via', '10.10.10.1', 'dev', 'vmbr1')
        run('ip', 'addr', 'del', OLD_ADDRESS, 'dev', 'vmbr0')
        state['phase'] = 'awaiting_confirmation'
        save(state)
    except Exception:
        rollback()
        raise
    print('\nPortable configuration applied. Refresh https://10.10.10.2:8006 on the demo laptop.')
    print('Within five minutes, run: /usr/local/sbin/kestrel-proxmox-portable confirm')


def confirm():
    state = load()
    if state['phase'] != 'awaiting_confirmation':
        raise RuntimeError('No cutover is awaiting confirmation')
    if address_present(OLD_ADDRESS, 'vmbr0') or not address_present(NEW_ADDRESS, 'vmbr1'):
        raise RuntimeError('Expected private management address and no home-side IPv4')
    check_gateway()
    run('curl', '--fail', '--silent', '--max-time', '5', 'http://127.0.0.1:13000/healthz')
    run('systemctl', 'stop', state['rollback_unit'] + '.timer')
    state['phase'] = 'confirmed'
    save(state)
    print('\nPortable cutover confirmed; rollback timer cancelled.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['stage', 'commit', 'confirm', 'rollback', 'auto-rollback', 'status'])
    action = parser.parse_args().action
    if os.geteuid() != 0 or socket.gethostname() != 'pve':
        raise SystemExit('Run as root on the verified standalone pve host')
    if Path('/etc/pve/corosync.conf').exists():
        raise SystemExit('Clustered hosts require a separate migration plan')
    if action == 'status':
        print('Portability phase:', load()['phase'] if (STATE/'state.json').exists() else 'not staged')
        run('ip', '-br', 'addr')
        run('ip', 'route')
    else:
        import fcntl
        STATE.mkdir(mode=0o700, exist_ok=True)
        STATE.chmod(0o700)
        with (STATE / 'operation.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            globals()[action.replace('-', '_')]()


if __name__ == '__main__':
    main()
