"""Import the Kestrel domain dataset into SQLite."""

import csv
from contextlib import closing
import gzip
from pathlib import Path

from .database import connect, initialize_database


def import_domains(csv_path, database="instance/kestrel.sqlite3"):
    """Import eligible Kestrel domain records into SQLite."""

    initialize_database(database)

    path = Path(csv_path)

    if path.suffix == ".gz":
        source = gzip.open(path, "rt", encoding="utf-8", newline="")
    else:
        source = path.open("r", encoding="utf-8", newline="")

    with source:
        reader = csv.DictReader(source)

        with closing(connect(database)) as db, db:
            for row in reader:
                db.execute(
                    """
                    INSERT OR REPLACE INTO known_domains (
                        domain,
                        tranco_rank,
                        parent_tranco_rank,
                        row_scope,
                        registered_domain,
                        category,
                        category_label,
                        label_status,
                        lookup_eligible,
                        candidate_categories,
                        sources,
                        evidence_json
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["domain"],
                        int(row["tranco_rank"]) if row["tranco_rank"] else None,
                        (
                            int(row["parent_tranco_rank"])
                            if row["parent_tranco_rank"]
                            else None
                        ),
                        row["row_scope"],
                        row["registered_domain"],
                        row["category"],
                        row["category_label"],
                        row["label_status"],
                        row["lookup_eligible"],
                        row["candidate_categories"],
                        row["sources"],
                        row["evidence_json"],
                    ),
                )


if __name__ == "__main__":
    import_domains(
        "data/processed/domain-categories-v1/kestrel_domains.csv"
    )
    print("Domain dataset imported.")
