import sqlite3
from datetime import datetime, timedelta, timezone

from planet_today.memory_store import MemoryStore, initialize_memory_schema
from scripts.inspect_memory_retention import inspect_retention_candidates


def _store():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    initialize_memory_schema(connection)
    return connection, MemoryStore(connection)


def test_retention_preview_only_counts_old_unverified_leaf_records():
    connection, store = _store()
    try:
        old_id = store.put(
            scope="AGENT", owner_id="researcher", payload={"note": "old"},
            provenance={"source": "test"}, created_by="researcher",
        )
        approved_id = store.put(
            scope="TEAM", payload={"note": "keep"},
            provenance={"source": "test"}, created_by="owner",
            trust_status="OWNER_APPROVED",
        )
        cutoff = datetime.now(timezone.utc) - timedelta(days=90)
        old_stamp = (cutoff - timedelta(days=1)).isoformat()
        connection.execute(
            "UPDATE memory_records SET created_at=? WHERE record_id=?",
            (old_stamp, old_id),
        )
        connection.execute(
            "UPDATE memory_records SET created_at=? WHERE record_id=?",
            (old_stamp, approved_id),
        )
        connection.commit()

        preview = inspect_retention_candidates(
            connection, cutoff=cutoff.isoformat(), scopes=["AGENT", "TEAM"]
        )

        assert preview == [{"scope": "AGENT", "trust_status": "UNVERIFIED", "candidate_count": 1}]
        assert connection.execute(
            "SELECT COUNT(*) FROM memory_records"
        ).fetchone()[0] == 2
    finally:
        connection.close()


def test_retention_preview_preserves_superseded_history_and_audit_rows():
    connection, store = _store()
    try:
        prior_id = store.put(
            scope="WORKFLOW", owner_id="run-1", payload={"step": "prior"},
            provenance={"source": "test"}, created_by="scriptwriter",
        )
        replacement_id = store.put(
            scope="WORKFLOW", owner_id="run-1", payload={"step": "replacement"},
            provenance={"source": "test"}, created_by="scriptwriter",
        )
        connection.execute(
            "UPDATE memory_records SET supersedes_id=? WHERE record_id=?",
            (prior_id, replacement_id),
        )
        old = (datetime.now(timezone.utc) - timedelta(days=120)).isoformat()
        connection.execute(
            "UPDATE memory_records SET created_at=? WHERE record_id IN (?,?)",
            (old, prior_id, replacement_id),
        )
        connection.commit()
        store.list_scope(scope="WORKFLOW", owner_id="run-1", actor="owner")
        audit_count_before = connection.execute(
            "SELECT COUNT(*) FROM memory_read_audit"
        ).fetchone()[0]

        preview = inspect_retention_candidates(
            connection, cutoff=(datetime.now(timezone.utc) - timedelta(days=90)).isoformat(),
            scopes=["WORKFLOW"],
        )

        assert preview == [
            {"scope": "WORKFLOW", "trust_status": "UNVERIFIED", "candidate_count": 1}
        ]
        # The superseded prior version is retained; only the current leaf is a preview candidate.
        assert connection.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0] == 2
        assert connection.execute("SELECT COUNT(*) FROM memory_read_audit").fetchone()[0] == audit_count_before == 1
    finally:
        connection.close()
