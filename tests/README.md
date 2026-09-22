# Testing

- `unit/`: isolated collection parsing, classification, and analytics checks.
- `integration/`: component interactions, SQLite persistence, and Flask routes.
- `fixtures/`: small synthetic inputs shared by tests.
- `lab/`: controlled-network scenarios and Wireshark comparison procedures.

For lab results, record the scenario, expected behavior, observed behavior,
environment, and relevant commit. Keep real captures outside version control.

Application component tests are not configured yet. Data preparation checks use
the runner documented below.

## Domain data preparation checks

The data pipeline uses Python's built-in `unittest` runner:

```powershell
python -m unittest discover -s tests/unit -p test_domain_dataset.py -v
python scripts/validate_domain_dataset.py
```

The second command requires the generated dataset. See the
[dataset setup](../data/domains/README.md#rebuild-and-validate).
