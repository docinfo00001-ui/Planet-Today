"""PostgreSQL integration tests for shared memory storage.

These tests run against the ephemeral PostgreSQL service in the P1-B CI workflow.
"""
import os
import uuid

import pytest

from planet_today.memory_store import connect_memory_store


DSN = os.getenv("PLANET_TODAY_TEST_POSTGRES_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="PostgreSQL integration DSN is not configured")


def test_postgres_memory_persists_across_connections_and_honors_revocation():
    workflow_id = f"p1b-{uuid.uuid4()}"
    store = connect_memory_store(DSN)
    try:
        record_id = store.put(
            scope="WORKFLOW", owner_id=workflow_id,
            payload={"stage": "research"},
            provenance={"test": "postgres-persistence"},
            created_by="supervisor",
        )
        store.grant_read(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_role="quality_assurance", granted_by="owner",
        )
    finally:
        store.connection.close()

    reopened = connect_memory_store(DSN)
    try:
        records = reopened.read_authorized(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_agent_id="qa-1", requester_role="quality_assurance",
        )
        assert records[0]["record_id"] == record_id
        assert records[0]["payload"] == {"stage": "research"}
        assert reopened.revoke_read(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_role="quality_assurance", revoked_by="owner",
        ) is True
        with pytest.raises(PermissionError):
            reopened.read_authorized(
                scope="WORKFLOW", owner_id=workflow_id,
                requester_agent_id="qa-1", requester_role="quality_assurance",
            )
    finally:
        reopened.connection.execute(
            "DELETE FROM memory_records WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        reopened.connection.execute(
            "DELETE FROM memory_read_grants WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        reopened.connection.commit()
        reopened.connection.close()


def test_postgres_memory_is_visible_to_concurrent_connections():
    workflow_id = f"p1b-concurrent-{uuid.uuid4()}"
    writer = connect_memory_store(DSN)
    reader = connect_memory_store(DSN)
    try:
        writer.put(
            scope="WORKFLOW", owner_id=workflow_id,
            payload={"checkpoint": "durable"},
            provenance={"test": "cross-connection"},
            created_by="supervisor",
        )
        writer.grant_read(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_role="supervisor", granted_by="owner",
        )
        records = reader.read_authorized(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_agent_id="supervisor-1", requester_role="supervisor",
        )
        assert [item["payload"]["checkpoint"] for item in records] == ["durable"]
    finally:
        writer.connection.execute(
            "DELETE FROM memory_records WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        writer.connection.execute(
            "DELETE FROM memory_read_grants WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        writer.connection.commit()
        writer.connection.close()
        reader.connection.close()


def test_postgres_schema_initialization_is_safe_for_parallel_workers():
    from concurrent.futures import ThreadPoolExecutor

    def initialize_worker(_):
        store = connect_memory_store(DSN)
        store.connection.close()
        return True

    with ThreadPoolExecutor(max_workers=4) as executor:
        assert all(executor.map(initialize_worker, range(4)))


def test_postgres_snapshot_restore_restores_records_and_grants():
    workflow_id = f"p1b-restore-{uuid.uuid4()}"
    store = connect_memory_store(DSN)
    try:
        store.put(
            scope="WORKFLOW", owner_id=workflow_id,
            payload={"checkpoint": "backup"},
            provenance={"test": "snapshot-restore"},
            created_by="supervisor",
        )
        store.grant_read(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_role="quality_assurance", granted_by="owner",
        )
        store.revoke_read(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_role="quality_assurance", revoked_by="owner",
        )
        store.grant_read(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_role="quality_assurance", granted_by="owner",
        )
        snapshot = store.export_snapshot()
        namespace = f"workflow:{workflow_id}"
        store.connection.execute(
            "DELETE FROM memory_records WHERE scope=? AND namespace=?",
            ("WORKFLOW", namespace),
        )
        store.connection.execute(
            "DELETE FROM memory_read_grants WHERE scope=? AND namespace=?",
            ("WORKFLOW", namespace),
        )
        store.connection.execute(
            "DELETE FROM memory_access_audit WHERE scope=? AND namespace=?",
            ("WORKFLOW", namespace),
        )
        store.connection.commit()
        assert store.restore_snapshot(snapshot) == 1
        assert store.restore_snapshot(snapshot) == 0
        audit_actions = store.connection.execute(
            """SELECT action FROM memory_access_audit
               WHERE scope=? AND namespace=? ORDER BY occurred_at, event_id""",
            ("WORKFLOW", namespace),
        ).fetchall()
        assert [event["action"] for event in audit_actions] == ["GRANT", "REVOKE", "GRANT"]
        restored = store.read_authorized(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_agent_id="qa-1", requester_role="quality_assurance",
        )
        assert restored[0]["payload"] == {"checkpoint": "backup"}
    finally:
        store.connection.execute(
            "DELETE FROM memory_records WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        store.connection.execute(
            "DELETE FROM memory_read_grants WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        store.connection.execute(
            "DELETE FROM memory_access_audit WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        store.connection.commit()
        store.connection.close()


def test_agent_executor_can_store_workflow_memory_in_postgres():
    import json

    from planet_today.agent_catalog import register_default_agents
    from planet_today.agent_runtime import AgentExecutor, ToolRegistry
    from planet_today.database import connect_database
    from planet_today.memory_store import MemoryStore
    from planet_today.supervisor import Supervisor

    core_connection = connect_database(":memory:")
    supervisor = Supervisor(core_connection)
    register_default_agents(supervisor)
    postgres_connection = connect_memory_store(DSN).connection
    executor = AgentExecutor(
        core_connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["needs review"],
        }),
        memory_connection=postgres_connection,
    )
    try:
        result = executor.execute("news_research", {"story_question": "Test"})
        memory = MemoryStore(postgres_connection)
        workflow = memory.list_scope(
            actor="owner", scope="WORKFLOW", owner_id=result["run_id"]
        )
        assert workflow[-1]["payload"]["status"] == "COMPLETED"
        private = memory.get_agent_memory(
            agent_id="news_research", requester_agent_id="news_research"
        )
        assert private[-1]["payload"]["run_id"] == result["run_id"]
        assert core_connection.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='memory_records'"
        ).fetchone()[0] == 0
        postgres_connection.execute(
            "DELETE FROM memory_records WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{result['run_id']}"),
        )
        postgres_connection.execute(
            "DELETE FROM memory_records WHERE scope='TIMELINE' AND payload_json LIKE ?",
            (f"%{result['run_id']}%",),
        )
        postgres_connection.execute(
            "DELETE FROM memory_records WHERE scope='AGENT' AND namespace=? AND payload_json LIKE ?",
            ("agent:news_research", f"%{result['run_id']}%"),
        )
        postgres_connection.commit()
    finally:
        postgres_connection.close()
        core_connection.close()


