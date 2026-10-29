# Testing

For a complete local test and an interactive website classification demo, see
[Pipeline verification and demo](../docs/pipeline-demo.md). It includes the
unit/integration suites, a real-model acceptance check, and an Edge browser test.

- `unit/`: isolated collection parsing, classification, and analytics checks.
- `integration/`: component interactions, SQLite persistence, and Flask routes.
- `fixtures/`: small synthetic inputs shared by tests.
- `lab/`: controlled-network scenarios and Wireshark comparison procedures.

For lab results, record the scenario, expected behavior, observed behavior,
environment, and relevant commit. Keep real captures outside version control.

The minimal live pipeline and data preparation have unittest checks. See
`docs/architecture/minimal-pipeline.md` for the ingestion integration check.

## Domain data preparation checks

The data pipeline uses Python's built-in `unittest` runner:

```powershell
python -m unittest discover -s tests/unit -p test_domain_dataset.py -v
python scripts/validate_domain_dataset.py
```

The second command requires the generated dataset. See the
[dataset setup](../data/domains/README.md#rebuild-and-validate).

## ML notebook checks

Install `notebooks/requirements-ml.txt`, then run:

```powershell
python -m unittest discover -s tests/unit -p test_domain_ml.py -v
python -m unittest discover -s tests/integration -p test_ml_notebook.py -v
```

These check label eligibility, grouped split isolation, normalization,
abstention, serialization, and all notebook code cells using a temporary
synthetic dataset. Synthetic smoke-test results are not model accuracy results.
