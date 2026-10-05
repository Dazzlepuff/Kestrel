"""Analytics queries for Kestrel."""

from src.kestrel.storage.database import connect


def get_category_counts(database="instance/kestrel.sqlite3"):
    with connect(database) as db:
        rows = db.execute(
            """
            SELECT
                c.category_id,
                COUNT(*) AS dns_requests
            FROM classification_results c
            WHERE c.status = 'completed'
            GROUP BY c.category_id
            ORDER BY dns_requests DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


def get_top_domains(database="instance/kestrel.sqlite3", limit=10):
    with connect(database) as db:
        rows = db.execute(
            """
            SELECT
                domain,
                COUNT(*) AS dns_requests
            FROM dns_events
            GROUP BY domain
            ORDER BY dns_requests DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [dict(row) for row in rows]


def get_client_activity(database="instance/kestrel.sqlite3"):
    with connect(database) as db:
        rows = db.execute(
            """
            SELECT
                client_ip,
                COUNT(*) AS dns_requests
            FROM dns_events
            GROUP BY client_ip
            ORDER BY dns_requests DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


def get_traffic_over_time(database="instance/kestrel.sqlite3"):
    with connect(database) as db:
        rows = db.execute(
            """
            SELECT
                CAST(timestamp / 3600 AS INTEGER) * 3600 AS time_window,
                COUNT(*) AS dns_requests
            FROM dns_events
            GROUP BY time_window
            ORDER BY time_window
            """
        ).fetchall()

    return [dict(row) for row in rows]
