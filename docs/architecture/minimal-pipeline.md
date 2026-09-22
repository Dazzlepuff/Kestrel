# Minimal runnable pipeline

Zeek DNS JSON → Python sender → Flask HTTP endpoint → SQLite → live dashboard.
This is a local development slice. It has no captive portal, customer identity,
classification, bandwidth accounting, or alerts. The existing design previews
remain available separately. No records are inserted automatically.

From the repository root, install dependencies and start the server:

```powershell
python -m pip install -r requirements.txt
python src/kestrel/web/app.py
```

Open http://127.0.0.1:5000. In another terminal, send the synthetic fixture:

```powershell
python scripts/send_dns.py tests/fixtures/dns-sample.jsonl
```

Within three seconds, the dashboard should show `192.0.2.10` and `example.com`.
The fixture is synthetic, not captured customer activity. Replaying it does not
increase the count. SQLite persists records in `instance/kestrel.sqlite3`.
Set `KESTREL_DB` to use a separate database for a lab capture.

## Real Zeek input

Configure a Zeek sensor to emit newline-delimited JSON (for example, load
`policy/tuning/json-logs`). Pass its JSON `dns.log` to the same sender:

```powershell
python scripts/send_dns.py path/to/dns.log
```

On a Linux sensor with this repository and Python, a minimal continuous feed is:

```sh
tail -n +1 -F /path/to/dns.log | python3 scripts/send_dns.py
```

This assumes the API is reachable at the sensor's localhost, either running
there or through an SSH tunnel to the Kestrel host. The API deliberately binds
to localhost: it has no authentication and is not a public deployment server.
The sensor must see guest traffic before NAT via a mirror port or virtual switch.
Connecting a laptop to guest Wi-Fi alone does not supply that traffic.

Input fields are `ts` (Unix seconds), `uid` (Zeek connection ID), `id.orig_h`
(client IP), and `query` (domain). Other Zeek fields are ignored. A malformed
record or failed request stops the sender with its line number. Fix and replay
the file; duplicate records are ignored. This minimal sender has no durable
queue or automatic recovery, so retain source logs for replay after outages.

`POST /api/events` inserts a record; `GET /api/events` returns the all-time count
and latest 100 records. Counts measure stored DNS records, not visits or bytes.
Raw traffic should stay outside version control.

## Verification

```powershell
python -m unittest discover -s tests/integration -p test_live_pipeline.py -v
```

The check covers ingestion, retrieval, normalization, duplicate replay,
persistence after app recreation, invalid input, and the dashboard route.
Actual guest capture and gateway login require a separate network lab test.
