import json
from scripts.runtime_worker_healthcheck import check_worker_health


def test_worker_health_requires_fresh_heartbeat_and_healthy_queue(tmp_path):
    database = tmp_path / "worker-health.sqlite3"
    from planet_today.runtime_queue import RuntimeTaskStore
    RuntimeTaskStore(database)
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
    }), encoding="utf-8")

    assert check_worker_health(str(database), str(heartbeat), now=110.0) is True


def test_worker_health_fails_for_stale_heartbeat(tmp_path):
    database = tmp_path / "worker-stale.sqlite3"
    from planet_today.runtime_queue import RuntimeTaskStore
    RuntimeTaskStore(database)
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 10.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
    }), encoding="utf-8")

    assert check_worker_health(str(database), str(heartbeat), now=100.0,
                               max_age_seconds=30) is False


def test_worker_health_fails_after_repeated_loop_errors(tmp_path):
    database = tmp_path / "worker-errors.sqlite3"
    from planet_today.runtime_queue import RuntimeTaskStore
    RuntimeTaskStore(database)
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 3,
        "last_status": "WORKER_LOOP_ERROR",
    }), encoding="utf-8")

    assert check_worker_health(str(database), str(heartbeat), now=110.0) is False


def test_worker_health_fails_when_queue_has_terminal_failures(tmp_path):
    database = tmp_path / "worker-failed-queue.sqlite3"
    from planet_today.runtime_queue import RuntimeTaskStore
    store = RuntimeTaskStore(database)
    store.enqueue("health-task", "missing-handler", {}, now=1, max_attempts=1)
    task = store.claim_next("worker", now=1)
    store.fail(task["task_id"], "worker", "permanent failure", now=2)
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
    }), encoding="utf-8")

    assert check_worker_health(str(database), str(heartbeat), now=110.0) is False

def test_worker_heartbeat_writer_atomically_publishes_loop_state(tmp_path):
    from scripts.runtime_worker import write_worker_heartbeat

    heartbeat = tmp_path / "nested" / "worker.json"
    write_worker_heartbeat(
        heartbeat, now=123.5, consecutive_errors=1, last_status="WORKER_LOOP_ERROR",
        voice_runtime_ready=True,
    )

    payload = json.loads(heartbeat.read_text(encoding="utf-8"))
    assert payload == {
        "heartbeat_at": 123.5,
        "consecutive_errors": 1,
        "last_status": "WORKER_LOOP_ERROR",
        "voice_runtime_ready": True,
    }
    assert not heartbeat.with_name("worker.json.tmp").exists()


def test_worker_health_does_not_create_a_missing_database(tmp_path):
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
    }), encoding="utf-8")

    missing_database = tmp_path / "missing.sqlite3"
    assert check_worker_health(str(missing_database), str(heartbeat), now=110.0) is False
    assert not missing_database.exists()


def test_worker_health_does_not_initialize_an_empty_existing_database(tmp_path):
    import sqlite3

    database = tmp_path / "empty.sqlite3"
    sqlite3.connect(database).close()
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
    }), encoding="utf-8")

    assert check_worker_health(str(database), str(heartbeat), now=110.0) is False
    connection = sqlite3.connect(database)
    tables = connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    connection.close()
    assert tables == []


def test_worker_health_fails_closed_for_corrupt_database(tmp_path):
    database = tmp_path / "corrupt.sqlite3"
    database.write_bytes(b"not a sqlite database")
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
    }), encoding="utf-8")

    assert check_worker_health(str(database), str(heartbeat), now=110.0) is False


def _ready_voice_runtime():
    return {
        "maya_module_available": True,
        "torch_available": True,
        "soundfile_available": True,
        "ffmpeg_available": True,
        "cuda_available": True,
        "cuda_runtime_version": "12.8",
        "gpu_memory_gib": 12.0,
    }


def test_voice_runtime_health_requires_maya_cuda_wav_ffmpeg_and_vram():
    from scripts.runtime_worker_healthcheck import check_voice_runtime

    assert check_voice_runtime(lambda: _ready_voice_runtime(), mode="gpu") is True

    for key, value in (
        ("maya_module_available", False),
        ("soundfile_available", False),
        ("ffmpeg_available", False),
        ("cuda_available", False),
        ("cuda_runtime_version", "12.1"),
        ("gpu_memory_gib", 9.9),
    ):
        runtime = _ready_voice_runtime()
        runtime[key] = value
        assert check_voice_runtime(lambda runtime=runtime: runtime, mode="gpu") is False


def test_worker_health_can_require_voice_runtime(tmp_path):
    from planet_today.runtime_queue import RuntimeTaskStore

    database = tmp_path / "worker-voice-health.sqlite3"
    RuntimeTaskStore(database)
    heartbeat = tmp_path / "worker-heartbeat.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
        "voice_runtime_ready": True,
    }), encoding="utf-8")

    assert check_worker_health(
        str(database), str(heartbeat), now=110.0,
        require_voice_runtime=True,
    ) is True
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
        "voice_runtime_ready": False,
    }), encoding="utf-8")
    assert check_worker_health(
        str(database), str(heartbeat), now=110.0,
        require_voice_runtime=True,
    ) is False


def test_voice_worker_status_requires_fresh_verified_gpu_heartbeat(tmp_path):
    from scripts.runtime_worker_healthcheck import read_voice_worker_status

    heartbeat = tmp_path / "voice-worker.json"
    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
        "voice_runtime_ready": True,
    }), encoding="utf-8")
    assert read_voice_worker_status(str(heartbeat), now=110.0)["ready"] is True
    assert read_voice_worker_status(str(heartbeat), now=200.0)["ready"] is False

    heartbeat.write_text(json.dumps({
        "heartbeat_at": 100.0,
        "consecutive_errors": 0,
        "last_status": "IDLE",
        "voice_runtime_ready": None,
    }), encoding="utf-8")
    assert read_voice_worker_status(str(heartbeat), now=110.0)["ready"] is False


def test_voice_worker_status_fails_closed_when_heartbeat_is_missing(tmp_path):
    from scripts.runtime_worker_healthcheck import read_voice_worker_status

    assert read_voice_worker_status(str(tmp_path / "missing.json"), now=110.0)["ready"] is False


def test_cpu_runtime_is_a_valid_auto_fallback_when_gpu_runtime_is_unavailable(monkeypatch):
    import scripts.runtime_worker_healthcheck as healthcheck

    monkeypatch.setattr(healthcheck, "check_cpu_voice_runtime", lambda: True)
    unavailable_gpu = lambda: {
        "maya_module_available": True,
        "torch_available": True,
        "soundfile_available": True,
        "ffmpeg_available": True,
        "cuda_available": False,
        "cuda_runtime_version": "12.8",
        "gpu_memory_gib": 0.0,
    }

    assert healthcheck.check_voice_runtime(mode="cpu") is True
    assert healthcheck.check_voice_runtime(unavailable_gpu, mode="auto") is True
    assert healthcheck.check_voice_runtime(unavailable_gpu, mode="gpu") is False
