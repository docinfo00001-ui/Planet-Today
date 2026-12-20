import pytest
from planet_today.runtime_queue import RuntimeTaskStore, RuntimeWorker

def test_enqueue_is_idempotent_and_payload_conflicts_fail(tmp_path):
    store=RuntimeTaskStore(tmp_path/"queue.sqlite3")
    first=store.enqueue("news:42","render",{"story_id":"42"},now=10)
    again=store.enqueue("news:42","render",{"story_id":"42"},now=11)
    assert first["created"] is True and again["created"] is False
    assert first["task_id"] == again["task_id"]
    with pytest.raises(ValueError,match="different task payload"):
        store.enqueue("news:42","render",{"story_id":"43"},now=12)

def test_task_retries_then_fails_at_attempt_limit(tmp_path):
    store=RuntimeTaskStore(tmp_path/"queue.sqlite3")
    task=store.enqueue("a","render",{"x":1},now=0,max_attempts=2)
    claimed=store.claim_next("worker-a",now=0)
    assert claimed["task_id"] == task["task_id"] and claimed["attempts"] == 1
    assert store.fail(task["task_id"],"worker-a","transient",now=1,retry_delay_seconds=5) == "RETRY"
    assert store.claim_next("worker-b",now=6)["attempts"] == 2
    assert store.fail(task["task_id"],"worker-b","permanent",now=7) == "FAILED"
    assert store.get(task["task_id"])["status"] == "FAILED"

def test_expired_worker_lease_is_recovered_without_double_claim(tmp_path):
    store=RuntimeTaskStore(tmp_path/"queue.sqlite3")
    task=store.enqueue("b","render",{},now=0,max_attempts=2)
    assert store.claim_next("worker-a",now=0,lease_seconds=2)["task_id"] == task["task_id"]
    assert store.claim_next("worker-b",now=1) is None
    reclaimed=store.claim_next("worker-b",now=2)
    assert reclaimed["task_id"] == task["task_id"]
    assert reclaimed["attempts"] == 2
    with pytest.raises(ValueError,match="not leased"):
        store.complete(task["task_id"],"worker-a",now=3)
    store.complete(task["task_id"],"worker-b",now=4)
    assert store.get(task["task_id"])["status"] == "COMPLETED"

def test_queue_survives_store_recreation(tmp_path):
    path=tmp_path/"durable.sqlite3"
    store=RuntimeTaskStore(path)
    task=store.enqueue("persistent","analysis",{"story":"one"},now=1)
    reopened=RuntimeTaskStore(path)
    assert reopened.get(task["task_id"])["payload"] == {"story":"one"}
    assert reopened.health()["status"] == "HEALTHY"

def test_worker_dispatches_registered_handler_and_records_completion(tmp_path):
    from planet_today.runtime_queue import RuntimeWorker
    store=RuntimeTaskStore(tmp_path/"worker.sqlite3")
    task=store.enqueue("worker:1","summarize",{"headline":"test"},now=1)
    worker=RuntimeWorker(store,"worker-1",{"summarize":lambda payload: payload["headline"].upper()})
    result=worker.run_once(now=1)
    assert result["status"] == "COMPLETED"
    assert result["result"] == "TEST"
    assert store.get(task["task_id"])["status"] == "COMPLETED"

def test_worker_records_retry_on_handler_error(tmp_path):
    from planet_today.runtime_queue import RuntimeWorker
    store=RuntimeTaskStore(tmp_path/"worker-error.sqlite3")
    task=store.enqueue("worker:2","fail",{},now=1,max_attempts=2)
    worker=RuntimeWorker(store,"worker-1",{"fail":lambda payload: 1/0},retry_delay_seconds=4)
    result=worker.run_once(now=1)
    assert result["status"] == "RETRY"
    assert "ZeroDivisionError" in result["error"]
    assert store.get(task["task_id"])["attempts"] == 1


def test_queue_health_degrades_when_tasks_are_terminally_failed(tmp_path):
    store = RuntimeTaskStore(tmp_path / "health.sqlite3")
    task = store.enqueue("health:1", "render", {}, now=0, max_attempts=1)
    claimed = store.claim_next("worker", now=0)
    assert claimed["task_id"] == task["task_id"]
    assert store.fail(task["task_id"], "worker", "render failed", now=1) == "FAILED"

    health = store.health(now=1)

    assert health["status"] == "DEGRADED"
    assert health["failed_count"] == 1
    assert health["task_counts"]["FAILED"] == 1


def test_queue_health_detects_expired_running_leases(tmp_path):
    store = RuntimeTaskStore(tmp_path / "health-lease.sqlite3")
    store.enqueue("health:2", "render", {}, now=0)
    store.claim_next("worker", now=0, lease_seconds=2)

    health = store.health(now=3)

    assert health["status"] == "DEGRADED"
    assert health["expired_lease_count"] == 1


