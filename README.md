# Kestrel

Intelligent Web Traffic Classification and Simple Usage Analytics.

A CYB490 capstone project by **Good Friends**: Owen Chilson, Suzuko Theede,
and Lacen VanDenBerg. Kestrel is planned to help small businesses understand
network activity through DNS domain categories, usage summaries, and a simple
web dashboard.

## Project status

Flask/SQLite ingestion, database-first classification, and live DNS analytics
are implemented. Suzuko's dashboard at `/` and `/dashboard` displays stored
telemetry, recent classifications, and automatically refreshed charts. The
vision board remains an illustrative project preview.

## Proxmox and pfSense deployment

See the [deployment guide](docs/deployment.md) for the repository audit,
Docker Compose setup, authenticated dashboard, pfSense Unbound syslog collector,
retention, backup, and lab validation. SQLite is retained from the existing
application; PostgreSQL is not required. No generated domain dataset or trained
model is included, so import your dataset to enable lookup classifications.

The [lab validation record](docs/deployment-validation.md) records live ingestion,
authenticated dashboard access, recovery checks, and remaining telemetry limits.
For the self-contained ThinkPad/Omada kit, see the [portable demo guide](docs/portable-demo.md).
For imported lookup data, CPU model inference, and the offline installer, see
[ML deployment](docs/ml-deployment.md). Generated assets remain outside Git.
For the Settings removal, Unknown filter, and small portable-kit updater, see
[the dashboard update guide](docs/dashboard-update.md).

## Minimal live pipeline

Run **Zeek DNS JSON → Python sender → Flask → SQLite → dashboard** using the
[setup and sample event walkthrough](docs/architecture/minimal-pipeline.md).
This path displays received DNS records; guest login and live network capture
still require a configured gateway and sensor.

## Dashboard and frontend preview

- [Full vision board](src/kestrel/web/templates/vision-board.html)
- [Dashboard only](src/kestrel/web/templates/dashboard.html)

Open the vision board directly for the project preview. Run Flask or Docker
Compose for the live dashboard. See the [frontend guide](src/kestrel/web/README.md)
for local server instructions and implementation details.

The runtime stack is Python, Flask, SQLite, and HTML/CSS/JavaScript, with an
optional PyTorch classifier. pfSense supplies DNS logs without packet capture.

## Domain category data

A [compiled source-based domain dataset](data/domains/README.md) and repeatable
preparation scripts are available. The [build report](docs/research/domain-dataset-v1.md)
documents the categories, measured coverage, and limitations. Unresolved domains
are explicitly marked for the planned ML fallback.

Run data regression checks with
`python -m unittest discover -s tests/unit -p test_domain_dataset.py -v`.

## ML experiments

The [PyTorch training notebook](notebooks/domain_classifier_experiments.ipynb)
compares character-based domain classifiers, with grouped data splits,
validation metrics, abstention analysis, and model export. See the
[notebook setup guide](notebooks/README.md) for dependencies and dataset setup.
Real training requires the generated domain CSV, which is not included in Git.
The notebook trains the optional ML fallback used by runtime DB-first
classification when a compatible model bundle and dependencies are available.

## Repository layout

```text
.github/                 GitHub issue and pull request templates
docs/planning/           Original proposal, vision board, and project plan
docs/                    Architecture, planning, research, and capstone deliverables
src/kestrel/
  collection/            DNS capture and network metadata processing
  classification/        Known-domain lookup and ML inference
  storage/               SQLite schema and persistence
  analytics/             Usage summaries and unusual activity detection
  web/                   Flask routes, templates, and static dashboard assets
data/                    Curated domain lists and synthetic sample data
notebooks/               ML experiments and evaluation notebooks
models/                  Model documentation and artifact guidance
scripts/                 Development, data preparation, and demo helpers
tests/                   Unit, integration, and controlled-network validation
```

## Team workflow

Read [CONTRIBUTING.md](CONTRIBUTING.md) before starting a task. Use GitHub
Issues to track work and pull requests to review changes before merging.

- [Project plan](docs/planning/README.md)
- [Architecture overview](docs/architecture/README.md)
- [Testing guidance](tests/README.md)
- [Original project context](docs/planning/)

Kestrel provides visibility and basic analysis on authorized networks. It does
not block traffic or automatically determine that activity is malicious.
