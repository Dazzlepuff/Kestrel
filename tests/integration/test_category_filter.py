"""Unknown-heavy data must not crowd known categories out of filtered views."""
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from src.kestrel.web.app import create_app


class CategoryFilterTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.database = Path(self.folder.name) / 'filter.sqlite3'
        self.client = create_app(self.database).test_client()
        with closing(sqlite3.connect(self.database)) as db, db:
            def event(uid, timestamp, host, client, category=None, status='completed'):
                db.execute('INSERT INTO dns_events VALUES (?,?,?,?)', (uid, timestamp, client, host))
                if category is not None:
                    method = 'unknown' if category == 'unknown' else 'ml' if category == 'gaming' else 'lookup'
                    db.execute('''INSERT INTO classification_results
                        (event_id,category_id,method,reason,status) VALUES (?,?,?,?,?)''',
                        (uid, category, method, 'fixture', status))
            event('known-1', 100, 'known.example', '192.0.2.10', 'technology')
            event('known-2', 101, 'known.example', '192.0.2.10', 'technology')
            event('known-3', 102, 'other.example', '192.0.2.20', 'gaming')
            for index in range(150):
                event('unknown-' + str(index), 10000 + index, 'unknown.example', '192.0.2.99', 'unknown')
            event('pending', 12000, 'pending.example', '192.0.2.30', 'technology', 'pending')
            event('failed', 12001, 'failed.example', '192.0.2.30', 'unknown', 'failed')
            event('missing', 12002, 'missing.example', '192.0.2.30')
            event('outside', 25000, 'outside.example', '192.0.2.40', 'technology')
        self.window = '?start=0&end=20000'

    def get(self, route, hidden=True):
        response = self.client.get('/api/' + route + self.window +
                                   '&exclude_unknown=' + str(hidden).lower())
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        return response.json

    def test_filter_applies_to_totals_categories_clients_traffic_and_alerts(self):
        summary = self.get('summary')
        self.assertEqual(summary['total_dns_requests'], 3)
        self.assertEqual(summary['active_clients'], 2)
        self.assertEqual(summary['excluded_dns_requests'], 153)
        self.assertEqual(summary['pending_classifications'], 0)
        self.assertEqual(summary['classification_counts'], {'lookup': 2, 'ml': 1})
        self.assertEqual({x['category_id']: x['dns_requests'] for x in summary['category_counts']},
                         {'technology': 2, 'gaming': 1})
        self.assertEqual(sum(x['dns_requests'] for x in self.get('traffic-over-time')['traffic']), 3)
        self.assertEqual({x['client_ip'] for x in self.get('client-activity')['clients']},
                         {'192.0.2.10', '192.0.2.20'})
        self.assertEqual(self.get('alerts')['alerts'], [])
        self.assertEqual(len(self.get('alerts', False)['alerts']), 1)

    def test_unknown_is_removed_before_domain_ranking_and_recent_limit(self):
        self.assertEqual(self.get('top-domains')['domains'], [
            {'domain': 'known.example', 'dns_requests': 2},
            {'domain': 'other.example', 'dns_requests': 1},
        ])
        recent = self.get('recent-classifications')['events']
        self.assertEqual(len(recent), 4)
        self.assertEqual({row['domain'] for row in recent},
                         {'known.example', 'other.example', 'outside.example'})
        self.assertEqual(len(self.get('recent-classifications', False)['events']), 20)

    def test_showing_unknown_restores_original_counts_without_changing_storage(self):
        original = self.get('summary', False)
        self.get('summary')
        restored = self.get('summary', False)
        self.assertEqual(original, restored)
        self.assertEqual(restored['total_dns_requests'], 156)
        self.assertEqual(restored['excluded_dns_requests'], 0)
        self.assertEqual(restored['pending_classifications'], 1)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0], 157)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM classification_results WHERE category_id='unknown'")
                             .fetchone()[0], 151)

    def test_invalid_filter_is_rejected_on_each_filtered_endpoint(self):
        for route in ['summary', 'top-domains', 'client-activity', 'traffic-over-time',
                      'alerts', 'recent-classifications']:
            with self.subTest(route=route):
                response = self.client.get('/api/' + route + self.window + '&exclude_unknown=invalid')
                self.assertEqual(response.status_code, 400)
