# Testing

- `unit/`: isolated collection parsing, classification, and analytics checks.
- `integration/`: component interactions, SQLite persistence, and Flask routes.
- `fixtures/`: small synthetic inputs shared by tests.
- `lab/`: controlled-network scenarios and Wireshark comparison procedures.

For lab results, record the scenario, expected behavior, observed behavior,
environment, and relevant commit. Keep real captures outside version control.

No test runner is configured yet. Add exact commands here and in the root
README when the first executable component is implemented.
