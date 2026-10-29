"""SQLite backup and explicit DNS event retention for the deployed app."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import time

from src.kestrel.storage.database import connect


def prune(database, days, now=None):
    if days < 1:
        raise ValueError('Retention must be at least one day')
    cutoff = (time.time() if now is None else now) - days * 86400
    with closing(connect(database)) as db, db:
        db.execute('DELETE FROM classification_results WHERE event_id IN '
                   '(SELECT event_id FROM dns_events WHERE timestamp < ?)', (cutoff,))
        count = db.execute('DELETE FROM dns_events WHERE timestamp < ?', (cutoff,)).rowcount
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', default=os.environ.get('KESTREL_DB', 'instance/kestrel.sqlite3'))
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('prune').add_argument('--days', type=int, required=True)
    commands.add_parser('backup').add_argument('destination')
    args = parser.parse_args()
    if args.command == 'prune':
        print(f'Deleted {prune(args.database, args.days)} DNS events and associated records.')
    else:
        destination = Path(args.destination)
        if destination.exists():
            raise SystemExit('Backup destination already exists; choose a new filename.')
        destination.parent.mkdir(parents=True, exist_ok=True)
        with closing(connect(args.database)) as source, closing(sqlite3.connect(destination)) as target:
            source.backup(target)
        print('Consistent SQLite backup created.')


if __name__ == '__main__':
    main()
