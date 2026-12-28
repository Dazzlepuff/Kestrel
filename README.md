# Kestrel

Kestrel turns DNS queries from an authorized network into a dashboard of client activity, domain categories and changes over time. It runs on Python, Flask and SQLite, with an optional PyTorch classifier.

![Kestrel dashboard with simulated activity for eight client addresses](docs/dashboard-example.png)

*Dashboard preview using 525 synthetic events and example domains. All categories in the preview were assigned for display.*

## How a query becomes a chart

1. The [collector](src/kestrel/collection/collector.py) accepts DNS telemetry, including pfSense Unbound logs. Flask stores events in SQLite.
2. The [classifier](src/kestrel/classification/pipeline.py) looks for an eligible domain match first. When none is available, it can use a local model. Uncertain predictions stay **Unknown**.
3. The [dashboard](src/kestrel/web/README.md) aggregates activity by client address, category, domain and time. The Unknown filter changes the view while retaining the source events.

DNS queries alone cannot establish who visited a website, the time spent there or the amount of data transferred. Cached and external DNS lookups can limit visibility.

## Try the sample pipeline

From the repository root in a clean Python environment, run these commands. The check uses a local server and an isolated demo database.

```sh
python -m pip install -r requirements-runtime.txt
python scripts/demo_pipeline.py --check
```

The sample replays 100 requests across three simulated clients. It checks that replay leaves the event count unchanged and that the application can reopen the stored data. Run the same command without `--check` to explore the dashboard. Without lookup data or a trained model, expect Unknown results. See the [demo guide](docs/pipeline-demo.md).

## What we verified in the lab

| Check | Observation |
| --- | --- |
| [Guest isolation](docs/deployment-update-2026-10-29.md) | After a host restart, the guest network could resolve DNS while access to the Proxmox management interface remained blocked. |
| [Portable deployment](docs/portable-demo.md) | The team recorded 1,411 stored events during an offline readiness check. |
| [Classification coverage](docs/ml-deployment.md) | 247,767 of 1,159,374 imported domain records qualified for exact lookup. This measures eligibility in the import, not prediction accuracy. |

## Deploy and test

- [Deployment guide](docs/deployment.md) covers the authenticated dashboard, pfSense Unbound collector, retention and backups. The [lab record](docs/deployment-validation.md) documents recovery and the limits of client attribution.
- [Minimal pipeline](docs/architecture/minimal-pipeline.md) shows how to post Zeek DNS records to the Flask endpoint. For pfSense, use the DNS log collector instead of capturing packets.
- [Domain preparation](data/domains/README.md) and the [build report](docs/research/domain-dataset-v1.md) describe source selection and label coverage. The generated lookup database and model weights stay outside Git.
- [ML experiments](notebooks/README.md) compare character-based PyTorch models and explain export. See [ML deployment](docs/ml-deployment.md) for inference setup.
- [Dashboard guide](docs/dashboard-update.md) explains the Unknown filter and portable installation update.

Run the runtime checks from the repository root. Optional model checks require PyTorch. The dashboard tests use Node.js.

```sh
python scripts/test_runtime.py
node --test tests/dashboard-chart.test.mjs
```

## Project team

Owen Chilson, Suzuko Theede and Lacen VanDenBerg developed Kestrel as a capstone at St. Cloud State University. Owen led the team and built the classification backend. Suzuko built the dashboard.

[Architecture](docs/architecture/README.md) · [Testing](tests/README.md) · [Contributing](CONTRIBUTING.md) · [Project history](docs/planning/README.md)
