"""Minimal local DNS ingestion and dashboard server."""
import hashlib
import ipaddress
import json
import math
import os
from pathlib import Path
import sqlite3
from contextlib import contextmanager

from flask import Flask, jsonify, render_template, request


def create_app(database=None):
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = 64 * 1024
    path = Path(database or os.environ.get('KESTREL_DB', 'instance/kestrel.sqlite3'))
    path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def connect():
        connection = sqlite3.connect(path)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    with connect() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS dns_events (
            event_id TEXT PRIMARY KEY, timestamp REAL NOT NULL,
            client_ip TEXT NOT NULL, domain TEXT NOT NULL)''')

    @app.get('/')
    def dashboard():
        return render_template('live.html')

    @app.post('/api/events')
    def ingest():
        event = request.get_json(silent=True)
        try:
            if not isinstance(event, dict):
                raise ValueError('Expected a JSON object')
            timestamp = event['ts']
            if isinstance(timestamp, bool) or not isinstance(timestamp, (int, float)):
                raise ValueError('ts must be a Unix timestamp')
            if not math.isfinite(timestamp) or not 0 <= timestamp <= 253402300799:
                raise ValueError('ts is outside the supported range')
            client_ip = str(ipaddress.ip_address(event['id.orig_h']))
            domain = event['query']
            if not isinstance(domain, str) or not domain.strip() or len(domain) > 253:
                raise ValueError('query must be a domain string of 1–253 characters')
            domain = domain.strip().rstrip('.').lower()
            if not domain or any(ord(char) < 33 for char in domain):
                raise ValueError('query contains invalid characters')
            uid = event['uid']
            if not isinstance(uid, str) or not 1 <= len(uid) <= 128:
                raise ValueError('uid must be a nonempty Zeek connection ID')
        except (KeyError, ValueError, TypeError) as error:
            return jsonify(error=str(error)), 400
        # Identical replays are safe; DNS records sharing a connection ID remain distinct.
        identity = json.dumps([uid, timestamp, client_ip, domain], separators=(',', ':'))
        event_id = hashlib.sha256(identity.encode()).hexdigest()
        with connect() as db:
            result = db.execute('INSERT OR IGNORE INTO dns_events VALUES (?, ?, ?, ?)',
                                (event_id, timestamp, client_ip, domain))
            inserted = result.rowcount == 1
        return jsonify(stored=inserted, event_id=event_id), 201 if inserted else 200

    @app.get('/api/events')
    def events():
        with connect() as db:
            total = db.execute('SELECT COUNT(*) FROM dns_events').fetchone()[0]
            rows = db.execute('''SELECT timestamp, client_ip, domain FROM dns_events
                                 ORDER BY timestamp DESC, event_id DESC LIMIT 100''').fetchall()
        return jsonify(total=total, events=[dict(row) for row in rows])

    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', port=5000, debug=False)
