# Kestrel

Intelligent Web Traffic Classification and Simple Usage Analytics.

A CYB490 capstone project by **Good Friends**: Owen Chilson, Suzuko Theede,
and Lacen VanDenBerg. Kestrel is planned to help small businesses understand
network activity through DNS domain categories, usage summaries, and a simple
web dashboard.

## Project status

Planning and frontend prototypes. The vision board and standalone dashboard
are available as HTML/CSS/JavaScript previews with illustrative data.

## Frontend previews

- [Full vision board](src/kestrel/web/templates/vision-board.html)
- [Dashboard only](src/kestrel/web/templates/dashboard.html)

Open either file in a browser. See the [frontend guide](src/kestrel/web/README.md)
for local server instructions and implementation details.

The planned stack is Python, Flask, SQLite, scikit-learn, and HTML/CSS/JavaScript.
Packet capture and charting libraries are still to be selected.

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
