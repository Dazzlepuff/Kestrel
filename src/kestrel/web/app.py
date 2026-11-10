
"""Minimal local DNS ingestion and dashboard server."""

import hashlib
import ipaddress
import json
import math
import os
import hmac
import sqlite3
import time
import uuid
from urllib.parse import urlsplit
from contextlib import contextmanager
from pathlib import Path

from flask import Flask, jsonify, render_template, request, Response
import idna

from src.kestrel.storage.database import initialize_database, connect as open_database
from src.kestrel.classification.pipeline import DomainClassificationPipeline
from src.kestrel.analytics.queries import (
    get_category_counts,
    get_top_domains,
    get_client_activity,
    get_traffic_over_time,
    get_unusual_activity,
    category_filter,
)


def normalize_website(website):
    """Extract a validated IDNA hostname from a domain or HTTP(S) URL."""
    if not isinstance(website, str):
        raise ValueError("Enter a domain or an http/https URL")
    website = website.strip()
    if not website or len(website) > 4096 or any(char.isspace() for char in website):
        raise ValueError("Enter a domain or URL without spaces")
    parsed = urlsplit(website if "://" in website else "//" + website)
    if parsed.scheme and parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("Use an http or https URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Use a URL without credentials")
    host = parsed.hostname
    # Reading port also validates malformed/out-of-range port values.
    _ = parsed.port
    if not host:
        raise ValueError("Enter a valid hostname")
    host = idna.encode(host.rstrip(".").lower(), uts46=True,
                       transitional=False).decode("ascii")
    if len(host) > 253 or "." not in host or host.rsplit(".", 1)[-1].isdigit():
        raise ValueError("Enter a website hostname, not an IP address or local name")
    return host


