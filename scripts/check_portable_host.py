#!/usr/bin/python3
"""Run on Proxmox: show local readiness separately from venue Internet."""
import json
from pathlib import Path
import subprocess


def main():
    state=Path('/var/lib/kestrel-portability/state.json')
    print('Network phase:',json.loads(state.read_text())['phase'] if state.exists() else 'not staged',flush=True)
    for guest in ['200','201']:
        subprocess.run(['qm','status',guest],check=True)
    subprocess.run(['curl','--fail','--silent','--max-time','5','http://127.0.0.1:13000/healthz'],check=True)
    result=subprocess.run(['qm','guest','exec','201','--timeout','120','--',
        '/usr/bin/python3','/opt/kestrel/scripts/check_portable_guest.py'],stdout=subprocess.PIPE,check=True)
    status=json.loads(result.stdout)
    print(status.get('out-data',''),end='',flush=True)
    if not status.get('exited') or status.get('exitcode')!=0:
        raise SystemExit(status.get('err-data','Guest health check did not finish successfully'))
    internet=subprocess.run(['curl','--fail','--silent','--max-time','8','https://example.com/'],stdout=subprocess.DEVNULL)
    print('Venue Internet:', 'available' if internet.returncode==0 else 'unavailable; local readiness passed')


if __name__ == '__main__':
    main()
