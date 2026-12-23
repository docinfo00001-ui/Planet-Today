import json
import sqlite3
import pytest

from planet_today.memory_store import MemoryStore


def test_memory_snapshot_round_trip_and_checksum_validation():
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    original = MemoryStore(source)
    original.put(scope="TEAM", payload={"policy": "no-auto-publish"},
                 provenance={"decision": "owner-1"}, created_by="owner",
                 trust_status="OWNER_APPROVED")
    original.grant_read(scope="TEAM", requester_role="chief_editor", granted_by="owner")
    snapshot = original.export_snapshot()

    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    restored = MemoryStore(target)
    assert restored.restore_snapshot(snapshot) == 1
    assert restored.read_authorized(
        scope="TEAM", requester_agent_id="chief-1",
        requester_role="chief_editor")[0]["payload"]["policy"] == "no-auto-publish"
    assert restored.restore_snapshot(snapshot) == 0  # no new records on idempotent restore

    tampered = json.loads(snapshot)
    tampered["records"][0]["payload_json"] = '{"policy":"tampered"}'
    with pytest.raises(ValueError, match="checksum"):
        restored.restore_snapshot(json.dumps(tampered))


def test_memory_snapshot_rejects_untrusted_secret_material():
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    store = MemoryStore(source)
    snapshot = json.loads(store.export_snapshot())
    snapshot["records"] = [{
        "record_id": "record-1", "scope": "TEAM", "namespace": "team:newsroom",
        "payload_json": '{"api_key":"secret"}', "provenance_json": '{"source":"x"}',
        "trust_status": "UNVERIFIED", "schema_version": 1,
        "created_at": "2026-12-21T00:00:00+00:00", "created_by": "attacker",
        "supersedes_id": None
    }]
    import hashlib
    canonical = json.dumps({k:v for k,v in snapshot.items() if k != "checksum"},
                           sort_keys=True, separators=(",", ":"))
    snapshot["checksum"] = hashlib.sha256(canonical.encode()).hexdigest()
    with pytest.raises(ValueError, match="Secret-like"):
        store.restore_snapshot(json.dumps(snapshot))


def _resign_snapshot(snapshot):
    import hashlib
    payload = {key: value for key, value in snapshot.items() if key != "checksum"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    snapshot["checksum"] = hashlib.sha256(canonical.encode()).hexdigest()
    return json.dumps(snapshot)


def test_restore_rejects_invalid_record_metadata_without_partial_import():
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    source_store = MemoryStore(source)
    source_store.put(scope="TEAM", payload={"valid": True},
                     provenance={"source": "test"}, created_by="owner")
    snapshot = json.loads(source_store.export_snapshot())
    snapshot["records"][0]["trust_status"] = "UNREVIEWED"
    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    target_store = MemoryStore(target)

    with pytest.raises(ValueError, match="trust status"):
        target_store.restore_snapshot(_resign_snapshot(snapshot))
    assert target.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0] == 0


def test_restore_rejects_noncanonical_shared_grant_namespace():
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    source_store = MemoryStore(source)
    source_store.grant_read(scope="TEAM", requester_role="chief_editor", granted_by="owner")
    snapshot = json.loads(source_store.export_snapshot())
    snapshot["grants"][0]["namespace"] = "team:other"
    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    target_store = MemoryStore(target)

    with pytest.raises(ValueError, match="grant namespace"):
        target_store.restore_snapshot(_resign_snapshot(snapshot))
    assert target.execute("SELECT COUNT(*) FROM memory_read_grants").fetchone()[0] == 0


def test_restore_remains_compatible_with_legacy_v1_snapshots():
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    source_store = MemoryStore(source)
    source_store.grant_read(
        scope="TEAM", requester_role="chief_editor", granted_by="owner"
    )
    legacy = json.loads(source_store.export_snapshot())
    legacy["format_version"] = 1
    legacy.pop("audit", None)

    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    target_store = MemoryStore(target)
    assert target_store.restore_snapshot(_resign_snapshot(legacy)) == 0
    assert target_store.read_authorized(
        scope="TEAM", requester_agent_id="chief-1",
        requester_role="chief_editor",
    ) == []
    assert target.execute(
        "SELECT COUNT(*) FROM memory_read_grants"
    ).fetchone()[0] == 1
    assert target.execute(
        "SELECT COUNT(*) FROM memory_access_audit"
    ).fetchone()[0] == 0


