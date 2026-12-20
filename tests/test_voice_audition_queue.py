from pathlib import Path

import pytest

from planet_today.runtime_queue import RuntimeTaskStore
from scripts.runtime_worker import build_worker, enqueue_voice_audition_task


def test_voice_audition_scheduler_is_idempotent_for_one_request(tmp_path):
    store = RuntimeTaskStore(tmp_path / "voice.sqlite3")
    request_id = "a" * 32

    first = enqueue_voice_audition_task(store, now=100, request_id=request_id)
    again = enqueue_voice_audition_task(store, now=101, request_id=request_id)

    assert first["created"] is True
    assert again["created"] is False
    assert first["task_id"] == again["task_id"]
    task = store.get(first["task_id"])
    assert task["task_type"] == "generate_voice_auditions"
    assert task["payload"] == {"request_id": request_id}


@pytest.mark.parametrize("request_id", ["", "../escape", "z" * 32, "short"])
def test_voice_audition_scheduler_rejects_invalid_request_id(tmp_path, request_id):
    store = RuntimeTaskStore(tmp_path / "voice.sqlite3")
    with pytest.raises(ValueError, match="32 lowercase hexadecimal"):
        enqueue_voice_audition_task(store, now=100, request_id=request_id)


def test_gpu_worker_generates_review_only_voice_audition_bundle(tmp_path, monkeypatch):
    import scripts.generate_maya_voice_auditions as auditions

    database_path = tmp_path / "voice.sqlite3"
    output_root = tmp_path / "outputs"
    monkeypatch.setenv("PLANET_TODAY_OUTPUT_DIR", str(output_root))
    generated = []

    def fake_generate(output_dir):
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        generated.append(output_dir)
        return {
            "candidate_count": 12,
            "archive_path": str(output_dir / "planet-today-voice-auditions.zip"),
            "manifest_path": str(output_dir / "voice-audition-manifest.json"),
            "outputs": {"en": {"Siddhant": {"path": "en.wav"}},
                        "bn": {"Jahnavi": {"path": "bn.wav"}}},
            "review_status": "AWAITING_OWNER_LISTENING_REVIEW",
            "accent_status": {
                "bangladesh_standard_bangla": "NOT_VERIFIED",
                "modern_rp_british_english": "NOT_VERIFIED",
            },
        }

    monkeypatch.setattr(auditions, "generate_audition_set", fake_generate)
    store = RuntimeTaskStore(database_path)
    queued = enqueue_voice_audition_task(
        store, now=100, request_id="b" * 32
    )

    result = build_worker(database_path, "voice-worker").run_once(now=100)

    assert result["status"] == "COMPLETED"
    assert result["result"]["status"] == "VOICE_AUDITION_READY"
    assert result["result"]["candidate_count"] == 12
    assert result["result"]["review_status"] == "AWAITING_OWNER_LISTENING_REVIEW"
    assert result["result"]["publication_status"] == "NOT_PUBLISHED"
    assert result["result"]["owner_voice_selection_required"] is True
    assert generated == [output_root / "voice-auditions" / ("b" * 32)]
    assert store.get(queued["task_id"])["status"] == "COMPLETED"


def test_worker_refuses_to_claim_tasks_when_required_voice_runtime_is_unavailable(monkeypatch):
    import scripts.runtime_worker as runtime_worker

    monkeypatch.setenv("PLANET_TODAY_REQUIRE_VOICE_RUNTIME", "1")
    monkeypatch.setattr(runtime_worker, "check_voice_runtime", lambda: False)

    with pytest.raises(RuntimeError, match="Production runtime-worker requires"): 
        runtime_worker.ensure_voice_runtime_ready()


def test_worker_voice_runtime_requirement_is_opt_in_outside_production_compose(monkeypatch):
    import scripts.runtime_worker as runtime_worker

    monkeypatch.delenv("PLANET_TODAY_REQUIRE_VOICE_RUNTIME", raising=False)
    monkeypatch.setattr(
        runtime_worker, "check_voice_runtime",
        lambda: (_ for _ in ()).throw(AssertionError("must not inspect GPU when not required")),
    )

    assert runtime_worker.ensure_voice_runtime_ready() is None
