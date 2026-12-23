import pytest

from planet_today.database import connect_database
from planet_today.memory_store import initialize_memory_schema


def test_memory_schema_records_versioned_checksum_migration():
    connection = connect_database()
    initialize_memory_schema(connection)

    migration = connection.execute(
        "SELECT component,version,migration_name,checksum FROM memory_schema_migrations"
    ).fetchone()
    assert migration["component"] == "planet_today_memory"
    assert migration["version"] == 1
    assert migration["migration_name"] == "four_scope_memory_baseline"
    assert len(migration["checksum"]) == 64
    connection.close()


def test_memory_schema_rejects_modified_applied_migration_checksum():
    connection = connect_database()
    initialize_memory_schema(connection)
    connection.execute(
        "UPDATE memory_schema_migrations SET checksum=? "
        "WHERE component='planet_today_memory' AND version=1",
        ("0" * 64,),
    )
    connection.commit()

    with pytest.raises(RuntimeError, match="[Mm]emory migration checksum mismatch"):
        initialize_memory_schema(connection)
    connection.close()


def test_memory_schema_migration_initialization_is_idempotent():
    connection = connect_database()
    initialize_memory_schema(connection)
    initialize_memory_schema(connection)

    count = connection.execute(
        "SELECT COUNT(*) FROM memory_schema_migrations "
        "WHERE component='planet_today_memory' AND version=1"
    ).fetchone()[0]
    assert count == 1
    connection.close()


def test_memory_schema_records_access_audit_migration_v2():
    connection = connect_database()
    initialize_memory_schema(connection)
    migration = connection.execute(
        "SELECT migration_name,checksum FROM memory_schema_migrations "
        "WHERE component='planet_today_memory' AND version=2"
    ).fetchone()
    assert migration["migration_name"] == "shared_memory_access_audit"
    assert len(migration["checksum"]) == 64
    assert "memory_access_audit" in {
        row["name"] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    connection.close()


def test_memory_schema_rejects_modified_access_audit_migration_checksum():
    connection = connect_database()
    initialize_memory_schema(connection)
    connection.execute(
        "UPDATE memory_schema_migrations SET checksum=? "
        "WHERE component='planet_today_memory' AND version=2",
        ("0" * 64,),
    )
    connection.commit()

    with pytest.raises(RuntimeError, match="v2"):
        initialize_memory_schema(connection)
    connection.close()


def test_memory_schema_records_read_attempt_audit_migration_v3():
    connection = connect_database()
    initialize_memory_schema(connection)
    migration = connection.execute(
        "SELECT migration_name,checksum FROM memory_schema_migrations "
        "WHERE component='planet_today_memory' AND version=3"
    ).fetchone()
    assert migration["migration_name"] == "memory_read_attempt_audit"
    assert len(migration["checksum"]) == 64
    assert "memory_read_audit" in {
        row["name"] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    connection.close()


def test_memory_schema_rejects_modified_read_audit_migration_checksum():
    connection = connect_database()
    initialize_memory_schema(connection)
    connection.execute(
        "UPDATE memory_schema_migrations SET checksum=? "
        "WHERE component='planet_today_memory' AND version=3",
        ("0" * 64,),
    )
    connection.commit()

    with pytest.raises(RuntimeError, match="v3"):
        initialize_memory_schema(connection)
    connection.close()
