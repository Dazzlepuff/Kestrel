"""Install a verified offline classifier release on the existing Ubuntu VM.

Invoked by deploy_ml_host.py through the Proxmox guest agent. No network
configuration or VM resources are changed. Secrets stay in the existing .env.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import time


APP = Path('/opt/kestrel')


def run(*args, capture=False, cwd=APP, data=None):
    result = subprocess.run(args, cwd=cwd, input=data, text=True,
                            stdout=subprocess.PIPE if capture else None, check=True)
    return result.stdout.strip() if capture else None


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def update_env(path, values):
    original = path.stat()
    lines = path.read_text().splitlines()
    remaining = dict(values)
    updated = []
    for line in lines:
        key = line.split('=', 1)[0].strip()
        if key in values:
            if key in remaining:
                updated.append(key + '=' + remaining.pop(key))
        else:
            updated.append(line)
    updated.extend(key + '=' + value for key, value in remaining.items())
    temporary = path.with_name(path.name + '.ml-new')
    temporary.write_text('\n'.join(updated) + '\n')
    temporary.chmod(0o600)
    os.chown(temporary, original.st_uid, original.st_gid)
    temporary.replace(path)


def main(payload):
    import fcntl

    status = payload.parent / 'status.json'

    def phase(name, **details):
        record = {'phase': name, 'time': time.time(), **details}
        temporary = status.with_suffix('.tmp')
        temporary.write_text(json.dumps(record))
        temporary.replace(status)
        print(json.dumps(record), flush=True)

    lock = None
    backup = None
    stopped = False
    applied = False
    retention_active = False
    try:
        if os.geteuid() != 0 or not (APP / 'compose.yaml').is_file() or not (APP / '.env').is_file():
            raise RuntimeError('Run as root on the existing Kestrel VM')
        addresses = json.loads(run('ip', '-4', '-j', 'address', capture=True))
        if not any(info.get('local') == '10.10.10.200'
                   for interface in addresses for info in interface.get('addr_info', [])):
            raise RuntimeError('This guest does not have the verified Kestrel address')
        lock = (APP / '.ml-deploy.lock').open('w')
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest = json.loads((payload / 'deployment-manifest.json').read_text())
        release = manifest['release']
        if not re.fullmatch(r'[0-9A-Za-z-]+', release):
            raise ValueError('Invalid release identifier')
        phase('verifying-package')
        for name, record in manifest['files'].items():
            target = (payload / name).resolve()
            if not target.is_relative_to(payload) or target.is_symlink():
                raise ValueError('Unsafe package path')
            if target.stat().st_size != record['bytes'] or digest(target) != record['sha256']:
                raise ValueError('Package file did not match manifest: ' + name)
        if shutil.disk_usage(APP).free < 4 * 1024**3:
            raise RuntimeError('At least 4 GiB of free space is required before deployment')

        config = json.loads(run('docker', 'compose', 'config', '--format', 'json', capture=True))
        if config.get('name') != 'kestrel':
            raise RuntimeError('Unexpected Compose project; refusing to change volumes')
        web_id = run('docker', 'compose', 'ps', '-q', 'web', capture=True)
        collector_id = run('docker', 'compose', 'ps', '-q', 'collector', capture=True)
        if not web_id or not collector_id:
            raise RuntimeError('Both existing Kestrel services must be running before deployment')

        def inspect(identifier):
            return json.loads(run('docker', 'inspect', identifier, capture=True))[0]

        web = inspect(web_id)
        collector = inspect(collector_id)
        volumes = [next(m['Name'] for m in item['Mounts']
                        if m['Destination'] == '/state' and m['Type'] == 'volume')
                   for item in [web, collector]]
        old_image = web['Image']
        old_tag = 'kestrel:before-ml-' + release
        new_image = 'kestrel:ml-' + release
        run('docker', 'image', 'tag', old_image, old_tag)
        backup = APP / 'backups' / ('before-ml-' + release)
        backup.mkdir(mode=0o700, parents=True, exist_ok=False)
        for name in ['.env', 'compose.yaml', 'compose.ml.yaml']:
            if (APP / name).exists():
                shutil.copy2(APP / name, backup / name)
        (backup / '.env').chmod(0o600)
        # Save every source/config file that will be replaced for app rollback.
        for name in manifest['source_files']:
            current = APP / name
            if current.is_symlink():
                raise RuntimeError('Refusing to replace a source symlink: ' + name)
            if current.is_file():
                destination = backup / 'source' / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(current, destination)
        (backup / 'release.json').write_text(json.dumps({
            'old_image': old_image, 'old_tag': old_tag, 'new_image': new_image,
            'database_volume': volumes[0], 'spool_volume': volumes[1],
            'source_files': manifest['source_files'],
        }, indent=2))

        assets = APP / 'classifier-assets' / release
        assets.parent.mkdir(mode=0o755, exist_ok=True)
        shutil.copytree(payload / 'assets', assets)
        for path in assets.rglob('*'):
            path.chmod(0o755 if path.is_dir() else 0o644)
        assets.chmod(0o755)

        phase('building-offline-cpu-image')
        run('docker', 'build', '--network=none', '--pull=false',
            '--build-arg', 'KESTREL_BASE_IMAGE=' + old_tag,
            '-f', str(payload / 'deploy/Dockerfile.ml'), '-t', new_image, str(payload))
        phase('testing-candidate-image')
        run('docker', 'run', '--rm', '--network=none', '--memory=768m',
            '--mount', 'type=bind,source=' + str(payload / 'tests') + ',target=/app/tests,readonly',
            '--mount', 'type=bind,source=' + str(payload / 'notebooks') + ',target=/app/notebooks,readonly',
            new_image, 'python', 'scripts/test_runtime.py')

        def candidate(*command, state=False, capture=False):
            args = ['docker', 'run', '--rm', '--network=none', '--memory=768m',
                    '--mount', 'type=bind,source=' + str(assets) + ',target=/assets,readonly',
                    '-e', 'KESTREL_MODEL_BUNDLE=/assets/selected']
            if state:
                args += ['--mount', 'type=volume,source=' + volumes[0] + ',target=/state']
            return run(*args, new_image, *command, capture=capture)

        candidate('python', 'scripts/check_classifier_assets.py')
        phase('backing-up-live-database')
        retention_active = subprocess.run(['systemctl', 'is-active', '--quiet',
                                           'kestrel-retention.timer']).returncode == 0
        if retention_active:
            run('systemctl', 'stop', 'kestrel-retention.timer')
        stopped = True
        run('docker', 'compose', 'stop', 'web')
        backup_code = """import sqlite3,json
