# Domain dataset v1: compilation and limitations

Built September 20, 2026 in America/Chicago (September 21 UTC).

## Result

The [single CSV](../../data/processed/domain-categories-v1/kestrel_domains.csv)
contains **1,159,374 unique hostnames**. A
[gzip-compressed copy](../../data/processed/domain-categories-v1/kestrel_domains.csv.gz)
contains exactly the same table (34,247,693 bytes compressed; 218,257,864 bytes CSV).

**247,767 hostnames have a resolved source category.** The rest are explicit
`unknown` entries, not fabricated labels. Of the resolved hosts, **130,265** are
ranked domains and **117,502** are supplemental exact subdomains. This is not a
fully categorized top-million list.

| Scope | Valid ranked domains | Resolved categories | Coverage | Unresolved conflicts |
| --- | ---: | ---: | ---: | ---: |
| Top 100 | 100 | 49 | 49.0% | 4 |
| Top 1,000 | 1,000 | 430 | 43.0% | 99 |
| Top 10,000 | 9,999 | 3,621 | 36.214% | 555 |
| Top 100,000 | 99,998 | 24,684 | 24.684% | 2,836 |
| Top 1,000,000 | 999,989 | 130,265 | 13.027% | 9,591 |

Coverage is the fraction of valid hostnames with a resolved category, not
classification accuracy or the fraction of traffic covered. Eleven ranking
entries fail the hostname/IDNA policy: nine `_wildcard_` placeholders and two
punycode labels disallowed by the IDNA library. Their exact names and original
ranks are recorded in the [quality report](../../data/domains/v1-quality-report.json).

The main ranking has 848,807 domains with no retained source evidence, 11,326
with evidence that does not map to the taxonomy, and 9,591 with unresolved
category conflicts. All three groups should go to ML/review. Supplemental rows
have no individual popularity rank and are excluded from the coverage table.

## Categories chosen

The [versioned taxonomy](../../data/domains/taxonomy.json) has 24 substantive
categories plus `unknown`. It describes a site's service or topic, not whether
an employee was productive or whether a domain is safe.

| Category | Resolved ranked domains |
| --- | ---: |
| Business & professional services | 25,812 |
| Education & research | 13,316 |
| Adult content | 12,215 |
| Shopping & marketplaces | 8,595 |
| Technology & software | 8,273 |
| Society & civic organizations | 7,279 |
| Arts & entertainment | 6,851 |
| Gaming | 5,941 |
| Travel & transportation | 5,824 |
| News & journalism | 5,666 |
| Lifestyle & recreation | 5,312 |
| Health & medicine | 4,889 |
| Government & law | 4,748 |
| Finance & banking | 4,516 |
| Internet infrastructure | 1,908 |
| Gambling | 1,884 |
| Social media & communities | 936 |
| Streaming & online media | 915 |
| Advertising services | 626 |
| Productivity & collaboration | 348 |
| Messaging & email | 305 |
| File storage & sharing | 227 |
| VPN & proxy services | 199 |
| Sports | 3,680 |

These categories separate user-facing activities from background DNS services.
Finance, shopping, government, health, education, and business are kept distinct
because grouping all of them under "Work" would hide useful usage information.
Streaming is separate from general arts/music/film information, and gambling is
separate from gaming. No "Malicious" category is inferred from this dataset.

## Sources actually used

