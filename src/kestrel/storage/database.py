"""SQLite storage for Kestrel DNS events, classifications, and domain data."""

import sqlite3
from contextlib import closing
from pathlib import Path


def connect(database="instance/kestrel.sqlite3"):
    """Open a Kestrel SQLite database."""
    path = Path(database)
    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA foreign_keys=ON')
    return connection


def initialize_database(database="instance/kestrel.sqlite3"):
    """Create the Kestrel database tables if they do not already exist."""

    with closing(connect(database)) as db, db:
        db.execute('PRAGMA journal_mode=WAL')

        # DNS events collected from the network.
        # Kept compatible with the existing Flask ingestion code.
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS dns_events (
                event_id TEXT PRIMARY KEY,
                timestamp REAL NOT NULL,
                client_ip TEXT NOT NULL,
                domain TEXT NOT NULL
            )
            """
        )

        # Additive migration: existing event databases need no rebuild.
        db.execute('''CREATE TABLE IF NOT EXISTS dns_event_metadata (
            event_id TEXT PRIMARY KEY REFERENCES dns_events(event_id) ON DELETE CASCADE,
            source TEXT NOT NULL,
            query_type TEXT,
            query_class TEXT,
            received_at REAL,
            sender_ip TEXT,
            timestamp_source TEXT,
            raw_message TEXT
        )''')

        # Classification results produced by the classifier/ML pipeline.
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS classification_results (
                event_id TEXT PRIMARY KEY,
                category_id TEXT NOT NULL,
                method TEXT NOT NULL,
                confidence REAL,
                reason TEXT NOT NULL,
                dataset_version TEXT,
                model_version TEXT,
                classified_at REAL,
                status TEXT NOT NULL,
                FOREIGN KEY (event_id) REFERENCES dns_events(event_id)
            )
            """
        )

        # Existing Kestrel domain dataset.
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS known_domains (
                domain TEXT PRIMARY KEY,
                tranco_rank INTEGER,
                parent_tranco_rank INTEGER,
                row_scope TEXT NOT NULL,
                registered_domain TEXT,
                category TEXT,
                category_label TEXT,
                label_status TEXT,
                lookup_eligible TEXT NOT NULL,
                candidate_categories TEXT,
                sources TEXT,
                evidence_json TEXT
            )
            """
        )

        # Indexes for common analytics/lookups.
        db.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_dns_events_timestamp
            ON dns_events(timestamp)
            """
        )

        db.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_dns_events_client_ip
            ON dns_events(client_ip)
            """
        )

        db.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_dns_events_domain
            ON dns_events(domain)
            """
        )

        db.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_classification_category
            ON classification_results(category_id)
            """
        )

        db.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_classification_status
            ON classification_results(status)
            """
        )


if __name__ == "__main__":
    initialize_database()
    print("Kestrel database initialized.")