from contextlib import closing
with closing(sqlite3.connect('/state/kestrel.sqlite3')) as source, closing(sqlite3.connect('/backup/database.sqlite3')) as target:
 source.backup(target)
 print(json.dumps({'events':source.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0], 'classifications':source.execute('SELECT COUNT(*) FROM classification_results').fetchone()[0]}))
"""
        before = json.loads(run('docker', 'run', '--rm', '--network=none', '--user=0',
            '--mount', 'type=volume,source=' + volumes[0] + ',target=/state',
            '--mount', 'type=bind,source=' + str(backup) + ',target=/backup',
            old_tag, 'python', '-c', backup_code, capture=True))
        (backup / 'database.sqlite3').chmod(0o600)

        phase('importing-domain-lookups', existing_events=before['events'])
        candidate('python', '-m', 'src.kestrel.storage.domain_import',
            '--csv', '/assets/kestrel_domains.csv.gz', '--database', '/state/kestrel.sqlite3',
            '--expected-sha256', manifest['dataset_sha256'], state=True)
        checked = json.loads(candidate('python', 'scripts/check_classifier_assets.py',
            '--database', '/state/kestrel.sqlite3', state=True, capture=True))
        if checked['known_domains'] < manifest['dataset_rows']:
            raise RuntimeError('The imported lookup dataset is incomplete')
        count_code = """import sqlite3,json
with sqlite3.connect('/state/kestrel.sqlite3') as db:
 print(json.dumps({'events':db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0], 'classifications':db.execute('SELECT COUNT(*) FROM classification_results').fetchone()[0]}))
"""
        after = json.loads(candidate('python', '-c', count_code, state=True, capture=True))
        if before != after:
            raise RuntimeError('Lookup import changed the existing event or classification counts')

        phase('activating-classifier')
        # Mark rollback necessary before modifying any source or private config.
        applied = True
        for name in manifest['source_files']:
            destination = APP / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(payload / name, destination)
            os.chown(destination, 1000, 1000)
        update_env(APP / '.env', {
            'KESTREL_IMAGE_TAG': 'ml-' + release,
            'KESTREL_DATASET_VERSION': 'domains-v1-' + manifest['dataset_sha256'][:12],
            'KESTREL_CLASSIFIER_ASSETS': str(assets),
            'COMPOSE_FILE': 'compose.yaml:compose.ml.yaml',
        })
        run('docker', 'compose', 'up', '--no-build', '-d', '--wait', '--wait-timeout', '120')
        new_ids = [run('docker', 'compose', 'ps', '-q', service, capture=True)
                   for service in ['web', 'collector']]
        for identifier, expected in zip(new_ids, volumes):
            mounts = inspect(identifier)['Mounts']
            if not any(m.get('Name') == expected and m['Destination'] == '/state' for m in mounts):
                raise RuntimeError('Compose changed a persistent storage volume')
        phase('checking-live-classification-and-dns')
        run('docker', 'compose', 'exec', '-T', 'web', 'python',
            'scripts/check_classifier_assets.py', '--database', '/state/kestrel.sqlite3')
        run('/usr/bin/python3', str(APP / 'scripts/check_portable_guest.py'))
        phase('complete', **checked, existing_events_preserved=before['events'],
              image=new_image, backup=str(backup), historical_classifications='preserved')
    except Exception as error:
        rollback_error = None
        if backup and (stopped or applied):
            try:
                if applied:
                    for current in (backup / 'source').rglob('*'):
                        if current.is_file():
                            destination = APP / current.relative_to(backup / 'source')
                            destination.parent.mkdir(parents=True, exist_ok=True)
                            shutil.copy2(current, destination)
                    shutil.copy2(backup / '.env', APP / '.env')
                run('docker', 'compose', 'up', '--no-build', '-d', '--wait', '--wait-timeout', '120')
            except Exception as failure:
                rollback_error = str(failure)
        phase('failed', error=str(error), rollback_error=rollback_error,
              backup=str(backup) if backup else None)
        raise
    finally:
        if retention_active:
            subprocess.run(['systemctl', 'start', 'kestrel-retention.timer'])
        if lock:
            lock.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', type=Path, required=True)
    arguments = parser.parse_args()
    main(arguments.payload.resolve())
