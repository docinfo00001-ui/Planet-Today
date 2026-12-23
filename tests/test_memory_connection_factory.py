"""Connection factory tests for local durable memory mode."""
from planet_today.memory_store import connect_memory_store


def test_sqlite_memory_factory_persists_agent_memory_across_reopen(tmp_path):
    database_path = tmp_path / "agent-memory.sqlite3"
    store = connect_memory_store(str(database_path))
    record_id = store.put_agent_memory(
        agent_id="news_research", created_by="news_research",
        payload={"lesson": "preserve source attribution"},
        provenance={"test": "sqlite-restart"},
    )
    store.connection.close()

    reopened = connect_memory_store(str(database_path))
    try:
        records = reopened.get_agent_memory(
            agent_id="news_research", requester_agent_id="news_research"
        )
        assert records[0]["record_id"] == record_id
        assert records[0]["payload"]["lesson"] == "preserve source attribution"
    finally:
        reopened.connection.close()


def test_memory_factory_rejects_ephemeral_sqlite_databases():
    import pytest

    for database_url in (
        ":memory:", ":memory:?cache=shared", "file::memory:",
        "file::memory:?cache=shared", "file:memdb1?mode=memory&cache=shared",
        "sqlite:///:memory:", "sqlite:///:memory:?cache=shared",
    ):
        with pytest.raises(ValueError, match="durable"):
            connect_memory_store(database_url)


def test_remote_postgres_memory_dsn_requires_full_tls_verification():
    import pytest
    from planet_today.memory_store import _validate_postgres_tls

    with pytest.raises(ValueError, match="sslmode=verify-full"):
        _validate_postgres_tls("postgresql://agent:secret@db.example.com:5432/planet")


def test_remote_postgres_memory_dsn_rejects_encryption_without_hostname_verification():
    import pytest
    from planet_today.memory_store import _validate_postgres_tls

    with pytest.raises(ValueError, match="sslmode=verify-full"):
        _validate_postgres_tls(
            "postgresql://agent:secret@db.example.com:5432/planet?sslmode=require"
        )


def test_remote_postgres_memory_dsn_accepts_verify_full():
    from planet_today.memory_store import _validate_postgres_tls

    _validate_postgres_tls(
        "postgresql://agent:secret@db.example.com:5432/planet"
        "?sslmode=verify-full&sslrootcert=%2Fetc%2Fssl%2Fca.pem"
    )


def test_local_postgres_memory_dsn_does_not_require_network_tls():
    from planet_today.memory_store import _validate_postgres_tls

    _validate_postgres_tls("postgresql://agent:secret@localhost:5432/planet")
    _validate_postgres_tls("host=127.0.0.1 dbname=planet user=agent")


def test_remote_libpq_memory_dsn_requires_full_tls_verification():
    import pytest
    from planet_today.memory_store import _validate_postgres_tls

    with pytest.raises(ValueError, match="sslmode=verify-full"):
        _validate_postgres_tls("host=db.example.com dbname=planet user=agent")
    _validate_postgres_tls(
        "host=db.example.com dbname=planet user=agent sslmode=verify-full"
    )


def test_non_loopback_container_hostname_also_requires_full_tls():
    import pytest
    from planet_today.memory_store import _validate_postgres_tls

    with pytest.raises(ValueError, match="sslmode=verify-full"):
        _validate_postgres_tls(
            "postgresql://agent:secret@memory-postgres:5432/planet"
        )
