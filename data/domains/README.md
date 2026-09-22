# Kestrel domain categories

The first compiled dataset is available locally at
[`../processed/domain-categories-v1/kestrel_domains.csv`](../processed/domain-categories-v1/kestrel_domains.csv).
The `.csv.gz` beside it contains exactly the same CSV, compressed for sharing or
loading with Python. The generated files and raw archives are ignored by Git.

Read the [compilation report](../../docs/research/domain-dataset-v1.md) for measured
coverage, source dates, exclusions, licensing, and limitations. Category definitions
and every classification/refinement rule are in [taxonomy.json](taxonomy.json).

## Using the data

This is one table with two row scopes:

- `ranked`: valid hostnames among the first 1,000,000 entries in the pinned Tranco
  snapshot. Unresolved domains remain in the table as `unknown`.
- `supplemental`: exact Curlie homepage hosts underneath one of those ranked
  registrable domains. These hosts have **no individual popularity rank**.
  `parent_tranco_rank` is the rank of their parent, not their own rank. UT1 can add
  evidence for these existing supplemental hosts, but cannot add unranked hosts.

For a runtime lookup, normalize the DNS hostname, check the exact hostname first,
then optionally its safe `www` alias. Use the category only when
`lookup_eligible == "true"`. A missing row **or an ineligible row** must fall
through to ML/review. `Unknown` is an abstention, not a training target.

Do not blindly inherit a parent category for every subdomain. A host-specific
category never labels its parent or siblings. Shared hosting and content-delivery
services can host many unrelated subjects. The compiler uses the Public Suffix
List (including private suffixes) to guard its `www` alias operation.

```python
import csv
import gzip

with gzip.open("data/processed/domain-categories-v1/kestrel_domains.csv.gz",
               "rt", encoding="utf-8", newline="") as source:
    lookup = {
        row["domain"]: row["category"]
        for row in csv.DictReader(source)
        if row["lookup_eligible"] == "true"
    }
```

For training, keep evidence/provenance, sample balanced categories, independently
review a holdout, and split by `registered_domain` so related subdomains cannot
leak between training and testing. The source labels have not been validated as
ground truth. Do not train on the `unknown` rows or feed source category text into
a model that will receive only DNS hostnames at runtime.

## Columns

| Column | Meaning |
| --- | --- |
| `domain` | Unique lowercase ASCII/IDNA DNS hostname, with safe `www` folding where applicable. |
| `tranco_rank` | Original snapshot rank; empty for supplemental hosts. |
| `parent_tranco_rank` | Ranked parent's rank for supplemental hosts only. |
| `row_scope` | `ranked` or `supplemental`. |
| `registered_domain` | ICANN registrable domain, used for grouping and split hygiene. |
| `category` | Stable Kestrel category ID. |
| `category_label` | Human-readable label from the taxonomy. |
| `label_status` | `source_mapped`, `source_refined`, `conflict`, `unmapped`, or `unlabeled`. |
| `lookup_eligible` | `true` only for a resolved source category; not an accuracy guarantee. |
| `candidate_categories` | All mapped candidate IDs, separated by `\|`. |
| `sources` | Sources with retained evidence, separated by `\|`. |
| `evidence_json` | Original URL/hostname, source category, mapped English path, resulting category, and translation method for each distinct source record. |

`source_refined` means a specific category replaced a compatible broad one using
the explicit rules in `taxonomy.json` (for example, Finance refines Business).
Distinct unresolved categories produce `conflict`; no majority vote or invented
confidence percentage is used. `unmapped` means some source evidence exists but
none maps to a usable category. `unlabeled` means no retained evidence exists.

## Rebuild and validate

From the repository root, using Python 3.11 or later:

```powershell
python -m pip install -r scripts/requirements-data.txt
python scripts/fetch_domain_sources.py
python scripts/build_domain_dataset.py
python scripts/validate_domain_dataset.py
python -m unittest discover -s tests/unit -p test_domain_dataset.py -v
```

The downloader needs internet access. On Windows, it can use `curl`'s Schannel
certificate validation if Python cannot resolve a server's certificate chain;
TLS verification is never disabled. The builder and validator run offline.

Completed downloads are reused only after checksum verification. To refresh,
choose a new `--output` directory for the downloader, then pass it as `--raw` to
the builder and validator. **Keep the original raw folder to reproduce this
snapshot:** Curlie and UT1 publish mutable download URLs, so a later download is
not guaranteed to retrieve the same bytes. Tranco's URL is pinned to a list ID.

The raw `manifest.json` records URLs, retrieval times, HTTP Last-Modified values,
sizes and SHA-256 hashes. The output `build_manifest.json` also records the
compiler/taxonomy hashes, Python/idna versions and output hashes.

## Attribution

With content from [Curlie.org](https://curlie.org/) - the largest human-edited
directory of the web. Contribute by submitting a website or becoming an editor.

- Curlie directory contributors: [CC BY 3.0 and required attribution](https://curlie.org/docs/en/license.html).
- Université Toulouse Capitole / Fabrice Prigent and contributors:
  [UT1 categories](https://dsi.ut-capitole.fr/blacklists/index_en.php),
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Sylvain Lugeon and Tiziano Piccardi: [Homepage2Vec language-mapping release](https://doi.org/10.6084/m9.figshare.19406693),
  published under CC BY 4.0. Only category translations are used; its 2021 website
  labels and model outputs are not used.
- Victor Le Pochat, Tom Van Goethem, Samaneh Tajalizadehkhoob, Maciej Korczyński,
  and Wouter Joosen. 2019. *Tranco: A Research-Oriented Top Sites Ranking Hardened
  Against Manipulation*. NDSS. [DOI](https://doi.org/10.14722/ndss.2019.23386).
  [Tranco attribution and underlying source terms](https://tranco-list.eu/).
- Mozilla/Public Suffix List contributors: [PSL](https://publicsuffix.org/list/),
  Mozilla Public License 2.0 as stated in the downloaded list.

Kestrel changes: hostname normalization, scope filtering, category translation,
mapping into a new taxonomy, deduplication, conflict handling, and rank joins.
The combined ranked artifact is **not assigned a blanket permissive license**:
Tranco includes sources with differing terms, including CC BY-NC 4.0. This is a
local capstone/research build; commercial use or redistribution needs review of
those terms along with the attribution and share-alike requirements above.
