"""Import lookup assets atomically while preserving collected traffic."""
import csv
from contextlib import closing
import gzip
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest

from src.kestrel.storage.database import initialize_database
from src.kestrel.storage.domain_import import import_domains


COLUMNS = ['domain', 'tranco_rank', 'parent_tranco_rank', 'row_scope',
           'registered_domain', 'category', 'category_label', 'label_status',
           'lookup_eligible', 'candidate_categories', 'sources', 'evidence_json']


class DomainImportTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.database = self.root / 'live.sqlite3'
        initialize_database(self.database)
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO dns_events VALUES ('event',1,'192.0.2.1','example.com')")
            db.execute("""INSERT INTO classification_results
                (event_id,category_id,method,reason,status)
                VALUES ('event','unknown','unknown','model_unavailable','completed')""")

    def row(self, host='example.com'):
        return dict(zip(COLUMNS, [host, '1', '', 'ranked', host, 'gaming', 'Gaming',
                    'source_mapped', 'true', 'gaming', 'fixture', '[]']))

    def write(self, rows):
        path = self.root / 'domains.csv'
        with path.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        return path

    def test_gzip_import_is_idempotent_and_preserves_history(self):
        source = self.write([self.row()])
        packed = source.with_suffix('.csv.gz')
        packed.write_bytes(gzip.compress(source.read_bytes()))
        expected = hashlib.sha256(source.read_bytes()).hexdigest()
        for _ in range(2):
            self.assertEqual(import_domains(packed, self.database, expected), 1)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM known_domains').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT domain FROM dns_events').fetchone()[0], 'example.com')
            self.assertEqual(db.execute('SELECT reason FROM classification_results').fetchone()[0],
                             'model_unavailable')

    def test_bad_record_after_first_batch_rolls_back_the_entire_import(self):
        rows = [self.row(f'host{i}.example') for i in range(4096)]
        rows.append(dict(self.row('bad.example'), tranco_rank='invalid'))
        with self.assertRaises(ValueError):
            import_domains(self.write(rows), self.database)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM known_domains').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0], 1)

    def test_wrong_hash_does_not_create_a_destination_database(self):
        path = self.root / 'untouched.sqlite3'
        with self.assertRaises(ValueError):
            import_domains(self.write([self.row()]), path, '0' * 64)
        self.assertFalse(path.exists())

    def test_ineligible_and_conflicting_labels_are_preserved(self):
        row = dict(self.row(), lookup_eligible='false', label_status='conflict', category='unknown')
        import_domains(self.write([row]), self.database)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT category,lookup_eligible,label_status FROM known_domains')
                             .fetchone(), ('unknown', 'false', 'conflict'))
