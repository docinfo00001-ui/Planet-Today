import pytest

from planet_today.runtime_queue import RuntimeTaskStore
from planet_today.runtime_task_registry import (\n    RuntimeTaskHandlerRegistry,\n    build_worker_with_extensions,\n)
from scripts.runtime_worker import build_worker_with_extensions


def test_registry_rejects_blank_task_types_and_non_callable_handlers():
    registry = RuntimeTaskHandlerRegistry()

    with pytest.raises(ValueError, match="task_type"):
        registry.register(" ", lambda payload: payload)
    with pytest.raises(TypeError, match="callable"):
        registry.register("custom_task", None)


def test_registry_rejects_duplicate_task_handler_registration():
    registry = RuntimeTaskHandlerRegistry()
    registry.register("custom_task", lambda payload: {"first": payload})

    with pytest.raises(ValueError, match="already registered"):
        registry.register("custom_task", lambda payload: {"second": payload})


def test_worker_executes_an_injected_extension_handler_without_worker_edits(tmp_path):
    database_path = tmp_path / "extension.sqlite3"
    store = RuntimeTaskStore(database_path)
    task = store.enqueue(
        "extension:one", "custom_extension_task", {"value": 7}, now=10
    )
    registry = RuntimeTaskHandlerRegistry()
    registry.register(
        "custom_extension_task",
        lambda payload: {
            "status": "EXTENSION_COMPLETED",
            "doubled": payload["value"] * 2,
        },
    )

    worker = build_worker_with_extensions(database_path, "extension-worker", registry)
    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"] == {"status": "EXTENSION_COMPLETED", "doubled": 14}
    assert store.get(task["task_id"])["status"] == "COMPLETED"


def test_extensions_cannot_override_safety_critical_builtin_handlers(tmp_path):
    database_path = tmp_path / "extension-collision.sqlite3"
    registry = RuntimeTaskHandlerRegistry()
    registry.register("collect_reviewed_feed", lambda payload: {"bypassed_review": True})

    with pytest.raises(ValueError, match="already registered"):
        build_worker(database_path, "extension-worker", handler_registry=registry)
