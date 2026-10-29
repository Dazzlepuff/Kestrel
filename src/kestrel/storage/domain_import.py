"""Import the Kestrel domain dataset into SQLite."""

import argparse
import csv
from contextlib import closing
import gzip
import hashlib
import itertools
from pathlib import Path

from .database import connect, initialize_database


def import_domains(csv_path, database="instance/kestrel.sqlite3", expected_sha256=None):
    """Import Kestrel domain records into SQLite."""

    path = Path(csv_path)
    opener = gzip.open if path.suffix == '.gz' else open
    if expected_sha256:
        with opener(path, 'rb') as stream:
            actual = hashlib.file_digest(stream, 'sha256').hexdigest()
        if actual != expected_sha256:
            raise ValueError('Dataset SHA-256 does not match the selected model')

    initialize_database(database)
    source = opener(path, 'rt', encoding='utf-8', newline='')

    with source:
        reader = csv.DictReader(source)
        required = {'domain', 'tranco_rank', 'parent_tranco_rank', 'row_scope',
                    'registered_domain', 'category', 'category_label', 'label_status',
                    'lookup_eligible', 'candidate_categories', 'sources', 'evidence_json'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError('Dataset is missing required Kestrel columns')

        with closing(connect(database)) as db, db:
            def records():
                for row in reader:
                    if (not row['domain'] or not row['row_scope']
                            or row['lookup_eligible'].lower() not in {'true', 'false'}):
                        raise ValueError('Invalid domain record at CSV line ' + str(reader.line_num))
                    yield (
                        row['domain'],
                        int(row['tranco_rank']) if row['tranco_rank'] else None,
                        int(row['parent_tranco_rank']) if row['parent_tranco_rank'] else None,
                        row['row_scope'], row['registered_domain'], row['category'],
                        row['category_label'], row['label_status'], row['lookup_eligible'],
                        row['candidate_categories'], row['sources'], row['evidence_json'],
                    )

            records = iter(records())
            count = 0
            while batch := list(itertools.islice(records, 4096)):
                db.executemany(
                    """
                    INSERT OR REPLACE INTO known_domains (
                        domain,
                        tranco_rank,
                        parent_tranco_rank,
                        row_scope,
                        registered_domain,
                        category,
                        category_label,
                        label_status,
                        lookup_eligible,
                        candidate_categories,
                        sources,
                        evidence_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    batch,
                )
                count += len(batch)
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', default='data/processed/domain-categories-v1/kestrel_domains.csv')
    parser.add_argument('--database', default='instance/kestrel.sqlite3')
    parser.add_argument('--expected-sha256')
    args = parser.parse_args()
    count = import_domains(args.csv, args.database, args.expected_sha256)
    print(f'Imported {count} domain lookup records; DNS event tables were preserved.')
