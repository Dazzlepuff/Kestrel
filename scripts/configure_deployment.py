"""Generate local deployment secrets once; never overwrite existing .env."""
import os
from pathlib import Path
import secrets


def main():
    root = Path(__file__).resolve().parents[1]
    content = (root / '.env.example').read_text(encoding='utf-8')
    content = content.replace('KESTREL_DASHBOARD_PASSWORD=\n',
                              f'KESTREL_DASHBOARD_PASSWORD={secrets.token_urlsafe(24)}\n')
    content = content.replace('KESTREL_INGEST_TOKEN=\n',
                              f'KESTREL_INGEST_TOKEN={secrets.token_urlsafe(32)}\n')
    try:
        fd = os.open(root / '.env', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise SystemExit('.env already exists; edit it manually (nothing overwritten).')
    with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as output:
        output.write(content)
    print('Created .env. Set collector bind IP and timezone before starting Compose.')


if __name__ == '__main__':
    main()
