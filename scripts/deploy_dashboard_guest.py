"""Apply a small offline app update while retaining installed classifier assets."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.deploy_ml_guest import APP, digest, run, update_env


def main(payload):
    status = payload.parent / 'status.json'

    def phase(name, **details):
        record = {'phase': name, 'time': time.time(), **details}
        temporary = status.with_suffix('.tmp')
        temporary.write_text(json.dumps(record))
        temporary.replace(status)
        print(json.dumps(record), flush=True)

    backup = None
    applied = False
    lock = None
    try:
        if os.geteuid() != 0 or not (APP / '.env').is_file():
            raise RuntimeError('Run on the existing Kestrel VM as root')
        lock = (APP / '.ml-deploy.lock').open('w')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = json.loads((payload / 'deployment-manifest.json').read_text())
        release = manifest['release']
        phase('verifying-update')
        for name, record in manifest['files'].items():
            current = (payload / name).resolve()
            if not current.is_relative_to(payload) or digest(current) != record['sha256']:
                raise RuntimeError('Invalid update file: ' + name)
        if shutil.disk_usage(APP).free < 1024**3:
            raise RuntimeError('At least 1 GiB of free disk space is needed for a backup')
        config = json.loads(run('docker', 'compose', 'config', '--format', 'json', capture=True))
        if config.get('name') != 'kestrel':
            raise RuntimeError('Unexpected Compose project')
        web_id = run('docker', 'compose', 'ps', '-q', 'web', capture=True)
        web = json.loads(run('docker', 'inspect', web_id, capture=True))[0]
        original_volume = next(m['Name'] for m in web['Mounts'] if m['Destination'] == '/state')
        model_mount = next(m['Source'] for m in web['Mounts'] if m['Destination'] == '/models/selected')
        old_tag = 'kestrel:before-dashboard-' + release
        image = 'kestrel:dashboard-' + release
        run('docker', 'image', 'tag', web['Image'], old_tag)
        backup = APP / 'backups' / ('before-dashboard-' + release)
        backup.mkdir(parents=True, exist_ok=False, mode=0o700)
        shutil.copy2(APP / '.env', backup / '.env')
        (backup / '.env').chmod(0o600)
        for name in manifest['source_files']:
            current = APP / name
            if current.is_symlink():
                raise RuntimeError('Unexpected source symlink: ' + name)
            if current.is_file():
                destination = backup / 'source' / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(current, destination)

        phase('building-offline-dashboard-image')
        run('docker', 'build', '--network=none', '--pull=false', '--build-arg',
            'KESTREL_BASE_IMAGE=' + old_tag, '-f', str(payload / 'deploy/Dockerfile.dashboard'),
            '-t', image, str(payload))
        phase('testing-update')
        run('docker', 'run', '--rm', '--network=none', '--memory=768m',
            '--mount', 'type=bind,source=' + str(payload / 'tests') + ',target=/app/tests,readonly',
            '--mount', 'type=bind,source=' + str(payload / 'notebooks') + ',target=/app/notebooks,readonly',
            image, 'python', 'scripts/test_runtime.py')
        run('docker', 'run', '--rm', '--network=none', '--memory=768m',
            '--mount', 'type=bind,source=' + model_mount + ',target=/models/selected,readonly',
            '-e', 'KESTREL_MODEL_BUNDLE=/models/selected', image,
            'python', 'scripts/check_classifier_assets.py')

        phase('backing-up-database')
        temporary_backup = '/state/dashboard-backup-' + release + '.sqlite3'
        code = "import sqlite3; from contextlib import closing; "
        code += "source=sqlite3.connect('/state/kestrel.sqlite3'); "
        code += 'target=sqlite3.connect(' + repr(temporary_backup) + '); '
        code += 'source.backup(target); target.close(); source.close()'
        run('docker', 'compose', 'exec', '-T', 'web', 'python', '-c', code)
        run('docker', 'compose', 'cp', 'web:' + temporary_backup, str(backup / 'database.sqlite3'))
        (backup / 'database.sqlite3').chmod(0o600)
        run('docker', 'compose', 'exec', '-T', 'web', 'python', '-c',
            'from pathlib import Path; Path(' + repr(temporary_backup) + ').unlink()')

        phase('activating-dashboard')
        applied = True
        for name in manifest['source_files']:
            destination = APP / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(payload / name, destination)
            os.chown(destination, 1000, 1000)
        update_env(APP / '.env', {'KESTREL_IMAGE_TAG': 'dashboard-' + release})
        run('docker', 'compose', 'up', '--no-build', '-d', '--wait', '--wait-timeout', '120')
        new_id = run('docker', 'compose', 'ps', '-q', 'web', capture=True)
        new_web = json.loads(run('docker', 'inspect', new_id, capture=True))[0]
        if not any(m.get('Name') == original_volume and m['Destination'] == '/state'
                   for m in new_web['Mounts']):
            raise RuntimeError('Persistent database volume changed')
        phase('checking-dashboard-and-dns')
        run('docker', 'compose', 'exec', '-T', 'web', 'python', 'scripts/check_dashboard_filter.py')
        run('/usr/bin/python3', str(APP / 'scripts/check_portable_guest.py'))
        phase('complete', image=image, backup=str(backup), classifier_assets='retained',
              settings_menu='removed', unknown_filter='ok')
    except Exception as error:
        rollback_error = None
        if applied:
            try:
                for current in (backup / 'source').rglob('*'):
                    if current.is_file():
                        shutil.copy2(current, APP / current.relative_to(backup / 'source'))
                shutil.copy2(backup / '.env', APP / '.env')
                run('docker', 'compose', 'up', '--no-build', '-d', '--wait', '--wait-timeout', '120')
            except Exception as failure:
                rollback_error = str(failure)
        phase('failed', error=str(error), rollback_error=rollback_error)
        raise
    finally:
        if lock:
            lock.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', type=Path, required=True)
    args = parser.parse_args()
    main(args.payload.resolve())