def test_snapshot_file_backup_and_restore_preserves_records_grants_and_audit(tmp_path):
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    original = MemoryStore(source)
    original.put(
        scope="TEAM", payload={"policy": "no-auto-publish"},
        provenance={"decision": "owner"}, created_by="owner",
        trust_status="OWNER_APPROVED",
    )
    original.grant_read(
        scope="TEAM", requester_role="chief_editor", granted_by="owner"
    )
    backup_path = tmp_path / "memory" / "nightly.json"
    assert original.backup_to(backup_path) == str(backup_path)
    assert backup_path.is_file()
    import os
    if os.name == "posix":
        assert backup_path.stat().st_mode & 0o777 == 0o600

    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    restored = MemoryStore(target)
    assert restored.restore_from(backup_path) == 1
    assert restored.read_authorized(
        scope="TEAM", requester_agent_id="chief-1",
        requester_role="chief_editor",
    )[0]["payload"]["policy"] == "no-auto-publish"
    assert target.execute(
        "SELECT COUNT(*) FROM memory_access_audit WHERE action='GRANT'"
    ).fetchone()[0] == 1


def test_snapshot_file_restore_rejects_corrupt_backup(tmp_path):
    backup_path = tmp_path / "corrupt.json"
    backup_path.write_text('{"format_version":2,"checksum":"invalid"}', encoding="utf-8")
    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    restored = MemoryStore(target)
    with pytest.raises(ValueError, match="checksum"):
        restored.restore_from(backup_path)


