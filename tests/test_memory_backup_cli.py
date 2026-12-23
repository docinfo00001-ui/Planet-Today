import json
import sqlite3

from planet_today.memory_store import MemoryStore
from scripts.backup_memory import main


def test_memory_backup_cli_creates_and_restores_a_snapshot(tmp_path, capsys):
    source_path = tmp_path / "source.sqlite3"
    source = sqlite3.connect(str(source_path))
    source.row_factory = sqlite3.Row
    source_store = MemoryStore(source)
    source_store.put(
        scope="TEAM", payload={"policy": "owner-approved"},
        provenance={"test": "backup-cli"}, created_by="owner",
    )
    source.close()

    backup_dir = tmp_path / "backups"
    assert main(["--database", str(source_path), "--output-dir", str(backup_dir)]) == 0
    created = json.loads(capsys.readouterr().out)
    backup_path = created["backup_path"]
    assert created["status"] == "BACKED_UP"

    target_path = tmp_path / "target.sqlite3"
    assert main([
        "--database", str(target_path), "--restore", backup_path,
    ]) == 0
    restored_result = json.loads(capsys.readouterr().out)
    assert restored_result["status"] == "RESTORED"
    assert restored_result["records_restored"] == 1

    target = sqlite3.connect(str(target_path))
    target.row_factory = sqlite3.Row
    restored = MemoryStore(target)
    assert restored.list_scope(scope="TEAM", actor="owner")[0]["payload"]["policy"] == "owner-approved"
    target.close()
