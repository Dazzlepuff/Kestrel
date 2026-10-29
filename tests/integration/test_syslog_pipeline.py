import base64
from contextlib import closing
import ipaddress
import os
from pathlib import Path
import socket
import sqlite3
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from werkzeug.serving import make_server

from scripts.maintain import prune
from src.kestrel.collection.collector import Spool, receive_one
from src.kestrel.collection.unbound import parse_unbound
from src.kestrel.web.app import create_app


class SyslogPipelineTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.database = Path(self.folder.name) / 'events.sqlite3'
        self.env = patch.dict(os.environ, {'KESTREL_INGEST_TOKEN': 'fixture-token',
            'KESTREL_DASHBOARD_USER': 'demo', 'KESTREL_DASHBOARD_PASSWORD': 'fixture-password'})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.app = create_app(self.database)
        self.client = self.app.test_client()
        self.basic = {'Authorization': 'Basic ' + base64.b64encode(b'demo:fixture-password').decode()}
        self.bearer = {'Authorization': 'Bearer fixture-token'}
        self.line = ('<30>1 2026-10-20T19:30:00Z pfsense unbound 1234 - - '
                     '[1234:0] info: 10.10.10.101 Example.COM. A IN')

    def test_authentication_separation(self):
        self.assertEqual(self.client.get('/healthz').status_code, 200)
        for route in ['/', '/dashboard', '/api/events', '/api/recent-classifications', '/static/js/kestrel.js']:
            self.assertEqual(self.client.get(route).status_code, 401)
            self.assertEqual(self.client.get(route, headers=self.bearer).status_code, 401)
            with self.client.get(route, headers=self.basic) as response:
                self.assertEqual(response.status_code, 200)
        event = parse_unbound(self.line)
        self.assertEqual(self.client.post('/api/events', json=event, headers=self.basic).status_code, 401)
        self.assertEqual(self.client.post('/api/events', json=event, headers=self.bearer).status_code, 201)
        for headers in [{}, self.bearer]:
            self.assertEqual(self.client.post('/api/test-domain', json={'website': 'example.org'},
                                             headers=headers).status_code, 401)
        response = self.client.post('/api/test-domain', json={'website': 'example.org'}, headers=self.basic)
        self.assertEqual(response.status_code, 201)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT source FROM dns_event_metadata WHERE event_id = ?',
                                        (response.json['event_id'],)).fetchone()[0], 'manual-test')

    def test_udp_queue_http_classification_and_restart(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO known_domains(domain,row_scope,category,lookup_eligible,label_status) "
                       "VALUES ('example.com','ranked','gaming','true','source_mapped')")
        spool_path = Path(self.folder.name) / 'spool.sqlite3'
        spool = Spool(spool_path)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver, \
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            receiver.bind(('127.0.0.1', 0))
            receiver.settimeout(2)
            sender.sendto(self.line.encode(), receiver.getsockname())
            self.assertEqual(receive_one(receiver, spool, set(), 'UTC', True), 'rejected_sender')
            for _ in range(2):
                sender.sendto(self.line.encode(), receiver.getsockname())
                self.assertEqual(receive_one(receiver, spool, {ipaddress.ip_address('127.0.0.1')},
                                             'UTC', True), 'queued')
            sender.sendto(self.line.replace('info:', 'error:').encode(), receiver.getsockname())
            self.assertEqual(receive_one(receiver, spool, {ipaddress.ip_address('127.0.0.1')},
                                         'UTC', True), 'ignored')
        server = make_server('127.0.0.1', 0, self.app)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        endpoint = f'http://127.0.0.1:{server.server_port}/api/events'
        try:
            with self.assertRaises(HTTPError):
                spool.deliver_one(endpoint, 'wrong-token')
            restarted = Spool(spool_path)
            # Simulate HTTP success followed by a lost ACK: replay must not duplicate.
            with closing(restarted.connect()) as db:
                payload = db.execute('SELECT payload FROM queue ORDER BY id LIMIT 1').fetchone()[0]
            self.assertEqual(self.client.post('/api/events', data=payload, content_type='application/json',
                                             headers=self.bearer).status_code, 201)
            self.assertTrue(restarted.deliver_one(endpoint, 'fixture-token'))
            self.assertTrue(restarted.deliver_one(endpoint, 'fixture-token'))
            self.assertFalse(restarted.deliver_one(endpoint, 'fixture-token'))
        finally:
            server.shutdown()
            thread.join(5)
            server.server_close()
        response = self.client.get('/api/events', headers=self.basic).json
        self.assertEqual(response['total'], 2)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM dns_event_metadata WHERE raw_message IS NOT NULL').fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM classification_results WHERE method='lookup'").fetchone()[0], 2)
        params = '?start=1792520000&end=1792530000'
        for route in ['summary', 'top-domains', 'client-activity', 'traffic-over-time', 'alerts']:
            self.assertEqual(self.client.get('/api/' + route + params, headers=self.basic).status_code, 200)
        self.assertEqual(self.client.get('/api/summary' + params, headers=self.basic).json['total_dns_requests'], 2)
        self.assertEqual(prune(self.database, 7, now=1800000000), 2)
        with closing(sqlite3.connect(self.database)) as db:
            for table in ['dns_events', 'dns_event_metadata', 'classification_results']:
                self.assertEqual(db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0], 0)

    def test_queue_bound_and_malformed_metadata(self):
        spool = Spool(Path(self.folder.name) / 'limited.sqlite3', limit=1)
        event = parse_unbound(self.line)
        self.assertTrue(spool.enqueue(event))
        self.assertFalse(spool.enqueue(event))
        for extra in [{'source': []}, {'received_at': True}, {'sender_ip': 'bad'}, {'raw_message': 4}]:
            self.assertEqual(self.client.post('/api/events', json={**event, **extra},
                                             headers=self.bearer).status_code, 400)
