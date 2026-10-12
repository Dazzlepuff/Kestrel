# Minimal runnable pipeline

Zeek DNS JSON → Python sender → Flask HTTP endpoint → known-domain lookup / ML
fallback → SQLite events and classification results → analytics APIs.
This is a local development slice. It has no captive portal, customer identity,
bandwidth accounting, or alerts. The live dashboard still displays DNS events;
category totals are available from the existing summary API. The design previews
remain available separately. No records are inserted automatically.

From the repository root, install dependencies and start the server:

```powershell
python -m pip install -r requirements.txt
python -m src.kestrel.web.app
```

Open http://127.0.0.1:5000. In another terminal, send the synthetic fixture:

```powershell
python scripts/send_dns.py tests/fixtures/dns-sample.jsonl
```

Within three seconds, the dashboard should show `192.0.2.10` and `example.com`.
The fixture is synthetic, not captured customer activity. Replaying it does not
increase the count. SQLite persists records in `instance/kestrel.sqlite3`.
Set `KESTREL_DB` to use a separate database for a lab capture.

## Domain classification

Import the compiled dataset into the default database once:

```powershell
python -m src.kestrel.storage.domain_import
```

For a custom database, call `import_domains(csv_path, database=...)` from
`src.kestrel.storage.domain_import`. Only eligible source-mapped/refined exact
hostname matches supply lookup categories; arbitrary parent/subdomain labels
are not inherited.

For ML fallback, use the notebook environment with both sets of requirements:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r notebooks/requirements-ml.txt
$env:KESTREL_MODEL_BUNDLE = 'models/experiments/20261006T035917820418Z/selected'
.\.venv\Scripts\python.exe -m src.kestrel.web.app
```

Set `KESTREL_MODEL_BUNDLE` to the selected bundle from your own completed run.
Without this setting, the application selects the newest timestamp-named run
containing both `selected/weights.pt` and `selected/metadata.json`. It loads the
model once, on the first lookup miss. Restart the app after changing the model.
`KESTREL_DATASET_VERSION` defaults to `domains-v1`; set it to the version of the
dataset you imported.

Ingestion synchronously stores the classification in `classification_results`
in the same transaction as the DNS event. Accepted predictions use method `ml`;
below-threshold predictions use `unknown` / `low_confidence`. Softmax scores are
uncalibrated, so stored confidence remains null. Missing models/dependencies
produce completed `unknown` / `model_unavailable` results. Unsupported hostnames
remain stored as `unknown` / `invalid_hostname`. Inference errors are logged and
stored with status `failed` and reason `classification_failed`; replay retries
failed results. Completed results are preserved on replay. Replaying older DNS
events with no classification also fills their classification records.

The first ML request can take longer while dependencies and weights load.
Existing event API response fields remain unchanged. Query `/api/summary` with
the desired start/end timestamps to see category and classification-method counts.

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
