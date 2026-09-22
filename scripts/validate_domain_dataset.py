"""Check the complete generated CSV, provenance invariants and gzip integrity."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from build_domain_dataset import ROOT, SuffixList, canonical_host, digest, host_name


def validate(output: Path, raw: Path, taxonomy_path: Path) -> dict:
    report = json.loads((output / "quality_report.json").read_text(encoding="utf-8"))
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    manifest = json.loads((output / "build_manifest.json").read_text(encoding="utf-8"))
    psl = SuffixList((raw / "public_suffix_list.dat").read_text(encoding="utf-8"))
    csv.field_size_limit(10 * 1024 * 1024)
    seen = set()
    ranked = set()
    ranked_domains = {}
    statuses = Counter()
    categories = Counter()
    source_records = 0
    for name, metadata in manifest["outputs"].items():
        assert digest(output / name) == metadata["sha256"], f"Output checksum mismatch: {name}"
    with (output / "kestrel_domains.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            host = row["domain"]
            assert host_name(host) == host and host not in seen, f"Invalid or duplicate host: {host}"
            seen.add(host)
            category = row["category"]
            assert category in taxonomy["categories"]
            assert row["category_label"] == taxonomy["categories"][category]["label"]
            assert row["lookup_eligible"] == ("false" if category == "unknown" else "true")
            assert row["label_status"] in {"source_mapped", "source_refined", "unlabeled", "unmapped", "conflict"}
            assert (category == "unknown") == (row["label_status"] in {"unlabeled", "unmapped", "conflict"})
            evidence = json.loads(row["evidence_json"])
            candidate_set = {item["category"] for item in evidence if item["category"]}
            assert row["candidate_categories"] == "|".join(sorted(candidate_set))
            if category != "unknown":
                assert category in candidate_set
            assert row["sources"] == "|".join(sorted({item["source"] for item in evidence}))
            for item in evidence:
                source_records += 1
                original = item["original"]
                original_host = host_name(urlsplit(original).hostname or "") if item["source"] == "curlie" else host_name(original)
                assert original_host and (original_host == host or canonical_host(original_host, psl) == host), f"Label was inherited from another host: {host}"
            scope = row["row_scope"]
            assert scope in {"ranked", "supplemental"}
            if scope == "ranked":
                rank = int(row["tranco_rank"])
                assert rank not in ranked and 1 <= rank <= report["requested_rank_limit"]
                ranked.add(rank)
                ranked_domains[host] = rank
                assert not row["parent_tranco_rank"]
                statuses[row["label_status"]] += 1
                categories[category] += 1
            else:
                assert not row["tranco_rank"] and row["parent_tranco_rank"]
                assert "curlie" in {item["source"] for item in evidence}
                assert ranked_domains[row["registered_domain"]] == int(row["parent_tranco_rank"])
    assert len(seen) == report["total_rows"]
    assert len(ranked) == report["target_ranked_domains"]
    assert set(range(1, report["requested_rank_limit"] + 1)) - ranked == {x["rank"] for x in report["excluded_ranked_domains"]}
    assert dict(statuses) == report["ranked_status_counts"]
    assert dict(categories) == report["ranked_category_counts"]
    uncompressed = hashlib.sha256()
    with gzip.open(output / "kestrel_domains.csv.gz", "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            uncompressed.update(block)
    assert uncompressed.hexdigest() == digest(output / "kestrel_domains.csv"), "CSV/gzip differ"
    return {"valid": True, "rows_checked": len(seen), "evidence_records_checked": source_records,
            "unique_ranked_domains": len(ranked), "gzip_round_trip": "passed"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/processed/domain-categories-v1")
    parser.add_argument("--raw", type=Path, default=ROOT / "data/raw/domain-sources-v1")
    parser.add_argument("--taxonomy", type=Path, default=ROOT / "data/domains/taxonomy.json")
    args = parser.parse_args()
    result = validate(args.output, args.raw, args.taxonomy)
    (args.output / "validation_report.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
