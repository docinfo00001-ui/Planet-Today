import pytest

from planet_today.task_manager import Task


def test_valid_task_lifecycle():
    task = Task("task-1", "Prepare news brief")
    for status in ("PLANNED", "READY", "RUNNING", "REVIEW_REQUIRED", "APPROVED", "COMPLETED"):
        task.transition_to(status)

    assert task.status == "COMPLETED"


def test_invalid_transition_is_rejected():
    task = Task("task-2", "Publish without review")

    with pytest.raises(ValueError, match="Invalid task transition"):
        task.transition_to("COMPLETED")


def test_unknown_status_is_rejected():
    task = Task("task-3", "Unknown status")

    with pytest.raises(ValueError, match="Unknown task status"):
        task.transition_to("PUBLISHED")
