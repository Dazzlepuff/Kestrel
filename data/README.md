# Data

- `domains/`: small curated domain/category lists with source and license notes.
- `samples/`: synthetic or sanitized examples suitable for sharing publicly.
- `raw/` and `processed/`: local working data, ignored by Git.

Document columns, category definitions, provenance, and preparation steps with
each shared dataset. Do not commit real device identifiers or browsing history.

The first [compiled domain-category dataset](domains/README.md) includes a
versioned taxonomy, source provenance, measured coverage, and offline rebuild
instructions. Generated CSV/gzip files live locally under `processed/`.
