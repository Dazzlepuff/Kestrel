"""Proxmox-side controller for the verified portable Kestrel ML package."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import threading
import time
import uuid


def guest(code, timeout=30):
    result = subprocess.run(['qm', 'guest', 'exec', '201', '--timeout', str(timeout),
        '--', '/usr/bin/python3', '-c', code], check=True, stdout=subprocess.PIPE, text=True)
    status = json.loads(result.stdout)
    if not status.get('exited') or status.get('exitcode') != 0:
        raise RuntimeError(status.get('err-data') or status.get('out-data') or 'Guest command failed')
    return status.get('out-data', '').strip()


def read_status(work):
    return json.loads(guest("from pathlib import Path; p=Path(" + repr(work + '/status.json')
        + "); print(p.read_text() if p.exists() else '{}')"))


def main(archive, expected):
    if os.geteuid() != 0 or not Path('/etc/pve/qemu-server/201.conf').is_file():
        raise RuntimeError('Run this controller in the existing Proxmox node Shell')
    vm_config = subprocess.check_output(['qm', 'config', '201'], text=True)
    if '\nname: kestrel\n' not in '\n' + vm_config or 'bridge=vmbr1' not in vm_config:
        raise RuntimeError('VM 201 does not match the verified Kestrel VM')
    with archive.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
            raise ValueError('The uploaded payload SHA-256 did not match')
    with tarfile.open(archive) as package:
        manifest = json.load(package.extractfile('deployment-manifest.json'))
    release = manifest['release']
    installer = manifest.get('guest_installer', 'scripts/deploy_ml_guest.py')
    if installer not in {'scripts/deploy_ml_guest.py', 'scripts/deploy_dashboard_guest.py'}:
        raise ValueError('Unexpected guest installer')
    label = 'Dashboard update' if installer.endswith('deploy_dashboard_guest.py') else 'ML and database lookup'
    if not re.fullmatch(r'[0-9A-Za-z-]+', release):
        raise ValueError('Invalid release identifier')
    work = '/opt/kestrel/.ml-deploy/' + release
    current = read_status(work)
    if current.get('phase') == 'failed':
        raise RuntimeError('This attempt previously failed; inspect ' + work + '/install.log in VM 201')
    if not current:
        token = uuid.uuid4().hex

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.client_address[0] != '10.10.10.200' or self.path != '/' + token:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header('Content-Length', str(archive.stat().st_size))
                self.end_headers()
                with archive.open('rb') as source:
                    shutil.copyfileobj(source, self.wfile, 1024 * 1024)

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(('10.10.10.2', 0), Handler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        settings = {'work': work, 'sha256': expected, 'release': release, 'installer': installer,
                    'url': 'http://10.10.10.2:' + str(server.server_port) + '/' + token}
        setup = '''import hashlib,json,os,shutil,subprocess,tarfile
from pathlib import Path
from urllib.request import urlopen
settings=SETTINGS
work=Path(settings['work'])
work.mkdir(parents=True,exist_ok=True,mode=0o700)
archive=work/'payload.tar'
with urlopen(settings['url'],timeout=300) as source, archive.open('wb') as target:
 shutil.copyfileobj(source,target,1024*1024)
archive.chmod(0o600)
with archive.open('rb') as source:
 if hashlib.file_digest(source,'sha256').hexdigest()!=settings['sha256']:
  raise ValueError('Guest payload checksum failed')
payload=work/'payload'
payload.mkdir(mode=0o700,exist_ok=True)
with tarfile.open(archive) as package:
 for member in package.getmembers():
  destination=(payload/member.name).resolve()
  if not destination.is_relative_to(payload) or not (member.isfile() or member.isdir()):
   raise ValueError('Unsafe package member')
  if member.isdir():
   destination.mkdir(parents=True,exist_ok=True)
  else:
   destination.parent.mkdir(parents=True,exist_ok=True)
   with package.extractfile(member) as source,destination.open('wb') as target:
    shutil.copyfileobj(source,target,1024*1024)
   destination.chmod(0o644)
(work/'status.json').write_text(json.dumps({'phase':'starting'}))
subprocess.run(['systemd-run','--collect','--unit=kestrel-ml-deploy-'+settings['release'],
 '--property=Type=exec','--property=StandardOutput=append:'+str(work/'install.log'),
 '--property=StandardError=append:'+str(work/'install.log'),
 '/usr/bin/python3','-u',str(payload/settings['installer']),'--payload',str(payload)],check=True)
print('Offline package verified in VM 201; deployment started.')
'''.replace('SETTINGS', repr(settings))
        try:
            print('Transferring the verified package over the private LAN...', flush=True)
            print(guest(setup, timeout=600), flush=True)
        finally:
            server.shutdown()
            server.server_close()

    print('Deployment runs independently of this SSH session. Monitoring progress...', flush=True)
    previous = None
    last_message = 0
    deadline = time.monotonic() + 3600
    while time.monotonic() < deadline:
        status = read_status(work)
        phase = status.get('phase', 'starting')
        if phase != previous or time.monotonic() - last_message >= 45:
            print('Kestrel ' + label + ': ' + phase, flush=True)
            previous, last_message = phase, time.monotonic()
        if phase == 'complete':
            print(json.dumps(status, indent=2), flush=True)
            # The expanded database and CPU inference need a larger guest check window.
            with tarfile.open(archive) as package:
                updated_check = package.extractfile('scripts/check_portable_host.py').read()
            tool = Path('/usr/local/sbin/kestrel-demo-check')
            tool.write_bytes(updated_check)
            tool.chmod(0o755)
            subprocess.run(['/usr/local/sbin/kestrel-demo-check'], check=True)
            print(label + ' deployment passed.', flush=True)
            return
        if phase == 'failed':
            print(guest('from pathlib import Path; print("".join(Path(' + repr(work + '/install.log')
                + ').read_text().splitlines(keepends=True)[-60:]))'), flush=True)
            raise RuntimeError(json.dumps(status))
        time.sleep(10)
    raise RuntimeError('Monitoring timed out; deployment may still be running. Check VM 201: ' + work)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args()
    main(args.archive.resolve(), args.sha256)
