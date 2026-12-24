import sqlite3

import pytest

from planet_today.database import connect_database, initialize_database, list_tables


EXPECTED_TABLES = {
    "agents", "tasks", "stories", "sources", "claims", "approvals",
    "audit_events", "claim_evidence", "research_briefs", "editorial_decisions",
}


def test_schema_initializes_and_is_idempotent():
    connection = connect_database()
    initialize_database(connection)
    initialize_database(connection)

    assert EXPECTED_TABLES.issubset(list_tables(connection))
    connection.close()


def test_foreign_keys_are_enforced():
    connection = connect_database()
    initialize_database(connection)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO sources (source_id, story_id, url) VALUES (?, ?, ?)",
            ("src-1", "missing-story", "https://example.com"),
        )
    connection.close()


def test_editorial_decision_requires_existing_research_brief():
    connection = connect_database()
    initialize_database(connection)
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """INSERT INTO editorial_decisions
               (decision_id, brief_id, decision, priority, rationale, reviewer)
               VALUES ('d1', 'missing', 'SELECTED', 3, 'reason', 'editor')"""
        )
    connection.close()


def test_database_schema_migration_version_is_recorded_and_idempotent():
    connection = connect_database()
    initialize_database(connection)
    row = connection.execute(
        "SELECT version, checksum FROM schema_migrations WHERE component='planet_today'"
    ).fetchone()
    assert row["version"] == 1
    assert len(row["checksum"]) == 64
    initialize_database(connection)
    assert connection.execute(
        "SELECT COUNT(*) FROM schema_migrations WHERE component='planet_today'"
    ).fetchone()[0] == 1
    connection.close()


def test_database_rejects_migration_checksum_drift():
    connection = connect_database()
    initialize_database(connection)
    connection.execute(
        "UPDATE schema_migrations SET checksum='invalid' WHERE component='planet_today' AND version=1"
    )
    connection.commit()
    with pytest.raises(RuntimeError, match="checksum mismatch"):
        initialize_database(connection)
    connection.close()
