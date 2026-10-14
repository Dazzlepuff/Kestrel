"""Manual website tests must traverse ingestion and update persisted analytics."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from src.kestrel.classification.pipeline import DomainClassificationPipeline
from src.kestrel.web.app import create_app


class WebsiteTestingTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.database = Path(self.folder.name) / 'test.sqlite3'
        self.pipeline = DomainClassificationPipeline()
        # Default tests deliberately run without external model artifacts.
        self.pipeline._load_attempted = True
        with patch('src.kestrel.web.app.DomainClassificationPipeline', return_value=self.pipeline):
            self.client = create_app(self.database).test_client()

    def test_url_uses_lookup_and_immediately_updates_analytics(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('''INSERT INTO known_domains
                (domain, row_scope, category, lookup_eligible, label_status)
                VALUES ('example.com', 'ranked', 'technology', 'true', 'source_mapped')''')
        response = self.client.post('/api/test-domain', json={'website': 'https://EXAMPLE.com/docs?q=1'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json['domain'], 'example.com')
        self.assertEqual(response.json['classification']['method'], 'lookup')
        now = int(time.time())
        summary = self.client.get(f'/api/summary?start={now - 60}&end={now + 1}').json
        self.assertEqual(summary['total_dns_requests'], 1)
        self.assertEqual(summary['classification_counts'], {'lookup': 1})
        recent = self.client.get('/api/recent-classifications').json['events']
        self.assertEqual(recent[0]['domain'], 'example.com')
        self.assertEqual(recent[0]['client_ip'], '192.0.2.99')

    def test_unknown_stays_visible_without_model(self):
        response = self.client.post('/api/test-domain', json={'website': 'casinogambling.com'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json['classification']['reason'], 'model_unavailable')
        self.assertEqual(response.json['classification']['category_id'], 'unknown')
        self.assertEqual(self.client.get('/api/events').json['total'], 1)

    def test_repeat_tests_are_distinct_requests(self):
        ids = [self.client.post('/api/test-domain', json={'website': 'example.com'}).json['event_id']
               for _ in range(2)]
        self.assertNotEqual(*ids)
        self.assertEqual(self.client.get('/api/events').json['total'], 2)

    def test_invalid_websites_do_not_insert(self):
        for website in ['', 'not a website', 'localhost', '192.0.2.10',
                        'https://', 'ftp://example.com', 'https://user:pass@example.com',
                        'https://example.com:99999', '<script>alert(1)</script>', None, 42]:
            with self.subTest(website=website):
                self.assertEqual(self.client.post('/api/test-domain',
                                                 json={'website': website}).status_code, 400)
        self.assertEqual(self.client.get('/api/events').json['total'], 0)

    def test_idna_and_trailing_dot(self):
        response = self.client.post('/api/test-domain', json={'website': 'https://BÜCHER.de./path'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json['domain'], 'xn--bcher-kva.de')

    def test_recent_requests_include_failed_classification(self):
        self.pipeline._model = object()
        self.pipeline._metadata = {'model_version': 'test'}
        with patch.object(self.pipeline, '_predict', side_effect=RuntimeError('test failure')):
            with self.assertLogs('src.kestrel.classification.pipeline', level='ERROR'):
                response = self.client.post('/api/test-domain', json={'website': 'example.com'})
        self.assertEqual(response.json['classification']['status'], 'failed')
        self.assertEqual(self.client.get('/api/recent-classifications').json['events'][0]['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
