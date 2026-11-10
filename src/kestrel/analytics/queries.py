"""Analytics queries for Kestrel."""

from contextlib import closing
import json
from pathlib import Path

from src.kestrel.storage.database import connect

def category_filter(exclude_unknown):
    """Fixed SQL predicate for completed, known categories; event alias is e."""
    if not exclude_unknown:
        return ''
    return """AND EXISTS (
        SELECT 1 FROM classification_results visible
        WHERE visible.event_id = e.event_id AND visible.status = 'completed'
          AND lower(visible.category_id) NOT IN ('unknown', '')
    )"""


def get_category_counts(start, end, database="instance/kestrel.sqlite3", exclude_unknown=False):
    with closing(connect(database)) as db:
        rows = db.execute(
            f"""
            SELECT
                c.category_id,
                COUNT(*) AS dns_requests
            FROM dns_events e
            JOIN classification_results c
                ON e.event_id = c.event_id
            WHERE c.status = 'completed'
              AND e.timestamp >= ?
              AND e.timestamp < ?
              {category_filter(exclude_unknown)}
            GROUP BY c.category_id
            ORDER BY dns_requests DESC
            """,
            (start, end),
        ).fetchall()

    taxonomy_path = Path(__file__).resolve().parents[3] / "data" / "domains" / "taxonomy.json"
    with taxonomy_path.open("r", encoding="utf-8") as source:
        taxonomy = json.load(source)

    categories = taxonomy["categories"]

    return [
        {
            "category_id": row["category_id"],
            "label": categories.get(
                row["category_id"], {}
            ).get("label", row["category_id"]),
            "dns_requests": row["dns_requests"],
        }
        for row in rows
    ]


def get_top_domains(start, end, limit=10, database="instance/kestrel.sqlite3", exclude_unknown=False):
    with closing(connect(database)) as db:
        rows = db.execute(
            f"""
            SELECT
                domain,
                COUNT(*) AS dns_requests
            FROM dns_events e
            WHERE timestamp >= ?
              AND timestamp < ?
              {category_filter(exclude_unknown)}
            GROUP BY domain
            ORDER BY dns_requests DESC
            LIMIT ?
            """,
            (start, end, limit),
        ).fetchall()

    return [dict(row) for row in rows]


def get_client_activity(start, end, database="instance/kestrel.sqlite3", exclude_unknown=False):
    with closing(connect(database)) as db:
        rows = db.execute(
            f"""
            SELECT
                client_ip,
                COUNT(*) AS dns_requests
            FROM dns_events e
            WHERE timestamp >= ?
              AND timestamp < ?
              {category_filter(exclude_unknown)}
            GROUP BY client_ip
            ORDER BY dns_requests DESC
            """,
            (start, end),
        ).fetchall()

    return [dict(row) for row in rows]


def get_traffic_over_time(start, end, database="instance/kestrel.sqlite3", exclude_unknown=False):
    with closing(connect(database)) as db:
        rows = db.execute(
            f"""
            SELECT
                CAST(timestamp / 3600 AS INTEGER) * 3600 AS time_window,
                COUNT(*) AS dns_requests
            FROM dns_events e
            WHERE timestamp >= ?
              AND timestamp < ?
              {category_filter(exclude_unknown)}
            GROUP BY time_window
            ORDER BY time_window
            """,
            (start, end),
        ).fetchall()

    return [dict(row) for row in rows]


def get_unusual_activity(
    start, end, threshold=100, database="instance/kestrel.sqlite3", exclude_unknown=False
):
    """Find clients meeting the high DNS request-count threshold."""

    if (
        not isinstance(threshold, int)
        or isinstance(threshold, bool)
        or threshold < 1
    ):
        raise ValueError("threshold must be a positive integer")

    with closing(connect(database)) as db:
        rows = db.execute(
            f"""
            SELECT
                client_ip,
                COUNT(*) AS observed_requests
            FROM dns_events e
            WHERE timestamp >= ?
              AND timestamp < ?
              {category_filter(exclude_unknown)}
            GROUP BY client_ip
            HAVING COUNT(*) >= ?
            ORDER BY observed_requests DESC
            """,
            (start, end, threshold),
        ).fetchall()

    return [
        {
            "client_ip": row["client_ip"],
            "observed_requests": row["observed_requests"],
            "threshold": threshold,
            "window": {"start": start, "end": end},
            "rule": "high_dns_request_count",
        }
        for row in rows
    ]
