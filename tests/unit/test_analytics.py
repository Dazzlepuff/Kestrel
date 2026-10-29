import sqlite3
from contextlib import closing
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from src.kestrel.storage.database import initialize_database
from src.kestrel.analytics.queries import (
    get_category_counts,
    get_top_domains,
    get_client_activity,
    get_traffic_over_time,
    get_unusual_activity,
)


class TestAnalytics(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = str(Path(self.temp_dir.name) / "test.sqlite3")
        initialize_database(self.database)

        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute(
                """
                INSERT INTO dns_events
                (event_id, timestamp, client_ip, domain)
                VALUES
                ('event1', 3600, '192.0.2.10', 'example.com'),
                ('event2', 3700, '192.0.2.10', 'example.com'),
                ('event3', 3800, '192.0.2.20', 'games.example')
                """
            )

            db.execute(
                """
                INSERT INTO classification_results
                (event_id, category_id, method, reason, status)
                VALUES
                ('event1', 'technology', 'lookup', 'exact_match', 'completed'),
                ('event2', 'technology', 'lookup', 'exact_match', 'completed'),
                ('event3', 'gaming', 'ml', 'prediction_accepted', 'completed')
                """
            )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_top_domains(self):
        results = get_top_domains(0, 7200, database=self.database)
        self.assertEqual(results[0]["domain"], "example.com")
        self.assertEqual(results[0]["dns_requests"], 2)

    def test_client_activity(self):
        results = get_client_activity(0, 7200, database=self.database)
        self.assertEqual(results[0]["client_ip"], "192.0.2.10")
        self.assertEqual(results[0]["dns_requests"], 2)

    def test_traffic_over_time(self):
        results = get_traffic_over_time(0, 7200, database=self.database)
        self.assertEqual(results[0]["time_window"], 3600)
        self.assertEqual(results[0]["dns_requests"], 3)

    def test_category_counts(self):
        results = get_category_counts(0, 7200, database=self.database)
        counts = {row["category_id"]: row["dns_requests"] for row in results}
        self.assertEqual(counts["technology"], 2)
        self.assertEqual(counts["gaming"], 1)

    def test_category_counts_excludes_uncompleted_classifications(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute(
                """
                INSERT INTO dns_events
                (event_id, timestamp, client_ip, domain)
                VALUES ('event4', 3900, '192.0.2.30', 'pending.example')
                """
            )
            db.execute(
                """
                INSERT INTO classification_results
                (event_id, category_id, method, reason, status)
                VALUES ('event4', 'gaming', 'ml', 'pending', 'pending')
                """
            )

        results = get_category_counts(0, 7200, database=self.database)
        counts = {row["category_id"]: row["dns_requests"] for row in results}

        self.assertEqual(counts["gaming"], 1)
        self.assertEqual(counts["technology"], 2)

    def test_unusual_activity_threshold(self):
        results = get_unusual_activity(
            0, 7200, threshold=2, database=self.database
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["client_ip"], "192.0.2.10")

    def test_unusual_activity_rejects_invalid_thresholds(self):
        for threshold in (0, -1, 1.5, True, "10"):
            with self.subTest(threshold=threshold):
                with self.assertRaises(ValueError):
                    get_unusual_activity(
                        0, 7200, threshold=threshold, database=self.database
                    )


if __name__ == "__main__":
    unittest.main()
