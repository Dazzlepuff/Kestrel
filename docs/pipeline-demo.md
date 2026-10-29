# File-driven pipeline demo

Run commands in PowerShell from the repository root using the existing
`.venv`. On a new machine, install `requirements.txt` first.

## Start the demo

```powershell
.\.venv\Scripts\python.exe scripts/demo_pipeline.py
```

1. **Stage 1:** Read [data/demo-websites.txt](../data/demo-websites.txt), which
   contains 100 familiar websites, one per line. Generate and send one
   Zeek-format DNS event per website through the real HTTP ingestion endpoint.
2. **Stage 2:** Print each domain's actual classification and verify analytics,
   duplicate replay, SQLite persistence, and dashboard resources.
3. **Stage 3:** Open **http://127.0.0.1:5001**. The terminal stays interactive:

```text
Website (or quit)> casinogambling.com
casinogambling.com | gambling | ml | prediction_accepted | completed
Saved. Dashboard will update automatically.
Website (or quit)> https://github.com/openai
```

Enter a domain or full HTTP(S) URL and press Enter. The URL is normalized to
its hostname and passed through the same lookup-first pipeline. The terminal
prints category, method, reason, and status. The dashboard refreshes every
three seconds; new submissions appear in **Recent classifications**, and the
totals/charts update. There is no website input form on the dashboard.

Type `quit` or `exit`, or press Ctrl+C, to stop. Use `--port 5002` if 5001
is already occupied. Stop and restart an older demo to use the latest code.

## Edit the website list

Edit `data/demo-websites.txt` to choose the websites to replay. It is an
illustrative list of familiar sites, not a ranked traffic dataset. Blank lines
and lines beginning with `#` are ignored. Full URLs are supported. Duplicate
normalized hostnames are sent once. Invalid lines report their line number
before starting the server.

To use another file:

```powershell
.\.venv\Scripts\python.exe scripts/demo_pipeline.py --websites .\my-websites.txt
```

The default file produces **100 requests across 3 clients**. Each terminal
submission adds one request from client `192.0.2.99`; the first brings the
totals to **101 requests and 4 clients**. All initial domains have one request,
so Top Domains displays ten tied entries. Recent classifications shows the
latest 20 requests. Category counts depend on your actual dataset and model.
The initial 100 requests spread across three clients do not trigger the
100-per-client activity threshold.

## Lookup data, ML, and isolation

Each run creates a fresh ignored `instance/demo-.../` directory containing
`dns.jsonl` and `demo.sqlite3`. The normal application database is not changed.

The demo reads matching known-domain records from `instance/kestrel.sqlite3`
into its isolated database. It copies real imported records, never hardcoded
category mappings. Stage 3 also copies the matching record for each entered
hostname before classification. Use `--lookup-db PATH` for another source.
If the source is missing or contains no matching records, the model handles
lookup misses; without an available model, those results remain Unknown.

`casinogambling.com` currently produces Gambling through the real model.
Predictions can change with a different bundle. An eligible exact lookup
takes priority if your dataset contains one. Low-confidence predictions remain
Unknown; the demo does not alter thresholds to force categories.

These are synthetic DNS events for real domain names. The demo does not visit
websites or capture browser traffic. DNS requests do not measure page visits or
bandwidth. For actual capture, see [the pipeline guide](architecture/minimal-pipeline.md).

## Repeat automated checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests/unit -v
.\.venv\Scripts\python.exe -m unittest discover -s tests/integration -v
.\.venv\Scripts\python.exe scripts/demo_pipeline.py --check --require-ml
```

The suites should report `OK`; the demo should print `PASS` and exit without
entering stage 3. `--require-ml` separately checks that the real model predicts
Gambling for `casinogambling.com` with an empty lookup table. This probe adds no
extra event to the 100-site dashboard. Omit the flag when checking behavior
without a model. This verifies behavior, not model accuracy.

Optional Windows + Edge browser check:

```powershell
npm install --prefix instance/browser-check --no-audit --no-fund playwright-core
node scripts/browser-check.mjs
```

The browser check starts an isolated demo, submits URLs through terminal stdin,
checks automatic dashboard updates, invalid input, repeated submissions,
dialogs, persistence after reload, and desktop/mobile layout, then closes its
server and browser. Screenshots are saved under `instance/dashboard-desktop.png`
and `instance/dashboard-mobile.png`.
