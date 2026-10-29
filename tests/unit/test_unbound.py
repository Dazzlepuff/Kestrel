from datetime import datetime, timezone
import json
from pathlib import Path
import unittest

from src.kestrel.collection.unbound import parse_unbound


class UnboundTest(unittest.TestCase):
    def test_representative_envelopes_and_nonqueries(self):
        now = datetime(2026, 10, 20, 19, 30, tzinfo=timezone.utc).timestamp()
        path = Path(__file__).resolve().parents[1] / 'fixtures/unbound-syslog.jsonl'
        for fixture in map(json.loads, path.read_text().splitlines()):
            with self.subTest(line=fixture['line']):
                event = parse_unbound(fixture['line'], received_at=now,
                                      timezone_name='America/Chicago', keep_raw=True)
                if fixture['domain'] is None:
                    self.assertIsNone(event)
                else:
                    self.assertEqual(event['query'], fixture['domain'])
                    self.assertEqual(event['id.orig_h'], fixture['client'])
                    self.assertEqual(event['qtype_name'], fixture['qtype'])
                    self.assertAlmostEqual(event['ts'], now, delta=1)
                    self.assertEqual(event['raw_message'], fixture['line'])

    def test_year_rollover(self):
        now = datetime(2027, 1, 1, 0, 0, 1, tzinfo=timezone.utc).timestamp()
        line = '<30>Dec 31 23:59:59 pfsense unbound[1]: info: 10.10.10.5 example.com. A IN'
        self.assertEqual(parse_unbound(line, received_at=now)['ts'], now - 2)

    def test_receive_time_fallback_and_unique_receipts(self):
        line = '<30>1 - pfsense unbound 1 - - info: 10.10.10.5 example.com. A IN'
        first, second = parse_unbound(line, received_at=100), parse_unbound(line, received_at=100)
        self.assertEqual(first['ts'], 100)
        self.assertEqual(first['timestamp_source'], 'received')
        self.assertIsNone(first['raw_message'])
        self.assertNotEqual(first['uid'], second['uid'])

    def test_malformed_bytes_multiline_and_bad_dates(self):
        prefix = '<30>1 2026-10-20T19:30:00Z pfsense unbound 1 - - info: '
        for value in [b'\xff', '', None, 'x' * 17000,
                      prefix + '10.10.10.5 example.com. A IN\nforged',
                      prefix.replace('2026-10-20', '2026-99-20') + '10.10.10.5 example.com. A IN']:
            self.assertIsNone(parse_unbound(value))
