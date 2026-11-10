"""Build a small dashboard update using the CPU runtime already on the VM."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import tarfile
import zipfile

from build_ml_package import ROOT, digest, source_paths


def build(output):
    release = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-dashboard'
    folder = output / ('kestrel-dashboard-' + release)
    payload = folder / 'payload-build'
    payload.mkdir(parents=True, exist_ok=False)
    names = source_paths()
    for name in names:
        target = payload / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
        if target.suffix in {'.py', '.sh', '.ps1', '.php', '.md', '.txt', '.yaml', '.yml'}:
            target.write_bytes(target.read_bytes().replace(b'\r\n', b'\n'))
    manifest = {'release': release, 'guest_installer': 'scripts/deploy_dashboard_guest.py',
                'source_files': names, 'files': {
                    name: {'sha256': digest(payload / name), 'bytes': (payload / name).stat().st_size}
                    for name in names}}
    (payload / 'deployment-manifest.json').write_text(json.dumps(manifest, indent=2))
    archive = folder / (folder.name + '.tar')
    with tarfile.open(archive, 'w') as package:
        for path in sorted(payload.rglob('*')):
            if path.is_file():
                package.add(path, arcname=path.relative_to(payload).as_posix(), recursive=False)
    controller = folder.name + '-host.py'
    shutil.copyfile(ROOT / 'scripts/deploy_ml_host.py', folder / controller)
    shutil.copyfile(ROOT / 'scripts/Deploy-KestrelML.ps1', folder / 'Update-KestrelDashboard.ps1')
    config = {'release': release, 'payload': archive.name, 'sha256': digest(archive), 'controller': controller}
    (folder / 'deployment.json').write_text(json.dumps(config, indent=2))
    (folder / 'START-HERE.txt').write_text('''Connect the Windows laptop to Omada Wi-Fi.
Extract all files and open PowerShell in this folder. Run:
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Update-KestrelDashboard.ps1

Enter the Proxmox root password locally when prompted. Wait for:
Dashboard update deployment passed.

The update reuses the installed CPU model runtime, keeps existing model/data
mounts and credentials, backs up the database/configuration, and tests the
candidate before activation. Model weights and collected traffic are not
included in this ZIP. The dashboard still needs your separate SSH tunnel.
''')
    result = folder.with_suffix('.zip')
    with zipfile.ZipFile(result, 'w', compression=zipfile.ZIP_DEFLATED) as package:
        for name in [archive.name, controller, 'deployment.json', 'START-HERE.txt',
                     'Update-KestrelDashboard.ps1']:
            package.write(folder / name, arcname=name)
    print(json.dumps({'zip': str(result.resolve()), 'bytes': result.stat().st_size, **config}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '.local/dashboard-packages')
    args = parser.parse_args()
    build(args.output.resolve())