| Input | Snapshot information | Role |
| --- | --- | --- |
| [Tranco list 64X5X](https://tranco-list.eu/list/64X5X) | First generated September 20, 2026; combines August 22–September 20; download pinned to this ID. | Defines the top-million target set and ranks. |
| [Official Curlie directory export](https://curlie.org/docs/en/rdf.html) | HTTP Last-Modified February 2, 2026; 177,289,960-byte archive. | Current available directory's website/category records. |
| [UT1 categories](https://dsi.ut-capitole.fr/blacklists/index_en.php) | HTTP Last-Modified September 20, 2026; 25,371,176-byte archive. | Additional domain/service category labels. |
| [Homepage2Vec mapping file](https://doi.org/10.6084/m9.figshare.19406693) | Figshare file 34491215, March 2022; metadata pinned to article version 5. | Published translations between Curlie category paths; not historical domain labels or ML outputs. |
| [Public Suffix List](https://publicsuffix.org/list/) | HTTP Last-Modified September 20, 2026. | Domain boundaries, private hosting boundaries, safe `www` normalization and grouping. |

The official Curlie export became available after the older research release.
This build uses the official export rather than the research release's 2021
website labels. Its **directory license is CC BY 3.0**, distinct from the
research release's CC BY 4.0. Archive dates are not dates when every listed
website was checked.

The [build manifest](../../data/domains/v1-build-manifest.json) records every URL,
retrieval time, available Last-Modified/ETag, byte count, SHA-256 checksum,
compiler/taxonomy checksum, Python version, and idna version. Raw source archives
and supporting license/readme pages remain in `data/raw/domain-sources-v1/`.

## Exact compilation procedure

1. Download the Tranco list ID first, then its fixed-ID CSV. Read its first
   1,000,000 rows, preserving original ranks. Reject invalid hostname/IDNA records
   and reject normalized duplicates if any; this build had no duplicate ranks
   or duplicate normalized target hosts.
2. Read all Curlie `*-s.tsv` files into the category-ID/path table. Join every
   `*-c.tsv` website record to that table by category ID. Titles and descriptions
   are not used as classifier features or copied into the output.
3. Accept only HTTP(S) root URLs, a few explicit index/default filenames, or a
   single two-letter locale-like directory (optionally with a two-letter region).
   Reject query strings, fragments, user credentials, other ports, and other
   paths. This avoids giving a whole domain the category of one article/user page.
   Locale-directory acceptance is a heuristic, not proof of a homepage.
4. Lowercase and validate DNS labels, remove a trailing dot, and use IDNA/UTS46
   with non-transitional processing for international names. Preserve specific
   subdomains. Fold only `www.` when the public/private suffix boundary permits
   it; an already-ranked exact hostname wins over that alias. Never merge
   arbitrary subdomains, chase redirects, or transfer labels between domains.
5. Match normalized hosts to the ranked target. Keep additional exact Curlie
   homepage hosts only when their ICANN registrable parent is ranked. They get
   `row_scope=supplemental`, an empty `tranco_rank`, and a `parent_tranco_rank`.
   Their categories do not propagate to the parent or siblings.
6. For non-English Curlie paths, use the longest ancestor with an entry in the
   published language mapping. Explicit aliases reconcile export language names
   such as `Japanese` with the mapping's language identifiers. If multiple
   English paths are supplied, preserve all of them. Do not machine-translate or
   invent meanings for unmatched descendants.
7. Map the longest matching English category prefix to a Kestrel category using
   `taxonomy.json`. For regional listings, require a recognized topical subtree
   such as Education or Travel; geography by itself supplies no subject label.
8. Read only the `domains` files of the explicitly mapped UT1 lists. Keep matches
   to ranked domains or already-retained Curlie supplemental hosts. Do not ingest
   UT1 URL/path lists or create millions of unranked hosting aliases.
9. Deduplicate evidence records and collect candidate Kestrel categories per
   hostname. Source frequency is not a vote: multiple translated listings are
   not independent confirmations. If one category remains after the documented
   broad-to-specific rules, resolve it. If distinct categories remain, use
   `unknown` with `label_status=conflict` and retain every candidate/evidence item.
10. Write ranked rows in original rank order and supplemental hosts alphabetically.
    Write the same CSV into gzip with a fixed gzip timestamp, plus the quality
    report and build manifest. This makes dataset bytes deterministic from the
    same cached inputs, compiler, taxonomy and dependency versions.

In total, the compiler read **2,739,037 Curlie website rows**, rejected 560,336
non-homepage/invalid URLs, and retained 353,124 in-scope website/category records.
It read **4,821,750 lines from the selected UT1 domain lists**, rejecting 9,475
invalid host records and retaining 33,070 in-scope category records.

Curlie supplied mapped candidates for 117,397 ranked domains; UT1 supplied them
for 30,828. Their union is 139,856 ranked domains, of which 9,591 remain conflicts.
These source counts include unresolved conflicts and therefore exceed final
lookup coverage.

## Deliberate exclusions and conflict handling

- UT1's `liste_bu`, child/general allowlists and local exam lists describe an
  access policy, not a website subject. In particular, `liste_bu` contains general
  CDNs and Google assets; treating it as Education would be incorrect.
- Threat/reputation/policy labels such as malware, phishing, cryptojacking,
  stalkerware and fakenews are not converted into usage categories. Mixed-adult
  listings do not automatically label a whole multipurpose platform Adult.
- Blog, redirector and shortening lists are omitted because their broad technical
  form alone does not identify the destination's subject. Other unsupported UT1
  lists are enumerated by name in the quality report.
- A more specific category can refine a broad compatible category: Finance over
  Business, or Streaming over Arts/Technology. The full rule set is explicit and
  reviewable. Conflicting specific purposes remain unresolved. For example,
  this snapshot leaves `tiktok.com` unresolved between Social and Streaming,
  rather than making an undocumented choice.

## What the data cannot establish

1. **Coverage is incomplete.** Only 36.2% of the valid top-10K and 13.0% of the
   valid top-million domains have resolved labels. `Unknown` is intentional and
   must trigger the planned ML fallback. Do not count unknown rows as labeled
   training examples.
2. **Accuracy is not measured.** Source provenance and successful validation do
   not establish correctness. Curlie labels are directory placements; UT1
   categories can be stale or noisy. No independently reviewed accuracy estimate
   or calibrated confidence score is claimed.
3. **Fresh archives can contain old entries.** Curlie's downloaded archive is
   from February 2026, its translation mapping is older, and UT1 emphasizes adult
   category maintenance. No DNS resolution, HTTP liveness, redirect or ownership
   checks were performed against listed domains.
4. **The sources are uneven.** General business, education and adult entries are
   much better represented than modern SaaS, infrastructure, advertising and
   storage endpoints. Counts reflect source coverage, not real traffic shares.
   Strict homepage filtering sacrifices some coverage to avoid page-to-domain
   mislabeling; untranslated categories create additional gaps.
5. **Popularity does not equal visits.** Tranco aggregates multiple rankings and
   contains background infrastructure. A DNS request does not prove a person
   visited a page, and DNS counts do not measure bandwidth or time spent.
6. **A domain can have several purposes.** The selected single label is a coarse
   service/topic summary. Subdomains, shared hosting, apps and user-generated
   content can differ; the dataset cannot see which encrypted page was viewed.
   The Public Suffix List also does not enumerate every multi-tenant platform.
7. **Licenses differ.** Curlie requires attribution; UT1 is CC BY-SA 4.0; the
   translation mapping is published under CC BY 4.0. Tranco's inputs have mixed
   terms, including CC BY-NC 4.0. The combined ranked artifact is a local research
   build, not an unrestricted commercially redistributable database. See the
   [source attribution and license notes](../../data/domains/README.md#attribution).

No synthetic website names, LLM-generated labels, or ML predictions were added.
Kaggle and paid categorization API samples were not used.

## Validation and next use

The [full-file validation](../../data/domains/v1-validation-report.json) checked
all **1,159,374 rows** and **386,194 evidence records**. It checked unique valid
hostnames, rank/scope consistency, category IDs, lookup eligibility, original-host
provenance, output hashes and gzip/CSV byte equivalence. All checks passed.
Ten regression tests passed for hostname parsing, IDNA, wildcard/private suffix
boundaries, homepage filtering, multilingual ambiguity, refinement/conflicts,
and exclusion of the university allowlist.

Use the [rebuild instructions and schema](../../data/domains/README.md). Full data
is intentionally under Git-ignored `data/processed/`; scripts, taxonomy, this
report, and the small audit manifests can be reviewed in Git. The CSV exceeds
Excel's single-worksheet row limit; use Python or a database to load all rows.

The next improvement should be independently reviewing popular unresolved
domains and gathering evidence for missing service endpoints, then adding those
labels with their own provenance. Train the ML fallback on suitable resolved
labels, with an independent reviewed holdout and splits grouped by registrable
domain. Keep generated predictions distinguishable from source labels.