def test_restore_rejects_existing_record_id_with_conflicting_metadata():
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    source_store = MemoryStore(source)
    record_id = source_store.put(
        scope="TEAM", payload={"topic": "source"},
        provenance={"source": "owner"}, created_by="owner",
    )
    snapshot = json.loads(source_store.export_snapshot())
    record = snapshot["records"][0]

    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    target_store = MemoryStore(target)
    target.execute(
        """INSERT INTO memory_records
           (record_id,scope,namespace,payload_json,provenance_json,trust_status,
            schema_version,created_at,created_by,supersedes_id)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (record_id, record["scope"], record["namespace"],
         record["payload_json"], record["provenance_json"],
         record["trust_status"], record["schema_version"],
         record["created_at"], "different-creator", record["supersedes_id"]),
    )
    target.commit()
    with pytest.raises(ValueError, match="conflicts with an existing memory record"):
        target_store.restore_snapshot(source_store.export_snapshot())
    source.close()
    target.close()


def test_recent_memory_backup_verifier_checks_integrity_and_age(tmp_path):
    from scripts.backup_memory import verify_recent_memory_backup

    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    store = MemoryStore(source)
    store.put(
        scope="TEAM", payload={"policy": "owner-approved"},
        provenance={"source": "owner"}, created_by="owner",
    )
    backup_dir = tmp_path / "memory-backups"
    backup_path = backup_dir / "planet-today-memory-20261223T000000000000Z.json"
    store.backup_to(backup_path)
    now = backup_path.stat().st_mtime + 2

    assert verify_recent_memory_backup(
        backup_dir, max_age_seconds=10, now=now
    ) is True
    assert verify_recent_memory_backup(
        backup_dir, max_age_seconds=1, now=now
    ) is False
    source.close()


def test_recent_memory_backup_verifier_rejects_corrupt_latest_snapshot(tmp_path):
    from scripts.backup_memory import verify_recent_memory_backup

    backup_dir = tmp_path / "memory-backups"
    backup_dir.mkdir()
    backup_path = backup_dir / "planet-today-memory-corrupt.json"
    backup_path.write_text(
        '{"format_version":2,"records":[],"grants":[],"audit":[],"checksum":"wrong"}',
        encoding="utf-8",
    )

    assert verify_recent_memory_backup(
        backup_dir, max_age_seconds=3600
    ) is False


def test_memory_backup_cli_creates_verified_snapshot_from_postgres_when_available(tmp_path, monkeypatch):
    import os
    from planet_today.memory_store import connect_memory_store
    from scripts.backup_memory import main, verify_recent_memory_backup

    dsn = os.environ.get("PLANET_TODAY_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("PostgreSQL integration DSN is not configured")
    source = connect_memory_store(dsn)
    try:
        source.put(
            scope="TEAM", payload={"backup_cli_test": "postgres"},
            provenance={"source": "integration-test"}, created_by="owner",
        )
    finally:
        source.connection.close()

    assert main(["--database", dsn, "--output-dir", str(tmp_path)]) == 0
    snapshots = list(tmp_path.glob("planet-today-memory-*.json"))
    assert len(snapshots) == 1
    assert verify_recent_memory_backup(tmp_path, max_age_seconds=60) is True


def test_memory_backup_cli_prunes_old_snapshots_after_successful_backup(tmp_path):
    import os
    import time
    from scripts.backup_memory import main

    database_path = tmp_path / "memory.sqlite3"
    source = sqlite3.connect(database_path)
    source.row_factory = sqlite3.Row
    store = MemoryStore(source)
    store.put(
        scope="TEAM", payload={"rotation": "test"},
        provenance={"source": "test"}, created_by="owner",
    )
    snapshot = store.export_snapshot()
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    for index in range(3):
        old_path = backup_dir / f"planet-today-memory-old-{index}.json"
        old_path.write_text(snapshot, encoding="utf-8")
        os.utime(old_path, (time.time() - (index + 10) * 86400,) * 2)
    source.close()

    assert main([
        "--database", str(database_path), "--output-dir", str(backup_dir),
        "--keep", "2",
    ]) == 0

    remaining = list(backup_dir.glob("planet-today-memory-*.json"))
    assert len(remaining) == 2
    assert any("old-0" not in item.name for item in remaining)


def test_memory_backup_cli_never_prunes_previous_snapshots_before_new_backup_verifies(tmp_path, monkeypatch):
    import scripts.backup_memory as backup_memory

    database_path = tmp_path / "memory.sqlite3"
    source = sqlite3.connect(database_path)
    source.row_factory = sqlite3.Row
    store = MemoryStore(source)
    store.put(
        scope="TEAM", payload={"rotation": "verify-before-prune"},
        provenance={"source": "test"}, created_by="owner",
    )
    snapshot = store.export_snapshot()
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    previous = backup_dir / "planet-today-memory-previous.json"
    previous.write_text(snapshot, encoding="utf-8")
    source.close()

    monkeypatch.setattr(
        backup_memory, "verify_recent_memory_backup", lambda *args, **kwargs: False
    )
    with pytest.raises(RuntimeError, match="failed verification"):
        backup_memory.main([
            "--database", str(database_path), "--output-dir", str(backup_dir),
            "--keep", "1",
        ])

    assert previous.exists()
    assert len(list(backup_dir.glob("planet-today-memory-*.json"))) == 2


def test_snapshot_v3_round_trips_memory_read_attempt_audit():
    source = sqlite3.connect(":memory:")
    source.row_factory = sqlite3.Row
    source_store = MemoryStore(source)
    source_store.put(
        scope="TEAM", payload={"policy": "audited"},
        provenance={"source": "owner"}, created_by="owner",
    )
    with pytest.raises(PermissionError):
        source_store.read_authorized(
            scope="TEAM", requester_agent_id="scriptwriter",
            requester_role="scriptwriter",
        )
    source_store.grant_read(
        scope="TEAM", requester_role="scriptwriter", granted_by="owner"
    )
    source_store.read_authorized(
        scope="TEAM", requester_agent_id="scriptwriter",
        requester_role="scriptwriter",
    )
    snapshot = source_store.export_snapshot()
    document = json.loads(snapshot)
    assert document["format_version"] == 3
    assert len(document["read_audit"]) == 2

    target = sqlite3.connect(":memory:")
    target.row_factory = sqlite3.Row
    restored = MemoryStore(target)
    assert restored.restore_snapshot(snapshot) == 1
    assert restored.restore_snapshot(snapshot) == 0
    rows = target.execute(
        "SELECT outcome,reason FROM memory_read_audit"
    ).fetchall()
    assert {row["outcome"] for row in rows} == {"DENIED", "ALLOWED"}
    assert {row["reason"] for row in rows} == {"NO_OWNER_GRANT", "OWNER_GRANT"}
    source.close()
    target.close()
