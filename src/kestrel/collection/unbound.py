"""Parse query-only Unbound messages in BSD/RFC5424 syslog envelopes.

Fixtures are synthetic. No attempt is made to interpret replies or resolver
diagnostics as queries. BSD timestamps use the configured firewall timezone.
"""
from datetime import datetime, timezone
import ipaddress
import re
import time
import uuid
from zoneinfo import ZoneInfo


BSD = re.compile(r'^(?:<\d{1,3}>)?(?P<stamp>[A-Z][a-z]{2}\s+\d{1,2} \d{2}:\d{2}:\d{2}) '
                 r'(?:(?P<host>\S+) )?unbound(?:\[\d+(?::\d+)?\])?:\s*(?P<body>.*)$')
RFC5424 = re.compile(r'^<\d{1,3}>1 (?P<stamp>\S+) \S+ unbound \S+ \S+ '
                     r'(?:-|(?:\[(?:[^\]\\]|\\.)*\])+)(?: (?P<body>.*))?$')
FILE = re.compile(r'^\[(?P<epoch>\d+(?:\.\d+)?)\]\s+unbound\[\d+(?::\d+)?\]:?\s*(?P<body>.*)$')
QUERY = re.compile(r'^(?:\[\d+:\d+\]\s+)?(?:info:\s+(?:query:\s+)?|query:\s+)'
                   r'(?P<client>\S+) (?P<domain>\S+) (?P<qtype>[A-Z][A-Z0-9]*|TYPE\d+) '
                   r'(?P<qclass>IN|CH|HS|CLASS\d+)\s*$')


def parse_unbound(payload, *, received_at=None, sender_ip=None, timezone_name='UTC', keep_raw=False):
    """Return an event compatible with /api/events, or None for other logs.

    A fresh UID represents each received query, even identical queries within
    one second. The collector persists that UID before retrying HTTP delivery.
    UDP duplicates cannot be identified reliably from Unbound's log format.
    """
    received_at = time.time() if received_at is None else received_at
    if isinstance(payload, bytes):
        try:
            payload = payload.decode('utf-8')
        except UnicodeDecodeError:
            return None
    if not isinstance(payload, str) or len(payload) > 16384 or '\n' in payload.rstrip('\r\n'):
        return None
    line = payload.rstrip('\r\n')
    envelope = RFC5424.fullmatch(line)
    kind = 'rfc5424'
    if envelope is None:
        envelope = BSD.fullmatch(line)
        kind = 'bsd'
    if envelope is None:
        envelope = FILE.fullmatch(line)
        kind = 'file'
    if envelope is None:
        return None
    query = QUERY.fullmatch(envelope['body'] or '')
    if query is None:
        return None
    try:
        client = str(ipaddress.ip_address(query['client']))
        timestamp_source = 'syslog'
        if kind == 'file':
            timestamp = float(envelope['epoch'])
        elif kind == 'rfc5424':
            stamp = envelope['stamp']
            if stamp == '-':
                timestamp, timestamp_source = received_at, 'received'
            else:
                parsed = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
                if parsed.tzinfo is None:
                    return None
                timestamp = parsed.timestamp()
        else:
            zone = ZoneInfo(timezone_name)
            now = datetime.fromtimestamp(received_at, zone)
            # RFC3164 omits the year; use the closest valid date around receipt.
            dates = []
            for year in (now.year - 1, now.year, now.year + 1):
                try:
                    dt = datetime.strptime(f"{year} {envelope['stamp']}", '%Y %b %d %H:%M:%S')
                    dates.append(dt.replace(tzinfo=zone).timestamp())
                except ValueError:
                    continue
            timestamp = min(dates, key=lambda value: abs(value - received_at))
        if not 0 <= timestamp <= 253402300799:
            return None
        domain = query['domain'].rstrip('.').lower()
        if not domain or len(domain) > 253 or any(ord(c) < 33 or ord(c) == 127 for c in domain):
            return None
    except (ValueError, OverflowError, OSError):
        return None
    return {
        'uid': f'unbound-{uuid.uuid4().hex}', 'ts': timestamp,
        'id.orig_h': client, 'query': domain, 'qtype_name': query['qtype'],
        'qclass_name': query['qclass'], 'source': 'pfsense-unbound',
        'received_at': received_at, 'sender_ip': sender_ip,
        'timestamp_source': timestamp_source,
        'raw_message': line if keep_raw else None,
    }