def test_worker_renews_lease_during_long_running_handler(tmp_path):
    import threading
    import time
    from planet_today.runtime_queue import RuntimeWorker

    store = RuntimeTaskStore(tmp_path / "long-task.sqlite3")
    task = store.enqueue("long:1", "long", {}, now=time.time(), max_attempts=2)
    handler_started = threading.Event()
    finish_handler = threading.Event()
    outcomes = []

    def long_handler(payload):
        handler_started.set()
        finish_handler.wait(timeout=3)
        return "finished"

    worker = RuntimeWorker(
        store, "worker-a", {"long": long_handler}, lease_seconds=1
    )
    thread = threading.Thread(
        target=lambda: outcomes.append(worker.run_once(now=time.time()))
    )
    thread.start()
    assert handler_started.wait(timeout=1)
    time.sleep(1.2)

    competing_claim = store.claim_next("worker-b", now=time.time(), lease_seconds=1)
    finish_handler.set()
    thread.join(timeout=2)

    assert not thread.is_alive()
    assert competing_claim is None
    assert outcomes[0]["status"] == "COMPLETED"
    assert store.get(task["task_id"])["status"] == "COMPLETED"


def test_expired_lease_owner_cannot_complete_before_reclaim(tmp_path):
    store = RuntimeTaskStore(tmp_path / "expired-complete.sqlite3")
    task = store.enqueue("expired:complete", "render", {}, now=10)
    store.claim_next("worker-a", now=10, lease_seconds=2)

    with pytest.raises(ValueError, match="not leased"):
        store.complete(task["task_id"], "worker-a", now=12)

    assert store.get(task["task_id"])["status"] == "RUNNING"


def test_expired_lease_owner_cannot_fail_before_reclaim(tmp_path):
    store = RuntimeTaskStore(tmp_path / "expired-fail.sqlite3")
    task = store.enqueue("expired:fail", "render", {}, now=10)
    store.claim_next("worker-a", now=10, lease_seconds=2)

    with pytest.raises(ValueError, match="not leased"):
        store.fail(task["task_id"], "worker-a", "late failure", now=12)

    assert store.get(task["task_id"])["status"] == "RUNNING"


def test_worker_persists_handler_result_for_the_review_ui(tmp_path):
    from planet_today.runtime_queue import RuntimeWorker

    store = RuntimeTaskStore(tmp_path / "result-persistence.sqlite3")
    task = store.enqueue("review-result:1", "produce", {"draft_id": "draft-1"}, now=10)
    expected = {
        "draft_id": "draft-1",
        "status": "REVIEW_REQUIRED",
        "publication_status": "NOT_PUBLISHED",
        "videos": {"en": {"path": "/outputs/draft-1-en.mp4"}},
    }
    worker = RuntimeWorker(
        store, "review-worker", {"produce": lambda payload: expected}
    )

    outcome = worker.run_once(now=10)
    persisted = store.get(task["task_id"])

    assert outcome["status"] == "COMPLETED"
    assert persisted["status"] == "COMPLETED"
    assert persisted["result"] == expected


def test_existing_queue_database_is_migrated_with_result_column(tmp_path):
    import sqlite3

    path = tmp_path / "legacy-queue.sqlite3"
    db = sqlite3.connect(path)
    db.execute("""
        CREATE TABLE runtime_tasks (
            task_id TEXT PRIMARY KEY, idempotency_key TEXT NOT NULL UNIQUE,
            task_type TEXT NOT NULL, payload_json TEXT NOT NULL,
            status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
            max_attempts INTEGER NOT NULL, available_at REAL NOT NULL,
            lease_owner TEXT, lease_until REAL, last_error TEXT,
            created_at REAL NOT NULL, updated_at REAL NOT NULL
        )
    """)
    db.commit()
    db.close()

    store = RuntimeTaskStore(path)
    task = store.enqueue("legacy:1", "render", {"draft_id": "old"}, now=1)
    assert store.get(task["task_id"])["result"] is None


def test_runtime_worker_heartbeat_callback_runs_during_long_task(tmp_path):
    import time

    store = RuntimeTaskStore(tmp_path / "heartbeat-callback.sqlite3")
    store.enqueue("long-task", "slow", {}, now=1)
    callbacks = []

    def slow_handler(payload):
        time.sleep(0.08)
        return {"ok": True}

    worker = RuntimeWorker(
        store,
        {"slow": slow_handler},
        worker_id="heartbeat-worker",
        lease_seconds=2,
        heartbeat_interval_seconds=0.01,
        heartbeat_callback=lambda: callbacks.append(time.time()),
    )
    result = worker.run_once(now=1)

    assert result["status"] == "COMPLETED"
    assert callbacks
