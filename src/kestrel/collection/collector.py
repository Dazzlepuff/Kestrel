"""Allowlisted UDP receiver with a bounded durable HTTP delivery queue."""
import ipaddress
from contextlib import closing
import json
import logging
import os
from pathlib import Path
import signal
import socket
import sqlite3
import threading
import time
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from .unbound import parse_unbound

LOGGER = logging.getLogger(__name__)


class Spool:
    def __init__(self, path, limit=100000):
        self.path, self.limit = str(path), limit
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE IF NOT EXISTS queue (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def enqueue(self, event):
        with closing(self.connect()) as db, db:
            if db.execute('SELECT COUNT(*) FROM queue').fetchone()[0] >= self.limit:
                return False
            db.execute('INSERT INTO queue(payload) VALUES (?)', (json.dumps(event),))
        return True

    def deliver_one(self, endpoint, token):
        with closing(self.connect()) as db:
            row = db.execute('SELECT id, payload FROM queue ORDER BY id LIMIT 1').fetchone()
        if row is None:
            return False
        request = Request(endpoint, data=row[1].encode(), headers={
            'Content-Type': 'application/json', 'Authorization': f'Bearer {token}'}, method='POST')
        with urlopen(request, timeout=30) as response:
            if response.status not in (200, 201):
                raise RuntimeError(f'Unexpected API response: {response.status}')
        with closing(self.connect()) as db, db:
            db.execute('DELETE FROM queue WHERE id = ?', (row[0],))
        return True


def receive_one(sock, spool, allowed, timezone_name, keep_raw):
    """Receive one datagram. Return status without logging private payloads."""
    payload, source = sock.recvfrom(65535)
    if ipaddress.ip_address(source[0]) not in allowed:
        return 'rejected_sender'
    event = parse_unbound(payload, sender_ip=source[0], timezone_name=timezone_name, keep_raw=keep_raw)
    if event is None:
        return 'ignored'
    return 'queued' if spool.enqueue(event) else 'queue_full'


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    token = os.environ['KESTREL_INGEST_TOKEN']
    if not token:
        raise ValueError('KESTREL_INGEST_TOKEN must be nonempty')
    allowed = {ipaddress.ip_address(value.strip()) for value in
               os.environ.get('KESTREL_SYSLOG_SENDERS', '10.10.10.1').split(',')}
    zone = os.environ.get('KESTREL_SYSLOG_TIMEZONE', 'UTC')
    ZoneInfo(zone)  # Fail at startup on configuration errors.
    spool = Spool(os.environ.get('KESTREL_SPOOL', 'instance/collector.sqlite3'),
                  int(os.environ.get('KESTREL_QUEUE_LIMIT', '100000')))
    endpoint = os.environ.get('KESTREL_API_URL', 'http://web:8000/api/events')
    keep_raw = os.environ.get('KESTREL_KEEP_RAW', 'false').lower() == 'true'
    stop = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stop.set())

    def deliver():
        delay = 1
        while not stop.is_set():
            try:
                if spool.deliver_one(endpoint, token):
                    delay = 1
                    continue
                stop.wait(0.5)
            except Exception as error:
                # Do not print raw messages or tokens; persist until delivery.
                LOGGER.warning('API delivery deferred (%s); retry in %ss', type(error).__name__, delay)
                stop.wait(delay)
                delay = min(delay * 2, 30)

    worker = threading.Thread(target=deliver, daemon=True)
    worker.start()
    counts = {}
    next_report = time.monotonic() + 60
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1024 * 1024)
        sock.bind(('0.0.0.0', int(os.environ.get('KESTREL_SYSLOG_PORT', '5514'))))
        sock.settimeout(1)
        LOGGER.info('UDP collector listening; allowed senders: %s', ','.join(map(str, allowed)))
        while not stop.is_set():
            try:
                status = receive_one(sock, spool, allowed, zone, keep_raw)
                counts[status] = counts.get(status, 0) + 1
            except socket.timeout:
                pass
            if time.monotonic() >= next_report:
                LOGGER.info('Receive counters: %s', counts)
                next_report = time.monotonic() + 60
    stop.set()
    worker.join(timeout=35)


if __name__ == '__main__':
    main()
