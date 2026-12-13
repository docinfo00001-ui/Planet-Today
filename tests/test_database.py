from planet_today.database import connect_database, initialize_database, list_tables


EXPECTED_TABLES = {
    "agents", "tasks", "stories", "sources", "claims", "approvals", "audit_events"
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

    try:
        connection.execute(
            "INSERT INTO sources (source_id, story_id, url) VALUES (?, ?, ?)",
            ("src-1", "missing-story", "https://example.com"),
        )
        assert False, "Expected foreign-key violation"
    except Exception as exc:
        assert "FOREIGN KEY" in str(exc).upper()
    finally:
        connection.close()
