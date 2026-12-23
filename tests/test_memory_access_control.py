import sqlite3
import pytest

from planet_today.memory_store import MemoryStore


def test_agent_memory_cannot_be_read_by_another_agent_even_with_shared_role():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.put(scope="AGENT", owner_id="news_research",
              payload={"note": "private"},
              provenance={"source": "test"}, created_by="news_research")
    with pytest.raises(PermissionError):
        store.read_authorized(scope="AGENT", owner_id="news_research",
                              requester_agent_id="scriptwriter",
                              requester_role="scriptwriter")


def test_shared_memory_requires_explicit_role_grant():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.put(scope="TEAM", payload={"policy": "approved"},
              provenance={"decision": "D-100"}, created_by="owner",
              trust_status="OWNER_APPROVED")
    with pytest.raises(PermissionError):
        store.read_authorized(scope="TEAM", requester_agent_id="scriptwriter",
                              requester_role="scriptwriter")
    store.grant_read(scope="TEAM", requester_role="scriptwriter",
                     granted_by="owner")
    records = store.read_authorized(scope="TEAM",
                                    requester_agent_id="scriptwriter",
                                    requester_role="scriptwriter")
    assert records[0]["payload"]["policy"] == "approved"


def test_workflow_memory_grants_are_namespace_specific():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.put(scope="WORKFLOW", owner_id="run-A", payload={"state": "QC"},
              provenance={"run": "A"}, created_by="supervisor")
    store.grant_read(scope="WORKFLOW", owner_id="run-A",
                     requester_role="quality_assurance", granted_by="owner")
    assert len(store.read_authorized(
        scope="WORKFLOW", owner_id="run-A",
        requester_agent_id="qa-1", requester_role="quality_assurance")) == 1
    with pytest.raises(PermissionError):
        store.read_authorized(
            scope="WORKFLOW", owner_id="run-B",
            requester_agent_id="qa-1", requester_role="quality_assurance")


def test_agents_cannot_grant_themselves_shared_memory_access():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    with pytest.raises(PermissionError):
        store.grant_read(scope="TEAM", requester_role="scriptwriter",
                         granted_by="scriptwriter")


def test_agent_write_api_cannot_impersonate_another_agent_namespace():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    with pytest.raises(PermissionError):
        store.put_agent_memory(
            agent_id="news_research", created_by="scriptwriter",
            payload={"note": "forged"},
            provenance={"source": "test"},
        )
    record_id = store.put_agent_memory(
        agent_id="news_research", created_by="news_research",
        payload={"note": "private"},
        provenance={"source": "test"},
    )
    assert store.get_agent_memory(
        agent_id="news_research", requester_agent_id="news_research")[0]["record_id"] == record_id


def test_agent_cannot_supersede_another_agents_private_memory():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    record_id = store.put(scope="AGENT", owner_id="news_research",
                          payload={"note": "original"},
                          provenance={"source": "test"},
                          created_by="news_research")
    with pytest.raises(PermissionError):
        store.supersede(record_id=record_id, payload={"note": "tampered"},
                        provenance={"source": "test"}, created_by="scriptwriter")


def test_unprivileged_caller_cannot_use_admin_scope_listing():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.put(scope="TEAM", payload={"policy": "private"},
              provenance={"decision": "owner"}, created_by="owner")
    with pytest.raises(PermissionError):
        store.list_scope(scope="TEAM")
    assert store.list_scope(scope="TEAM", actor="owner")[0]["payload"]["policy"] == "private"


def test_owner_can_revoke_shared_memory_access_immediately():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.put(scope="TEAM", payload={"policy": "private"},
              provenance={"decision": "owner"}, created_by="owner")
    store.grant_read(scope="TEAM", requester_role="scriptwriter",
                     granted_by="owner")
    assert store.read_authorized(
        scope="TEAM", requester_agent_id="writer-1",
        requester_role="scriptwriter")
    assert store.revoke_read(scope="TEAM", requester_role="scriptwriter",
                             revoked_by="owner") is True
    with pytest.raises(PermissionError, match="grant"):
        store.read_authorized(
            scope="TEAM", requester_agent_id="writer-1",
            requester_role="scriptwriter")


def test_only_owner_can_revoke_shared_memory_access():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.grant_read(scope="TEAM", requester_role="scriptwriter",
                     granted_by="owner")
    with pytest.raises(PermissionError, match="Only the newsroom owner"):
        store.revoke_read(scope="TEAM", requester_role="scriptwriter",
                          revoked_by="scriptwriter")
    assert store.read_authorized(
        scope="TEAM", requester_agent_id="writer-1",
        requester_role="scriptwriter") == []


def test_private_agent_memory_cannot_be_revoked_through_shared_grants():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    with pytest.raises(PermissionError, match="Private agent memory"):
        store.revoke_read(scope="AGENT", requester_role="scriptwriter",
                          revoked_by="owner")


def test_revoking_missing_shared_grant_is_idempotent():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    assert store.revoke_read(scope="TEAM", requester_role="scriptwriter",
                             revoked_by="owner") is False


def test_shared_memory_grant_and_revocation_are_audited():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.grant_read(scope="TEAM", requester_role="scriptwriter",
                     granted_by="owner")
    store.revoke_read(scope="TEAM", requester_role="scriptwriter",
                      revoked_by="owner")

    events = connection.execute(
        """SELECT action, actor, scope, namespace, requester_role
           FROM memory_access_audit ORDER BY occurred_at, event_id"""
    ).fetchall()
    assert [event["action"] for event in events] == ["GRANT", "REVOKE"]
    assert all(event["actor"] == "owner" for event in events)
    assert all(event["namespace"] == "team:newsroom" for event in events)
    assert all(event["requester_role"] == "scriptwriter" for event in events)
