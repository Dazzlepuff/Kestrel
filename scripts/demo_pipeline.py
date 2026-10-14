"""Replay websites from a text file, then accept live terminal submissions."""
import argparse
from contextlib import closing
import json
import logging
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from werkzeug.serving import make_server
from src.kestrel.classification.pipeline import DomainClassificationPipeline
from src.kestrel.web.app import create_app, normalize_website


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_websites(path):
    """Read one domain/URL per line, preserving order and rejecting bad input."""
    domains = []
    for number, line in enumerate(Path(path).read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        try:
            domain = normalize_website(line)
        except ValueError as error:
            raise ValueError(f'{path}:{number}: {error}') from error
        if domain not in domains:
            domains.append(domain)
    if not domains:
        raise ValueError(f'{path}: no websites found')
    return domains


def copy_lookup_records(source, database, domains):
    """Copy only real matching lookup records, without modifying the source."""
    if not source.is_file():
        return 0
    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as src:
        if not src.execute("SELECT 1 FROM sqlite_master WHERE name='known_domains'").fetchone():
            return 0
        with closing(sqlite3.connect(database)) as dest, dest:
            copied = 0
            for domain in domains:
                cursor = src.execute('SELECT * FROM known_domains WHERE domain = ?', (domain,))
                row = cursor.fetchone()
                if row:
                    columns = ', '.join('"' + item[0] + '"' for item in cursor.description)
                    placeholders = ', '.join('?' for _ in row)
                    dest.execute(f'INSERT OR REPLACE INTO known_domains ({columns}) VALUES ({placeholders})', row)
                    copied += 1
    return copied


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify the file replay and exit')
    parser.add_argument('--port', type=int, default=5001)
    parser.add_argument('--websites', type=Path, default=ROOT / 'data/demo-websites.txt')
    parser.add_argument('--lookup-db', type=Path, default=ROOT / 'instance/kestrel.sqlite3',
                        help='Read-only source of existing known-domain records')
    parser.add_argument('--require-ml', action='store_true',
                        help='Also check casinogambling.com directly against the real model')
    args = parser.parse_args()
    try:
        domains = read_websites(args.websites)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    folder = ROOT / 'instance'
    folder.mkdir(exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix='demo-', dir=folder))
    database = run / 'demo.sqlite3'
    app = create_app(database)
    copied = copy_lookup_records(args.lookup_db, database, domains)
    now = int(time.time())
    events = [{'ts': now - 60 - (index % 6) * 3600, 'uid': f'demo-{index}',
               'id.orig_h': f'192.0.2.{10 + index % 3}', 'query': domain}
              for index, domain in enumerate(domains)]
    total = len(events)
    fixture = run / 'dns.jsonl'
    fixture.write_text(''.join(json.dumps(e) + '\n' for e in events), encoding='utf-8')
    logging.getLogger('werkzeug').setLevel(logging.ERROR)
    server = make_server('127.0.0.1', 0 if args.check else args.port, app)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f'http://127.0.0.1:{server.server_port}'

    def get(path):
        with urlopen(base + path, timeout=60) as response:
            return json.load(response)

    def send():
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/send_dns.py'),
                                 str(fixture), '--url', base + '/api/events'],
                                cwd=ROOT, capture_output=True, text=True, timeout=max(180, total * 2))
        require(result.returncode == 0, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    try:
        print(f'DEMO | database: {database}', flush=True)
        print(f'1. {total} websites from {args.websites} -> JSON sender -> Flask', flush=True)
        print(f'Copied {copied} existing lookup records from {args.lookup_db} (read-only).', flush=True)
        if not copied:
            print('No matching lookup records available; the real ML fallback will handle misses.', flush=True)
        sent = send()
        require(len(sent) == total and all(r['stored'] for r in sent), 'Initial ingestion failed')
        print('2. SQLite classifications -> analytics', flush=True)
        with closing(sqlite3.connect(database)) as db:
            rows = db.execute("""SELECT e.domain, c.category_id, c.method, c.reason, c.status
                FROM dns_events e JOIN classification_results c ON e.event_id=c.event_id
                ORDER BY e.domain""").fetchall()
        print('DOMAIN | CATEGORY | METHOD | REASON | STATUS', flush=True)
        for row in rows:
            print(' | '.join(map(str, row)), flush=True)
        require(len(rows) == total and all(row[4] == 'completed' for row in rows), 'Classification failed')
        if any(row[3] == 'model_unavailable' for row in rows):
            print('NOTE: ML unavailable; lookup misses are saved as Unknown.', flush=True)
        window = f'?start={now - 86400}&end={now + 1}'
        summary = get('/api/summary' + window)
        require(summary['total_dns_requests'] == total, 'Wrong request count')
        require(summary['active_clients'] == min(3, total), 'Wrong client count')
        require(sum(summary['classification_counts'].values()) == total, 'Missing classifications')
        require(sum(r['dns_requests'] for r in summary['category_counts']) == total, 'Category totals differ')
        for route, key in [('client-activity', 'clients'), ('traffic-over-time', 'traffic')]:
            require(sum(r['dns_requests'] for r in get('/api/' + route + window)[key]) == total,
                    f'{route} totals differ')
        top = get('/api/top-domains' + window)['domains']
        require(len(top) == min(10, total) and all(r['dns_requests'] == 1 for r in top),
                'Top domains should contain up to ten one-request websites')
        client_counts = {ip: sum(e['id.orig_h'] == ip for e in events)
                         for ip in {e['id.orig_h'] for e in events}}
        expected_alerts = {ip for ip, count in client_counts.items() if count >= 100}
        require({r['client_ip'] for r in get('/api/alerts' + window)['alerts']} == expected_alerts,
                'Wrong alerts')
        replay = send()
        require(len(replay) == total and not any(r['stored'] for r in replay), 'Replay inserted duplicates')
        require(get('/api/events')['total'] == total, 'Replay changed total')
        require(create_app(database).test_client().get('/api/events').json['total'] == total,
                'App recreation lost records')
        for route in ['/', '/dashboard', '/static/js/kestrel.js', '/static/css/kestrel.css',
                      '/api/recent-classifications']:
            with urlopen(base + route, timeout=30) as response:
                require(response.status == 200, f'UI resource failed: {route}')
        if args.require_ml:
            # Separate empty lookup database proves this is model inference. It
            # does not add an extra website to the file-driven dashboard totals.
            with closing(sqlite3.connect(':memory:')) as probe:
                probe.row_factory = sqlite3.Row
                probe.execute('CREATE TABLE known_domains (domain, category, lookup_eligible, label_status)')
                prediction = DomainClassificationPipeline()._classify(probe, 'casinogambling.com')
            require((prediction['category_id'], prediction['method'], prediction['reason']) ==
                    ('gambling', 'ml', 'prediction_accepted'), f'ML check failed: {prediction}')
            print('ML CHECK: casinogambling.com | gambling | ml | prediction_accepted', flush=True)
        print(f'PASS: {total} requests, {min(3, total)} clients; classification, analytics, replay, persistence and UI resources.',
              flush=True)
        if not args.check:
            print(f'3. Open {base} in your browser. Dashboard refreshes every 3 seconds.', flush=True)
            print('Type a domain or URL below and press Enter. Type quit or press Ctrl+C to stop.', flush=True)
            while True:
                try:
                    website = input('Website (or quit)> ').strip()
                except EOFError:
                    break
                if website.lower() in {'quit', 'exit'}:
                    break
                if not website:
                    continue
                try:
                    domain = normalize_website(website)
                    copy_lookup_records(args.lookup_db, database, [domain])
                    request = Request(base + '/api/test-domain',
                                      data=json.dumps({'website': website}).encode(),
                                      headers={'Content-Type': 'application/json'}, method='POST')
                    with urlopen(request, timeout=60) as response:
                        result = json.load(response)
                    classification = result['classification']
                    print(' | '.join([result['domain'], classification['category_id'],
                                      classification['method'], classification['reason'],
                                      classification['status']]), flush=True)
                    print('Saved. Dashboard will update automatically.', flush=True)
                except HTTPError as error:
                    print(f'Request rejected: {error.read().decode()}', flush=True)
                except (ValueError, URLError, TimeoutError) as error:
                    print(f'Could not test website: {error}', flush=True)
    except KeyboardInterrupt:
        print('\nStopped.', flush=True)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


if __name__ == '__main__':
    main()
