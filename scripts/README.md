# Scripts

Place repeatable setup, dataset preparation, training, and demo helpers here.
Document each script's inputs, outputs, prerequisites, and invocation.

## Domain dataset

See [dataset documentation](../data/domains/README.md) and the
[compilation report](../docs/research/domain-dataset-v1.md).

- `fetch_domain_sources.py`: downloads/caches public Curlie, UT1, Tranco,
  language mapping, suffix list, and provenance files. Requires network access.
- `build_domain_dataset.py`: compiles the local sources into CSV/gzip with
  explicit unknown/conflict states. Requires `requirements-data.txt`; no network.
- `validate_domain_dataset.py`: validates every generated row and gzip integrity.
