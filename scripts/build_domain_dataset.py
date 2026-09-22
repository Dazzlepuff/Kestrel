"""Compile Kestrel's ranked domain categories from pinned local source archives.

No network calls, website crawling, synthetic labels, or model inference.
Requires Python 3.11+ and idna (see requirements-data.txt).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
import shutil
import sys
import tarfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

import idna

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "1.0.0"


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def host_name(value: str) -> str | None:
    """Strict host-only normalization. Do not silently discard URL paths or ports."""
    value = value.strip().removesuffix(".").lower()
    if not value or any(c in value for c in "/:@?#*\\"):
        return None
    try:
        if value.isascii() and "xn--" not in value:
            host = value
        else:
            host = idna.encode(value, uts46=True, transitional=False).decode("ascii")
    except (idna.IDNAError, UnicodeError):
        return None
    labels = host.split(".")
    if len(host) > 253 or len(labels) < 2 or labels[-1].isdigit():
        return None
    if any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels):
        return None
    return host


class SuffixList:
    """PSL longest-match algorithm, with separate ICANN/private boundaries."""

    def __init__(self, text: str):
        self.icann: set[str] = set()
        self.all: set[str] = set()
        private = False
        for line in text.splitlines():
            if "BEGIN PRIVATE DOMAINS" in line:
                private = True
            line = line.strip()
            if not line or line.startswith("//"):
                continue
            rule = line.split()[0]
            prefix = "!" if rule.startswith("!") else "*." if rule.startswith("*.") else ""
            base = rule[len(prefix):]
            base = idna.encode(base, uts46=True, transitional=False).decode("ascii").lower()
            rule = prefix + base
            self.all.add(rule)
            if not private:
                self.icann.add(rule)

    def registered(self, host: str, include_private: bool = True) -> str | None:
        rules = self.all if include_private else self.icann
        parts = host.split(".")
        suffix_length = 1
        for i in range(len(parts)):
            suffix = ".".join(parts[i:])
            if "!" + suffix in rules:
                suffix_length = len(parts) - i - 1
                break
            if suffix in rules:
                suffix_length = max(suffix_length, len(parts) - i)
            if i > 0 and "*." + suffix in rules:
                suffix_length = max(suffix_length, len(parts) - i + 1)
        if len(parts) <= suffix_length:
            return None
        return ".".join(parts[-suffix_length - 1:])


def homepage_host(url: str) -> str | None:
    """Only accept HTTP(S) root/homepage-like URLs, never article or user paths."""
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme not in {"http", "https"} or parsed.username or parsed.password:
            return None
        if parsed.port not in {None, 80, 443} or parsed.query or parsed.fragment:
            return None
        path = unquote(parsed.path).lower().rstrip("/")
        # A single locale directory is a documented homepage heuristic.
        if path not in {"", "/index.html", "/index.htm", "/index.php", "/default.aspx"} and not re.fullmatch(r"/[a-z]{2}(?:[-_][a-z]{2})?", path):
            return None
        return host_name(parsed.hostname or "")
    except ValueError:
        return None


def canonical_host(host: str, suffixes: SuffixList) -> str:
    """Only fold www when doing so cannot merge a distinct private-suffix tenant."""
    if host.startswith("www."):
        parent = host[4:]
        boundary = suffixes.registered(parent)
        if boundary and suffixes.registered(host) == boundary:
            return parent
    return host


def read_translations(path: Path, export_names: dict[str, str]) -> dict[str, set[str]]:
    translations: dict[str, set[str]] = defaultdict(set)
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            english = unquote(row["english_label"]).strip("/").split("/", 1)[1]
            for language, foreign in row["matchings"].items():
                foreign_path = unquote(foreign).strip("/").split("/", 1)
                if len(foreign_path) == 2:
                    language = export_names.get(foreign_path[0], language)
                    translations[f"World/{language}/{foreign_path[1]}"].add(english)
    return translations


def english_paths(path: str, translations: dict[str, set[str]]) -> tuple[list[str], str]:
    if not path.startswith("World/"):
        return [path], "native"
    # Longest existing translated ancestor, not automatic word translation.
    # Untranslated descendants are not appended to the English category.
    parts = path.split("/")
    for n in range(len(parts), 2, -1):
        prefix = "/".join(parts[:n])
        if prefix in translations:
            return sorted(translations[prefix]), "published_ancestor_mapping"
    return [], "unmapped_language"


def map_curlie(path: str, taxonomy: dict) -> str | None:
    if path.startswith("Regional/"):
        parts = path.split("/")
        for i, part in enumerate(parts):
            if part in taxonomy["curlie_regional_topics"]:
                path = "/".join([taxonomy["curlie_regional_topics"][part]] + parts[i + 1:])
                break
        else:
            return None
    parts = path.split("/")
    for n in range(len(parts), 0, -1):
        category = taxonomy["curlie_prefixes"].get("/".join(parts[:n]))
        if category:
            return category
    return None


def resolve(categories: set[str], taxonomy: dict) -> tuple[str, str]:
    if not categories:
        return "unknown", "unlabeled"
    remaining = set(categories)
    for specific in categories:
        remaining.difference_update(taxonomy["resolution"]["refines"].get(specific, []))
    if len(remaining) != 1:
        return "unknown", "conflict"
    return next(iter(remaining)), "source_mapped" if len(categories) == 1 else "source_refined"


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def compile_dataset(raw: Path, output: Path, taxonomy_path: Path, limit: int) -> dict:
    manifest = json.loads((raw / "manifest.json").read_text(encoding="utf-8"))
    print("Verifying downloaded source hashes...", flush=True)
    for name, info in manifest["files"].items():
        if digest(raw / name) != info["sha256"]:
            raise ValueError(f"Source checksum mismatch: {name}")
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    suffixes = SuffixList((raw / "public_suffix_list.dat").read_text(encoding="utf-8"))
    translations = read_translations(raw / "curlie-language-mapping.json.gz", taxonomy["curlie_language_export_names"])
    ranks: dict[str, int] = {}
    excluded_ranked = []
    rows_read = 0
    with (raw / "tranco.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.reader(stream):
            rank = int(row[0])
            if rank > limit:
                break
            rows_read += 1
            host = host_name(row[1])
            if rank != rows_read:
                raise ValueError(f"Unexpected Tranco row: {row}")
            if not host or host in ranks:
                excluded_ranked.append({"rank": rank, "domain": row[1],
                                        "reason": "invalid_hostname" if not host else "duplicate_normalized_host"})
                continue
            ranks[host] = rank
    if rows_read != limit:
        raise ValueError(f"Expected {limit} ranked input rows, got {rows_read}")

    # Evidence tuple: source, source-label, mapped-category, English-path,
    # original-url-or-host, language-mapping-method. Sets deduplicate records.
    evidence: dict[str, set[tuple[str, ...]]] = defaultdict(set)
    counts: Counter = Counter()
    omitted_ut1: dict[str, dict[str, int]] = {}

    def target(host: str, allow_new_subdomain: bool = False) -> str | None:
        # Preserve an exact ranked host, otherwise use only the safe www alias.
        normalized = host if host in ranks else canonical_host(host, suffixes)
        if normalized in ranks:
            return normalized
        # Keep useful exact subdomains separately. Never promote their labels
        # to a parent, sibling, CDN, or hosting provider.
        family = suffixes.registered(normalized, include_private=False)
        return normalized if family in ranks and (allow_new_subdomain or normalized in evidence) else None

    category_paths: dict[str, str] = {}
    print("Reading Curlie category hierarchy...", flush=True)
    with tarfile.open(raw / "curlie.tar.gz", "r|gz") as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith("-s.tsv"):
                continue
            for line in archive.extractfile(member):
                row = line.decode("utf-8").rstrip("\r\n").split("\t")
                if len(row) < 2:
                    raise ValueError("Malformed Curlie hierarchy")
                if row[0] in category_paths and category_paths[row[0]] != row[1]:
                    raise ValueError(f"Conflicting Curlie category ID: {row[0]}")
                category_paths[row[0]] = row[1]
    mapped_paths: dict[str, list[tuple[str, str, str]]] = {}
    for category_id, path in category_paths.items():
        english, method = english_paths(path, translations)
        mapped_paths[category_id] = [(map_curlie(p, taxonomy) or "", p, method) for p in english]

    print("Joining Curlie homepage labels to ranked domains...", flush=True)
    with tarfile.open(raw / "curlie.tar.gz", "r|gz") as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith("-c.tsv"):
                continue
            for line in archive.extractfile(member):
                counts["curlie_rows_read"] += 1
                row = line.decode("utf-8").rstrip("\r\n").split("\t")
                if len(row) != 4:
                    counts["curlie_malformed_rows"] += 1
                    continue
                url, _, _, category_id = row
                host = homepage_host(url)
                if not host:
                    counts["curlie_non_homepage_or_invalid_url"] += 1
                    continue
                key = target(host, allow_new_subdomain=True)
                if key is None:
                    counts["curlie_outside_target_families"] += 1
                    continue
                if category_id not in category_paths:
                    raise ValueError(f"Missing category ID {category_id}")
                mappings = mapped_paths[category_id]
                if not any(category for category, _, _ in mappings):
                    counts["curlie_unmapped_target_rows"] += 1
                for category, english, method in mappings or [("", "", "unmapped_language")]:
                    evidence[key].add(("curlie", category_paths[category_id], category, english, url, method))
                counts["curlie_target_rows"] += 1
    print("Joining UT1 domain lists (URL/path lists are excluded)...", flush=True)
    with tarfile.open(raw / "ut1.tar.gz", "r|gz") as archive:
        for member in archive:
            if not member.isfile() or not member.name.endswith("/domains"):
                continue
            source_label = member.name.split("/")[-2]
            category = taxonomy["ut1_categories"].get(source_label)
            if category is None:
                omitted_ut1[source_label] = {"bytes": member.size}
                continue
            for line in archive.extractfile(member):
                counts["ut1_domain_lines_read"] += 1
                original = line.decode("utf-8", errors="replace").strip()
                if not original or original.startswith("#"):
                    continue
                host = host_name(original)
                if not host:
                    counts["ut1_invalid_domain_lines"] += 1
                    continue
                key = target(host)
                if key is None:
                    counts["ut1_outside_target_scope"] += 1
                    continue
                evidence[key].add(("ut1", source_label, category, "", original, "native"))
                counts["ut1_target_rows"] += 1

    output.mkdir(parents=True, exist_ok=True)
    fields = ["domain", "tranco_rank", "parent_tranco_rank", "row_scope", "registered_domain",
              "category", "category_label", "label_status", "lookup_eligible", "candidate_categories",
              "sources", "evidence_json"]
    report: dict = {
        "schema_version": SCHEMA_VERSION,
        "taxonomy_version": taxonomy["version"],
        "tranco_list_id": (raw / "tranco-id.txt").read_text().strip(),
        "requested_rank_limit": limit,
        "target_ranked_domains": len(ranks),
        "excluded_ranked_domains": excluded_ranked,
        "source_processing": dict(sorted(counts.items())),
        "omitted_ut1_domain_lists": omitted_ut1,
        "ranked_category_counts": Counter(), "supplemental_category_counts": Counter(),
        "ranked_status_counts": Counter(), "supplemental_status_counts": Counter(),
        "coverage": {}, "source_coverage": {},
    }
    boundaries = [n for n in [100, 1000, 10000, 100000, 1000000] if n <= limit]
    if limit not in boundaries:
        boundaries.append(limit)
    for n in boundaries:
        report["coverage"][str(n)] = {"domains": sum(rank <= n for rank in ranks.values()),
                                    "resolved": 0, "conflict": 0, "unlabeled": 0}
    source_counts: Counter = Counter()
    supplemental = sorted(set(evidence).difference(ranks))
    csv_path = output / "kestrel_domains.csv"
    print(f"Writing {len(ranks):,} ranked domains and {len(supplemental):,} exact supplemental hosts...", flush=True)
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        for host in list(ranks) + supplemental:
            records = sorted(evidence.get(host, set()))
            candidates = {record[2] for record in records if record[2]}
            category, status = resolve(candidates, taxonomy)
            if status == "unlabeled" and records:
                status = "unmapped"
            eligible = category != "unknown"
            scope = "ranked" if host in ranks else "supplemental"
            report[f"{scope}_category_counts"][category] += 1
            report[f"{scope}_status_counts"][status] += 1
            rank = ranks.get(host)
            if rank:
                for n in boundaries:
                    if rank <= n:
                        key = "resolved" if eligible else "conflict" if status == "conflict" else "unlabeled"
                        report["coverage"][str(n)][key] += 1
                for source in {r[0] for r in records if r[2]}:
                    source_counts[source] += 1
                if candidates:
                    source_counts["any_mapped_source"] += 1
            family = suffixes.registered(host, include_private=False)
            writer.writerow({
                "domain": host, "tranco_rank": rank or "",
                "parent_tranco_rank": ranks.get(family, "") if not rank else "",
                "row_scope": scope, "registered_domain": family or host,
                "category": category, "category_label": taxonomy["categories"][category]["label"],
                "label_status": status, "lookup_eligible": "true" if eligible else "false",
                "candidate_categories": "|".join(sorted(candidates)),
                "sources": "|".join(sorted({r[0] for r in records})),
                "evidence_json": json_text([{
                    "source": r[0], "label": r[1], "category": r[2] or None,
                    "mapped_path": r[3] or None, "original": r[4], "mapping": r[5],
                } for r in records]),
            })
    report["source_coverage"] = dict(source_counts)
    report["total_rows"] = len(ranks) + len(supplemental)
    report["supplemental_hosts"] = len(supplemental)
    for values in report["coverage"].values():
        values["resolved_percent"] = round(values["resolved"] / values["domains"] * 100, 3)
    with csv_path.open("rb") as source, (output / "kestrel_domains.csv.gz").open("wb") as target_stream:
        with gzip.GzipFile(filename="", mode="wb", fileobj=target_stream, mtime=0) as zipped:
            shutil.copyfileobj(source, zipped)
    (output / "quality_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    build_manifest = {
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "schema_version": SCHEMA_VERSION, "python": sys.version, "idna": idna.__version__,
        "script_sha256": digest(Path(__file__)), "taxonomy_sha256": digest(taxonomy_path),
        "inputs": manifest,
        "outputs": {name: {"sha256": digest(output / name), "bytes": (output / name).stat().st_size}
                    for name in ["kestrel_domains.csv", "kestrel_domains.csv.gz", "quality_report.json"]},
    }
    (output / "build_manifest.json").write_text(json.dumps(build_manifest, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "data/raw/domain-sources-v1")
    parser.add_argument("--output", type=Path, default=ROOT / "data/processed/domain-categories-v1")
    parser.add_argument("--taxonomy", type=Path, default=ROOT / "data/domains/taxonomy.json")
    parser.add_argument("--limit", type=int, default=1000000)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000000:
        parser.error("--limit must be between 1 and 1000000")
    report = compile_dataset(args.raw, args.output, args.taxonomy, args.limit)
    print(json.dumps({"total_rows": report["total_rows"], "coverage": report["coverage"]}, indent=2), flush=True)


if __name__ == "__main__":
    main()
