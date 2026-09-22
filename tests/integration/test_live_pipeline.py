import tempfile
from pathlib import Path
import unittest
import json
import subprocess
import sys
import threading
from urllib.request import urlopen

from werkzeug.serving import make_server

from src.kestrel.web.app import create_app


class LivePipelineTest(unittest.TestCase):
    def test_sender_over_http(self):
        with tempfile.TemporaryDirectory() as folder:
            server = make_server('127.0.0.1', 0, create_app(Path(folder) / 'http.sqlite3'))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f'http://127.0.0.1:{server.server_port}'
            root = Path(__file__).resolve().parents[2]
            try:
                result = subprocess.run(
                    [sys.executable, str(root / 'scripts/send_dns.py'),
                     str(root / 'tests/fixtures/dns-sample.jsonl'), '--url', base + '/api/events'],
                    capture_output=True, text=True, timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(json.loads(result.stdout)['stored'])
                with urlopen(base + '/api/events', timeout=5) as response:
                    data = json.load(response)
                self.assertEqual(data['total'], 1)
                self.assertEqual(data['events'][0]['domain'], 'example.com')
                for route, expected in [('/', b'Kestrel'), ('/static/js/live.js', b'/api/events')]:
                    with urlopen(base + route, timeout=5) as response:
                        self.assertIn(expected, response.read())
            finally:
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()

    def test_store_display_replay_and_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'test.sqlite3'
            client = create_app(path).test_client()
            self.assertEqual(client.get('/api/events').json, {'total': 0, 'events': []})
            event = {'ts': 1790010000.0, 'uid': 'demo',
                     'id.orig_h': '192.0.2.10', 'query': 'Example.COM.'}
            self.assertEqual(client.post('/api/events', json=event).status_code, 201)
            self.assertEqual(client.post('/api/events', json=event).status_code, 200)
            restarted = create_app(path).test_client()
            data = restarted.get('/api/events').json
            self.assertEqual(data['total'], 1)
            self.assertEqual(data['events'][0]['domain'], 'example.com')
            self.assertEqual(data['events'][0]['client_ip'], '192.0.2.10')
            self.assertIn(b'js/live.js', restarted.get('/').data)
            for bad in [{}, dict(event, ts=True), dict(event, query=''),
                        dict(event, **{'id.orig_h': 'bad-ip'})]:
                self.assertEqual(client.post('/api/events', json=bad).status_code, 400)
            self.assertEqual(client.get('/api/events').json['total'], 1)


if __name__ == '__main__':
    unittest.main()