def create_app(database=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

    path = Path(
        database or os.environ.get("KESTREL_DB", "instance/kestrel.sqlite3")
    )
    path.parent.mkdir(parents=True, exist_ok=True)

    initialize_database(str(path))
    classifier = DomainClassificationPipeline()
    token = os.environ.get('KESTREL_INGEST_TOKEN', '')
    username = os.environ.get('KESTREL_DASHBOARD_USER', '')
    password = os.environ.get('KESTREL_DASHBOARD_PASSWORD', '')
    if bool(username) != bool(password):
        raise ValueError('Set both dashboard username and password')

    @app.before_request
    def authenticate():
        if request.path == '/healthz':
            return None
        if request.path == '/api/events' and request.method == 'POST':
            if token and not hmac.compare_digest(
                request.headers.get('Authorization', ''), f'Bearer {token}'
            ):
                return jsonify(error='Invalid ingestion token'), 401
        elif username:
            auth = request.authorization
            if (not auth or auth.type != 'basic'
                    or not hmac.compare_digest((auth.username or '').encode(), username.encode())
                    or not hmac.compare_digest((auth.password or '').encode(), password.encode())):
                return Response('Authentication required', 401,
                                {'WWW-Authenticate': 'Basic realm="Kestrel"'})

    @app.after_request
    def privacy_headers(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    @contextmanager
    def connect():
        connection = open_database(path)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def exclude_unknown():
        value = request.args.get('exclude_unknown', 'false').lower()
        if value not in {'true', 'false', '1', '0'}:
            raise ValueError('exclude_unknown must be true or false')
        return value in {'true', '1'}


    @app.get("/")
    def dashboard():
        return render_template("dashboard.html")

    @app.get("/dashboard")
    def dashboard_page():
        return render_template("dashboard.html")


    @app.get('/healthz')
    def health():
        try:
            with connect() as db:
                db.execute('SELECT event_id FROM dns_events LIMIT 1').fetchone()
            return jsonify(status='ok')
        except sqlite3.Error:
            return jsonify(status='unavailable'), 503

    @app.post("/api/events")
    def ingest():
        return store_event(request.get_json(silent=True))

    @app.post("/api/test-domain")
    def test_domain():
        """Record a synthetic event for a hostname without visiting the website."""
        data = request.get_json(silent=True)
        try:
            host = normalize_website(data.get("website") if isinstance(data, dict) else None)
        except (ValueError, idna.IDNAError) as error:
            return jsonify(error=str(error)), 400
        return store_event({"ts": time.time(), "uid": "manual-" + uuid.uuid4().hex,
                            "id.orig_h": "192.0.2.99", "query": host,
                            "source": "manual-test"})

    def store_event(event):

        try:
            if not isinstance(event, dict):
                raise ValueError("Expected a JSON object")

            timestamp = event["ts"]
            if (
                isinstance(timestamp, bool)
                or not isinstance(timestamp, (int, float))
            ):
                raise ValueError("ts must be a Unix timestamp")

            if not math.isfinite(timestamp) or not 0 <= timestamp <= 253402300799:
                raise ValueError("ts is outside the supported range")

            client_ip = str(ipaddress.ip_address(event["id.orig_h"]))
            domain = event["query"]

            if (
                not isinstance(domain, str)
                or not domain.strip()
                or len(domain) > 253
            ):
                raise ValueError(
                    "query must be a domain string of 1–253 characters"
                )

            domain = domain.strip().rstrip(".").lower()

            if not domain or any(ord(char) < 33 for char in domain):
                raise ValueError("query contains invalid characters")

            uid = event["uid"]
            if not isinstance(uid, str) or not 1 <= len(uid) <= 128:
                raise ValueError("uid must be a nonempty Zeek connection ID")

            metadata = {
                'source': event.get('source', 'zeek'),
                'query_type': event.get('qtype_name'),
                'query_class': event.get('qclass_name'),
                'received_at': event.get('received_at'),
                'sender_ip': event.get('sender_ip'),
                'timestamp_source': event.get('timestamp_source'),
                'raw_message': event.get('raw_message'),
            }
            for key, limit in [('source', 64), ('query_type', 32), ('query_class', 32),
                               ('timestamp_source', 32), ('raw_message', 16384)]:
                value = metadata[key]
                if value is not None and (not isinstance(value, str) or len(value) > limit):
                    raise ValueError(f'Invalid {key}')
            if not metadata['source']:
                raise ValueError('source must be nonempty')
            if metadata['sender_ip'] is not None:
                metadata['sender_ip'] = str(ipaddress.ip_address(metadata['sender_ip']))
            received = metadata['received_at']
            if received is not None and (isinstance(received, bool)
                    or not isinstance(received, (int, float))
                    or not math.isfinite(received) or not 0 <= received <= 253402300799):
                raise ValueError('Invalid received_at')

        except (KeyError, ValueError, TypeError, OverflowError) as error:
            return jsonify(error=str(error)), 400

        # Identical replays are safe; distinct DNS events remain distinct.
        identity = json.dumps(
            [uid, timestamp, client_ip, domain],
            separators=(",", ":"),
        )
        event_id = hashlib.sha256(identity.encode()).hexdigest()

        with connect() as db:
            result = db.execute(
                """
                INSERT OR IGNORE INTO dns_events
                    (event_id, timestamp, client_ip, domain)
                VALUES (?, ?, ?, ?)
                """,
                (event_id, timestamp, client_ip, domain),
            )
            inserted = result.rowcount == 1
            if inserted:
                db.execute('''INSERT INTO dns_event_metadata
                    (event_id, source, query_type, query_class, received_at,
                     sender_ip, timestamp_source, raw_message)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', (event_id, *metadata.values()))
            classifier.classify_and_store(db, event_id, domain)
            classification = dict(db.execute(
                "SELECT category_id, method, reason, status, model_version "
                "FROM classification_results WHERE event_id = ?", (event_id,)
            ).fetchone())

        return jsonify(stored=inserted, event_id=event_id, domain=domain,
                       classification=classification), (
            201 if inserted else 200
        )

    @app.get("/api/events")
    def events():
        with connect() as db:
            total = db.execute(
                "SELECT COUNT(*) FROM dns_events"
            ).fetchone()[0]

            rows = db.execute(
                """
                SELECT timestamp, client_ip, domain
                FROM dns_events
                ORDER BY timestamp DESC, event_id DESC
                LIMIT 100
                """
            ).fetchall()

        return jsonify(total=total, events=[dict(row) for row in rows])

    @app.get("/api/recent-classifications")
    def recent_classifications():
        try:
            hidden = exclude_unknown()
        except ValueError as error:
            return jsonify(error=str(error)), 400
        with connect() as db:
            rows = db.execute(f"""
                SELECT e.timestamp, e.domain, e.client_ip, c.category_id,
                       c.method, c.reason, c.status, c.model_version
                FROM dns_events e LEFT JOIN classification_results c
                  ON e.event_id = c.event_id
                WHERE 1=1 {category_filter(hidden)}
                ORDER BY e.timestamp DESC, e.event_id DESC LIMIT 20
            """).fetchall()
        return jsonify(events=[dict(row) for row in rows])

    @app.get("/api/summary")
    def summary():
        try:
            hidden = exclude_unknown()
            start = float(request.args["start"])
            end = float(request.args["end"])

            if not math.isfinite(start) or not math.isfinite(end):
                raise ValueError("Timestamps must be finite")

            if start < 0 or end < 0 or end <= start:
                return jsonify(error="end must be greater than start"), 400

            with connect() as db:
                total = db.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM dns_events e
                    WHERE timestamp >= ? AND timestamp < ?
                      {category_filter(hidden)}
                    """,
                    (start, end),
                ).fetchone()[0]

                active_clients = db.execute(
                    f"""
                    SELECT COUNT(DISTINCT client_ip)
                    FROM dns_events e
                    WHERE timestamp >= ? AND timestamp < ?
                      {category_filter(hidden)}
                    """,
                    (start, end),
                ).fetchone()[0]

                pending = db.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM classification_results c
                    JOIN dns_events e ON e.event_id = c.event_id
                    WHERE c.status = 'pending'
                      AND e.timestamp >= ? AND e.timestamp < ?
                      {category_filter(hidden)}
                    """,
                    (start, end),
                ).fetchone()[0]

                classification_counts = db.execute(
                    f"""
                    SELECT c.method, COUNT(*) AS count
                    FROM classification_results c
                    JOIN dns_events e ON e.event_id = c.event_id
                    WHERE c.status = 'completed'
                      AND e.timestamp >= ? AND e.timestamp < ?
                      {category_filter(hidden)}
                    GROUP BY c.method
                    """,
                    (start, end),
                ).fetchall()

                all_requests = db.execute(
                    'SELECT COUNT(*) FROM dns_events WHERE timestamp >= ? AND timestamp < ?',
                    (start, end),
                ).fetchone()[0] if hidden else total

            return jsonify(
                window={"start": start, "end": end},
                total_dns_requests=total,
                active_clients=active_clients,
                pending_classifications=pending,
                excluded_dns_requests=all_requests - total,
                category_counts=get_category_counts(
                    start, end, database=str(path), exclude_unknown=hidden
                ),
                classification_counts={
                    row["method"]: row["count"]
                    for row in classification_counts
                },
            )

        except (KeyError, TypeError, ValueError):
            return jsonify(
                error="start and end must be Unix timestamps"
            ), 400

    @app.get("/api/top-domains")
    def top_domains():
        try:
            hidden = exclude_unknown()
            start = float(request.args["start"])
            end = float(request.args["end"])

            if not math.isfinite(start) or not math.isfinite(end):
                raise ValueError("Timestamps must be finite")

            if start < 0 or end < 0 or end <= start:
                return jsonify(error="end must be greater than start"), 400

            return jsonify(
                window={"start": start, "end": end},
                domains=get_top_domains(
                    start, end, database=str(path), exclude_unknown=hidden
                ),
            )

        except (KeyError, TypeError, ValueError):
            return jsonify(
                error="start and end must be Unix timestamps"
            ), 400

    @app.get("/api/client-activity")
    def client_activity():
        try:
            hidden = exclude_unknown()
            start = float(request.args["start"])
            end = float(request.args["end"])

            if not math.isfinite(start) or not math.isfinite(end):
                raise ValueError("Timestamps must be finite")

            if start < 0 or end < 0 or end <= start:
                return jsonify(error="end must be greater than start"), 400

            return jsonify(
                window={"start": start, "end": end},
                clients=get_client_activity(
                    start, end, database=str(path), exclude_unknown=hidden
                ),
            )

        except (KeyError, TypeError, ValueError):
            return jsonify(
                error="start and end must be Unix timestamps"
            ), 400

    @app.get("/api/traffic-over-time")
    def traffic_over_time():
        try:
            hidden = exclude_unknown()
            start = float(request.args["start"])
            end = float(request.args["end"])

            if not math.isfinite(start) or not math.isfinite(end):
                raise ValueError("Timestamps must be finite")

            if start < 0 or end < 0 or end <= start:
                return jsonify(error="end must be greater than start"), 400

            return jsonify(
                window={"start": start, "end": end},
                traffic=get_traffic_over_time(
                    start, end, database=str(path), exclude_unknown=hidden
                ),
            )

        except (KeyError, TypeError, ValueError):
            return jsonify(
                error="start and end must be Unix timestamps"
            ), 400

    @app.get("/api/alerts")
    def alerts():
        try:
            hidden = exclude_unknown()
            start = float(request.args["start"])
            end = float(request.args["end"])

            if not math.isfinite(start) or not math.isfinite(end):
                raise ValueError("Timestamps must be finite")

            if start < 0 or end < 0 or end <= start:
                return jsonify(error="end must be greater than start"), 400

            return jsonify(
                window={"start": start, "end": end},
                alerts=get_unusual_activity(
                    start, end, database=str(path), exclude_unknown=hidden
                ),
            )

        except (KeyError, TypeError, ValueError):
            return jsonify(
                error="start and end must be Unix timestamps"
            ), 400

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
