import sqlite3
import pytest

from planet_today.agent_catalog import AGENT_ROLES, default_agent_definitions
from planet_today.memory_store import MemoryStore


def make_store():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    return MemoryStore(connection)


def test_catalog_contains_exactly_ten_stable_roles():
    definitions = default_agent_definitions()
    assert len(AGENT_ROLES) == len(definitions) == 10
    assert len({agent.agent_id for agent in definitions}) == 10
    assert definitions[0].agent_id == "chief_editor"
    assert definitions[-1].agent_id == "publishing_analytics"


def test_agent_memory_is_isolated_between_agents():
    store = make_store()
    store.put(scope="AGENT", owner_id="news_research",
              payload={"lesson": "Use primary sources"},
              provenance={"source": "evaluation-001"},
              created_by="news_research", trust_status="VALIDATED")
    assert len(store.get_agent_memory(agent_id="news_research",
                                      requester_agent_id="news_research")) == 1
    with pytest.raises(PermissionError):
        store.get_agent_memory(agent_id="news_research",
                               requester_agent_id="scriptwriter")
    assert store.get_agent_memory(agent_id="scriptwriter",
                                  requester_agent_id="scriptwriter") == []


def test_four_memory_scopes_have_separate_namespaces():
    store = make_store()
    ids = [
        store.put(scope="AGENT", owner_id="a", payload={"v": 1},
                  provenance={"src": "test"}, created_by="a"),
        store.put(scope="WORKFLOW", owner_id="run-1", payload={"v": 2},
                  provenance={"src": "test"}, created_by="supervisor"),
        store.put(scope="TEAM", payload={"v": 3}, provenance={"src": "test"},
                  created_by="supervisor"),
        store.put(scope="TIMELINE", payload={"v": 4}, provenance={"src": "test"},
                  created_by="supervisor", trust_status="SYSTEM"),
    ]
    assert len(set(ids)) == 4
    assert store.list_scope(actor="owner", scope="AGENT", owner_id="a")[0]["namespace"] == "agent:a"
    assert store.list_scope(actor="owner", scope="WORKFLOW", owner_id="run-1")[0]["namespace"] == "workflow:run-1"
    assert store.list_scope(actor="owner", scope="TEAM")[0]["namespace"] == "team:newsroom"
    assert store.list_scope(actor="owner", scope="TIMELINE")[0]["namespace"] == "timeline:global"


def test_memory_rejects_secret_fields_and_secret_values():
    store = make_store()
    with pytest.raises(ValueError):
        store.put(scope="AGENT", owner_id="a", payload={"api_key": "do-not-store"},
                  provenance={"src": "test"}, created_by="a")
    with pytest.raises(ValueError):
        store.put(scope="AGENT", owner_id="a", payload={"note": "Bearer abcdefghijklmnop"},
                  provenance={"src": "test"}, created_by="a")


def test_provenance_is_required_and_corrections_are_append_only():
    store = make_store()
    with pytest.raises(ValueError):
        store.put(scope="TEAM", payload={"policy": "v1"}, provenance={},
                  created_by="owner")
    original = store.put(scope="TEAM", payload={"policy": "v1"},
                         provenance={"decision": "D-1"}, created_by="owner",
                         trust_status="OWNER_APPROVED")
    revised = store.supersede(record_id=original, payload={"policy": "v2"},
                              provenance={"decision": "D-2"}, created_by="owner",
                              trust_status="OWNER_APPROVED")
    records = store.list_scope(actor="owner", scope="TEAM")
    assert len(records) == 2
    assert records[0]["record_id"] == original
    assert records[1]["record_id"] == revised
    assert records[1]["supersedes_id"] == original
    assert records[0]["payload"] == {"policy": "v1"}


def test_memory_survives_database_reopen(tmp_path):
    database_path = tmp_path / "newsroom-memory.sqlite3"
    first_connection = sqlite3.connect(database_path)
    first_connection.row_factory = sqlite3.Row
    first_store = MemoryStore(first_connection)
    first_store.put(scope="AGENT", owner_id="news_research",
                    payload={"lesson": "Check task provenance"},
                    provenance={"evaluation": "restart-test"},
                    created_by="news_research", trust_status="VALIDATED")
    first_connection.close()

    second_connection = sqlite3.connect(database_path)
    second_connection.row_factory = sqlite3.Row
    second_store = MemoryStore(second_connection)
    records = second_store.get_agent_memory(
        agent_id="news_research", requester_agent_id="news_research")
    assert len(records) == 1
    assert records[0]["payload"]["lesson"] == "Check task provenance"
    second_connection.close()


def test_canonical_agents_are_persisted_and_rehydrated_by_supervisor():
    from planet_today.agent_catalog import register_default_agents
    from planet_today.database import connect_database
    from planet_today.supervisor import Supervisor

    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    registered = register_default_agents(supervisor)
    assert len(registered) == 10
    assert len(supervisor.registry.list_agents()) == 10

    restarted = Supervisor(connection)
    assert sorted(agent.agent_id for agent in restarted.registry.list_agents()) == sorted(
        agent.agent_id for agent in registered
    )
    # Registration is idempotent and does not duplicate durable agent rows.
    assert len(register_default_agents(restarted)) == 10
    assert connection.execute("SELECT COUNT(*) FROM agents").fetchone()[0] == 10


def test_canonical_agent_registration_rejects_role_drift_before_writing():
    from planet_today.agent_catalog import register_default_agents
    from planet_today.agent_registry import AgentDefinition
    from planet_today.database import connect_database
    from planet_today.supervisor import Supervisor

    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition(
        agent_id="quality_assurance", name="Wrong name",
        role="Wrong role", enabled=True
    ))
    with pytest.raises(ValueError, match="differs from canonical"):
        register_default_agents(supervisor)
    assert connection.execute("SELECT COUNT(*) FROM agents").fetchone()[0] == 1


def test_ten_agent_execution_contracts_are_persisted_and_fail_closed():
    from planet_today.agent_catalog import register_default_agents
    from planet_today.database import connect_database
    from planet_today.supervisor import Supervisor
    import json

    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    rows = connection.execute(
        "SELECT agent_id, contract_json, contract_version FROM agent_contracts"
    ).fetchall()
    assert len(rows) == 10
    contracts = {row["agent_id"]: json.loads(row["contract_json"]) for row in rows}
    assert contracts["news_research"]["allowed_tools"]
    assert "youtube.publish" not in contracts["publishing_analytics"]["allowed_tools"]
    assert "owner_exact_artifact_approval" in contracts["publishing_analytics"]["mandatory_gates"]
    assert "AGENT" in contracts["news_research"]["memory_scopes"]
    assert contracts["publishing_analytics"]["forbidden_actions"]
