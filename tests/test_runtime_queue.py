import pytest
from planet_today.runtime_queue import RuntimeTaskStore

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
    assert store.claim_next("worker-b",now=5)["attempts"] == 2
    assert store.fail(task["task_id"],"worker-b","permanent",now=6) == "FAILED"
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
