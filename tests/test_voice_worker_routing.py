from planet_today.runtime_queue import RuntimeTaskStore, RuntimeWorker


def test_worker_claims_only_its_configured_task_types(tmp_path):
    store = RuntimeTaskStore(tmp_path / "voice-routing.sqlite3")
    cpu = store.enqueue("production:cpu", "produce_approved_script_cpu", {"draft_id": "d1"}, now=1)
    gpu = store.enqueue("production:gpu", "produce_approved_script_gpu", {"draft_id": "d2"}, now=1)

    cpu_worker = RuntimeWorker(
        store, "cpu-worker",
        {"produce_approved_script_cpu": lambda payload: {"mode": "cpu"}},
        allowed_task_types={"produce_approved_script_cpu"},
    )
    outcome = cpu_worker.run_once(now=1)

    assert outcome["status"] == "COMPLETED"
    assert outcome["task_id"] == cpu["task_id"]
    assert store.get(cpu["task_id"])["status"] == "COMPLETED"
    assert store.get(gpu["task_id"])["status"] == "PENDING"


def test_cpu_worker_does_not_consume_gpu_task_when_cpu_task_is_absent(tmp_path):
    store = RuntimeTaskStore(tmp_path / "voice-routing-empty.sqlite3")
    gpu = store.enqueue("production:gpu", "produce_approved_script_gpu", {"draft_id": "d2"}, now=1)
    cpu_worker = RuntimeWorker(
        store, "cpu-worker",
        {"produce_approved_script_cpu": lambda payload: {"mode": "cpu"}},
        allowed_task_types={"produce_approved_script_cpu"},
    )

    assert cpu_worker.run_once(now=1) == {"status": "IDLE"}
    assert store.get(gpu["task_id"])["status"] == "PENDING"
