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

    for database_url in (":memory:", "file::memory:"):
        with pytest.raises(ValueError, match="durable"):
            connect_memory_store(database_url)
