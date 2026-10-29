"""Forward newline-delimited Zeek DNS JSON from a file or stdin."""
import argparse
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def send_event(event, endpoint):
    headers = {'Content-Type': 'application/json'}
    if os.environ.get('KESTREL_INGEST_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['KESTREL_INGEST_TOKEN']
    request = Request(endpoint, data=json.dumps(event).encode(),
                      headers=headers, method='POST')
    # The first lookup miss may need to load the local ML bundle.
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', nargs='?', help='JSON lines file; otherwise read stdin')
    parser.add_argument('--url', default='http://127.0.0.1:5000/api/events')
    args = parser.parse_args()
    stream = open(args.file, encoding='utf-8') if args.file else sys.stdin
    try:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                result = send_event(json.loads(line), args.url)
                print(json.dumps(result), flush=True)
            except (ValueError, HTTPError, URLError, TimeoutError) as error:
                print(f'Line {number} failed: {error}. Replay the input after fixing the error.',
                      file=sys.stderr)
                return 1
    finally:
        if args.file:
            stream.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
