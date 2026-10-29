"""Build a private offline ZIP for the laptop on the portable demo network."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def source_paths():
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    added = subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard', '-z'],
                                    cwd=ROOT).decode().split('\0')
    roots = {'src', 'scripts', 'deploy', 'tests', 'docs', 'notebooks', '.github'}
    files = {'Dockerfile', 'README.md', 'requirements-runtime.txt', 'requirements-ml-runtime.txt',
             'requirements.txt', 'compose.yaml', 'compose.ml.yaml', '.env.example', '.gitignore',
             '.gitattributes', 'data/domains/taxonomy.json', 'data/demo-websites.txt'}
    return sorted({name for name in tracked + added if name and
                   (name in files or Path(name).parts[0] in roots)
                   and not any(part == '__pycache__' for part in Path(name).parts)
                   and (ROOT / name).is_file()})


def build(bundle, dataset, wheelhouse, output):
    metadata = json.loads((bundle / 'metadata.json').read_text())
    with gzip.open(dataset, 'rb') if dataset.suffix == '.gz' else dataset.open('rb') as stream:
        dataset_hash = hashlib.file_digest(stream, 'sha256').hexdigest()
    if dataset_hash != metadata['dataset_sha256']:
        raise ValueError('Dataset does not match the selected model')
    taxonomy = (ROOT / 'data/domains/taxonomy.json').read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(taxonomy).hexdigest() != metadata['taxonomy_sha256']:
        raise ValueError('Model taxonomy does not match this project')
    if not any(wheelhouse.glob('torch-*+cpu-cp312-cp312-manylinux*x86_64.whl')):
        raise ValueError('Linux x86-64 Python 3.12 CPU wheels are required')
    release = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + digest(bundle / 'weights.pt')[:8]
    output.mkdir(parents=True, exist_ok=True)
    folder = output / ('kestrel-ml-' + release)
    folder.mkdir(exist_ok=False)
    payload = folder / 'payload-build'
    payload.mkdir()
    paths = source_paths()
    for name in paths:
        destination = payload / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, destination)
        # Source line endings are canonicalized; artifact hashes remain untouched.
        if destination.suffix in {'.py', '.sh', '.php', '.ps1', '.yaml', '.yml', '.md', '.txt'}:
            destination.write_bytes(destination.read_bytes().replace(b'\r\n', b'\n'))
    shutil.copytree(bundle, payload / 'assets/selected')
    if dataset.suffix == '.gz':
        shutil.copyfile(dataset, payload / 'assets/kestrel_domains.csv.gz')
    else:
        with dataset.open('rb') as source, gzip.open(payload / 'assets/kestrel_domains.csv.gz', 'wb') as target:
            shutil.copyfileobj(source, target)
    for name in ['build_manifest.json', 'quality_report.json', 'validation_report.json']:
        if (dataset.parent / name).exists():
            shutil.copyfile(dataset.parent / name, payload / 'assets' / name)
    for name in ['comparison.csv', 'validation_thresholds.csv', 'validation_report.json', 'domain_ml.py',
                 'environment.txt']:
        if (bundle.parent / name).exists():
            target = payload / 'assets/training-provenance' / name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(bundle.parent / name, target)
    for name in ['curlie-license.html', 'ut1-license.pdf', 'tranco-attribution.html',
                 'homepage2vec-metadata.json', 'manifest.json']:
        original = ROOT / 'data/raw/domain-sources-v1' / name
        if original.exists():
            target = payload / 'assets/source-attribution' / name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(original, target)
    shutil.copytree(wheelhouse, payload / 'wheelhouse')
    report = json.loads((dataset.parent / 'quality_report.json').read_text())
    manifest = {
        'release': release, 'dataset_sha256': dataset_hash, 'dataset_rows': report['total_rows'],
        'model_version': metadata['model_version'], 'source_files': paths,
        'files': {str(path.relative_to(payload)).replace('\\', '/'): {
            'sha256': digest(path), 'bytes': path.stat().st_size}
            for path in sorted(payload.rglob('*')) if path.is_file()},
    }
    (payload / 'deployment-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    archive_name = 'kestrel-ml-' + release + '.tar'
    archive = folder / archive_name
    with tarfile.open(archive, 'w') as package:
        for path in sorted(payload.rglob('*')):
            if path.is_file():
                package.add(path, arcname=str(path.relative_to(payload)).replace('\\', '/'), recursive=False)
    controller = 'kestrel-ml-host-' + release + '.py'
    shutil.copyfile(ROOT / 'scripts/deploy_ml_host.py', folder / controller)
    shutil.copyfile(ROOT / 'scripts/Deploy-KestrelML.ps1', folder / 'Deploy-KestrelML.ps1')
    config = {'release': release, 'payload': archive_name, 'sha256': digest(archive), 'controller': controller}
    (folder / 'deployment.json').write_text(json.dumps(config, indent=2), encoding='utf-8')
    (folder / 'START-HERE.txt').write_text('''Kestrel offline ML update

1. Copy this ZIP to the Windows laptop that joins the Omada Wi-Fi.
2. Extract all files into one folder. Connect the laptop to Omada Wi-Fi.
3. Open PowerShell in that folder and run:
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\\Deploy-KestrelML.ps1
4. Enter the Proxmox root password when prompted. Leave the terminal open.

The installer pins the previously verified Proxmox public host key, verifies
checksums, backs up the live database and configuration, builds with bundled
CPU wheels, and tests the real model and full lookup import. Collected DNS
events and existing classifications are preserved. The collector buffers while
the web service briefly stops for import. The dashboard URL and tunnel stay the
same. No venue Internet is required and no network settings are changed.

Wait for: ML and database lookup deployment passed.
If it fails, keep the output. The guest log and status remain under
/opt/kestrel/.ml-deploy/<release>/ in VM 201. App rollback preserves the current
traffic database; a valid lookup import may remain even if app activation fails.
This ZIP contains model/data artifacts and belongs outside Git.
''', encoding='utf-8')
    zip_path = output / (folder.name + '.zip')
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_STORED) as package:
        for name in [archive_name, controller, 'Deploy-KestrelML.ps1', 'deployment.json', 'START-HERE.txt']:
            package.write(folder / name, arcname=name)
    result = {'zip': str(zip_path), 'bytes': zip_path.stat().st_size, **config}
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--dataset', type=Path, required=True)
    parser.add_argument('--wheelhouse', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=ROOT / '.local/ml-packages')
    args = parser.parse_args()
    build(args.bundle.resolve(), args.dataset.resolve(), args.wheelhouse.resolve(), args.output.resolve())
