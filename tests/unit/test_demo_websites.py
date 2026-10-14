"""File-driven demo inputs and read-only lookup copying."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts.demo_pipeline import ROOT, read_websites, copy_lookup_records
from src.kestrel.storage.database import initialize_database


class DemoWebsitesTest(unittest.TestCase):
    def test_default_list_has_100_distinct_real_hostnames(self):
        domains = read_websites(ROOT / 'data/demo-websites.txt')
        self.assertEqual(len(domains), 100)
        self.assertEqual(len(set(domains)), 100)
        self.assertFalse(any(domain.endswith('.example') for domain in domains))
        for domain in ['youtube.com', 'twitch.tv', 'facebook.com', 'github.com']:
            self.assertIn(domain, domains)

    def test_file_supports_urls_comments_and_deduplication(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'websites.txt'
            path.write_text('# demo\n\nhttps://GITHUB.com/openai\ngithub.com\nyoutube.com\n')
            self.assertEqual(read_websites(path), ['github.com', 'youtube.com'])
            path.write_text('github.com\nnot a website\n')
            with self.assertRaisesRegex(ValueError, ':2:'):
                read_websites(path)
            path.write_text('# no websites\n')
            with self.assertRaisesRegex(ValueError, 'no websites'):
                read_websites(path)

    def test_lookup_copy_preserves_source_and_excludes_traffic(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder) / 'source.sqlite3', Path(folder) / 'target.sqlite3'
            initialize_database(source)
            initialize_database(target)
            with closing(sqlite3.connect(source)) as db, db:
                db.execute("INSERT INTO known_domains (domain, row_scope, category, lookup_eligible, label_status) "
                           "VALUES ('github.com', 'ranked', 'technology', 'true', 'source_mapped')")
                db.execute("INSERT INTO dns_events VALUES ('source-event', 1, '192.0.2.1', 'github.com')")
            self.assertEqual(copy_lookup_records(source, target, ['github.com', 'youtube.com']), 1)
            with closing(sqlite3.connect(target)) as db:
                self.assertEqual(db.execute('SELECT domain, category FROM known_domains').fetchall(),
                                 [('github.com', 'technology')])
                self.assertEqual(db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0], 0)
            with closing(sqlite3.connect(source)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0], 1)
            self.assertEqual(copy_lookup_records(Path(folder) / 'missing.sqlite3', target, ['github.com']), 0)


if __name__ == '__main__':
    unittest.main()
