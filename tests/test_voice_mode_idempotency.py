import json
import sqlite3

from planet_today.runtime_queue import RuntimeTaskStore
import scripts.runtime_worker as runtime_worker


def test_auto_mode_switch_does_not_enqueue_duplicate_production_for_same_draft(tmp_path, monkeypatch):
    database = tmp_path / "mode-switch.sqlite3"
    connection = sqlite3.connect(database)
    connection.row_factory = sqlite3.Row
    connection.execute(
        "CREATE TABLE ai_script_drafts (draft_id TEXT, script_json TEXT, status TEXT, created_at TEXT)"
    )
    script = {
        "languages": {
            "en": {"headline": "English", "narration": "English narration", "source_ids": ["s1"]},
            "bn": {"headline": "বাংলা", "narration": "বাংলা narration", "source_ids": ["s1"]},
        },
        "parity_review": {"status": "PASS"},
    }
    connection.execute(
        "INSERT INTO ai_script_drafts VALUES (?, ?, ?, ?)",
        ("draft-1", json.dumps(script, ensure_ascii=False), "APPROVED_FOR_PRODUCTION", "2026-12-20"),
    )
    connection.commit()
    store = RuntimeTaskStore(database)

    monkeypatch.setattr(
        runtime_worker,
        "read_voice_worker_status",
        lambda _path: {"ready": True},
    )
    gpu_task = runtime_worker.enqueue_approved_production_tasks(
        connection, store, now=100, draft_id="draft-1", voice_mode="auto"
    )

    monkeypatch.setattr(
        runtime_worker,
        "read_voice_worker_status",
        lambda _path: {"ready": False},
    )
    cpu_task = runtime_worker.enqueue_approved_production_tasks(
        connection, store, now=101, draft_id="draft-1", voice_mode="auto"
    )

    assert len(gpu_task) == len(cpu_task) == 1
    assert gpu_task[0]["task_id"] == cpu_task[0]["task_id"]
    assert cpu_task[0]["created"] is False
    assert cpu_task[0]["voice_mode"] == "gpu"
    assert store.get(gpu_task[0]["task_id"])["task_type"] == "produce_approved_script_gpu"
    connection.close()
