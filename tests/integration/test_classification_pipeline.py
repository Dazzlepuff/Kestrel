"""Verify ingestion, classification persistence, and existing analytics APIs."""
import os
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from src.kestrel.classification.pipeline import DomainClassificationPipeline
from src.kestrel.web.app import create_app


class ClassificationPipelineTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.database = Path(self.folder.name) / 'events.sqlite3'
        self.event = {'ts': 1790010000.0, 'uid': 'classification-test',
                      'id.orig_h': '192.0.2.10', 'query': 'Example.COM.'}
        with patch.dict(os.environ, {'KESTREL_MODEL_BUNDLE': str(Path(self.folder.name) / 'missing')}):
            self.pipeline = DomainClassificationPipeline()
        with patch('src.kestrel.web.app.DomainClassificationPipeline', return_value=self.pipeline):
            self.client = create_app(self.database).test_client()

    def stored(self):
        with closing(sqlite3.connect(self.database)) as db:
            db.row_factory = sqlite3.Row
            return dict(db.execute('SELECT * FROM classification_results').fetchone())

    def known_domain(self, eligible='true', status='source_mapped'):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute('''INSERT INTO known_domains
                          (domain, row_scope, category, lookup_eligible, label_status)
                          VALUES ('example.com', 'ranked', 'gaming', ?, ?)''', (eligible, status))

    def predict(self, accepted=True):
        self.pipeline._load_attempted = True
        self.pipeline._model = object()
        self.pipeline._metadata = {'model_version': 'fixture-model'}
        result = {'category_id': 'gaming' if accepted else 'unknown',
                  'method': 'ml' if accepted else 'unknown', 'confidence': None,
                  'reason': 'prediction_accepted' if accepted else 'low_confidence',
                  'model_version': 'fixture-model'}
        from unittest.mock import Mock
        self.pipeline._predict = Mock(return_value=result)

    def test_known_lookup_skips_model_and_replay_preserves_result(self):
        self.known_domain()
        with patch.object(self.pipeline, '_load_model') as load:
            first = self.client.post('/api/events', json=self.event)
            before = self.stored()
            replay = self.client.post('/api/events', json=self.event)
            load.assert_not_called()
        self.assertEqual(first.status_code, 201)
        self.assertEqual(replay.status_code, 200)
        self.assertEqual(before, self.stored())
        self.assertEqual(before['category_id'], 'gaming')
        self.assertEqual(before['method'], 'lookup')
        self.assertEqual(before['reason'], 'exact_match')
        self.assertEqual(before['status'], 'completed')
        self.assertIsNone(before['confidence'])
        self.assertIsNone(before['model_version'])
        summary = self.client.get('/api/summary?start=1790000000&end=1790020000').json
        self.assertEqual(summary['classification_counts'], {'lookup': 1})
        self.assertEqual(
            summary['category_counts'],
            [
                {
                    'category_id': 'gaming',
                    'label': 'Gaming',
                    'dns_requests': 1,
                }
            ],
        )
        self.assertEqual(self.client.get('/api/events').json['total'], 1)
        for route in ('top-domains', 'client-activity'):
            self.assertEqual(self.client.get(f'/api/{route}?start=1790000000&end=1790020000').status_code, 200)

    def test_ineligible_lookup_uses_ml(self):
        self.known_domain(eligible='false', status='conflict')
        self.predict()
        self.client.post('/api/events', json=self.event)
        result = self.stored()
        self.assertEqual(result['method'], 'ml')
        self.assertEqual(result['model_version'], 'fixture-model')
        self.pipeline._predict.assert_called_once_with(
            self.pipeline._model, self.pipeline._metadata, 'example.com')

    def test_low_score_is_completed_unknown(self):
        self.predict(accepted=False)
        self.client.post('/api/events', json=self.event)
        result = self.stored()
        self.assertEqual(result['category_id'], 'unknown')
        self.assertEqual(result['reason'], 'low_confidence')
        self.assertEqual(result['status'], 'completed')
        self.assertIsNone(result['confidence'])

        def test_invalid_model_category_is_failed(self):
        self.predict()
        self.pipeline._predict.return_value['category_id'] = 'not-a-real-category'

        with self.assertLogs(
            'src.kestrel.classification.pipeline', level='ERROR'
        ):
            response = self.client.post('/api/events', json=self.event)

        result = self.stored()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['reason'], 'classification_failed')

    def test_missing_model_preserves_dns_event(self):
        with self.assertLogs('src.kestrel.classification.pipeline', level='ERROR'):
            response = self.client.post('/api/events', json=self.event)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.stored()['reason'], 'model_unavailable')
        self.assertEqual(self.stored()['status'], 'completed')

    
    def test_ineligible_lookup_with_missing_model_stays_unknown(self):
        self.known_domain(eligible='false', status='conflict')

        with self.assertLogs(
            'src.kestrel.classification.pipeline', level='ERROR'
        ):
            response = self.client.post('/api/events', json=self.event)

        result = self.stored()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(result['category_id'], 'unknown')
        self.assertEqual(result['method'], 'unknown')
        self.assertEqual(result['reason'], 'model_unavailable')
        self.assertEqual(result['status'], 'completed')


    def test_failed_prediction_retries_on_replay(self):
        self.predict()
        self.pipeline._predict.side_effect = RuntimeError('Fixture failure')
        with self.assertLogs('src.kestrel.classification.pipeline', level='ERROR'):
            self.client.post('/api/events', json=self.event)
        self.assertEqual(self.stored()['status'], 'failed')
        self.pipeline._predict.side_effect = None
        self.assertEqual(self.client.post('/api/events', json=self.event).status_code, 200)
        self.assertEqual(self.stored()['status'], 'completed')
        self.assertEqual(self.client.get('/api/events').json['total'], 1)

    def test_unsupported_hostname_remains_stored_unknown(self):
        self.event['query'] = 'local-host'
        self.assertEqual(self.client.post('/api/events', json=self.event).status_code, 201)
        self.assertEqual(self.stored()['reason'], 'invalid_hostname')


if __name__ == '__main__':
    unittest.main()