def test_postgres_shared_memory_preserves_parallel_worker_appends():
    from concurrent.futures import ThreadPoolExecutor

    workflow_id = f"p1b-writers-{uuid.uuid4()}"

    def write_checkpoint(index):
        store = connect_memory_store(DSN)
        try:
            return store.put(
                scope="WORKFLOW", owner_id=workflow_id,
                payload={"worker": index},
                provenance={"test": "parallel-worker-write"},
                created_by=f"worker-{index}",
            )
        finally:
            store.connection.close()

    with ThreadPoolExecutor(max_workers=4) as executor:
        record_ids = list(executor.map(write_checkpoint, range(4)))

    reader = connect_memory_store(DSN)
    try:
        reader.grant_read(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_role="supervisor", granted_by="owner",
        )
        records = reader.read_authorized(
            scope="WORKFLOW", owner_id=workflow_id,
            requester_agent_id="supervisor-1", requester_role="supervisor",
        )
        assert {record["record_id"] for record in records} == set(record_ids)
        assert {record["payload"]["worker"] for record in records} == {0, 1, 2, 3}
    finally:
        reader.connection.execute(
            "DELETE FROM memory_records WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        reader.connection.execute(
            "DELETE FROM memory_read_grants WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        reader.connection.execute(
            "DELETE FROM memory_access_audit WHERE scope=? AND namespace=?",
            ("WORKFLOW", f"workflow:{workflow_id}"),
        )
        reader.connection.commit()
        reader.connection.close()
