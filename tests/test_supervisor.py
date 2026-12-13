import pytest

from planet_today.agent_registry import AgentDefinition
from planet_today.database import connect_database
from planet_today.supervisor import Supervisor
from planet_today.task_manager import Task


def test_supervisor_integrates_agents_tasks_and_audit_log():
    connection = connect_database()
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition("research", "Research Agent", "Research"))
    task = Task("task-1", "Collect source material")
    supervisor.create_task(task, task_type="RESEARCH", assigned_agent_id="research")

    supervisor.transition_task(task, "PLANNED")
    supervisor.transition_task(task, "READY")

    assert supervisor.get_task_status("task-1") == "READY"
    events = connection.execute(
        "SELECT action FROM audit_events WHERE target_id = ? ORDER BY event_id",
        ("task-1",),
    ).fetchall()
    assert [row["action"] for row in events] == [
        "TASK_CREATED", "TASK_STATUS_CHANGED", "TASK_STATUS_CHANGED"
    ]
    connection.close()


def test_supervisor_rejects_unknown_agent_assignment():
    connection = connect_database()
    supervisor = Supervisor(connection)

    with pytest.raises(KeyError, match="Unknown agent"):
        supervisor.create_task(Task("task-2", "Invalid assignment"),
                               assigned_agent_id="missing")
    connection.close()


def test_supervisor_rejects_invalid_transition_without_changing_database():
    connection = connect_database()
    supervisor = Supervisor(connection)
    task = Task("task-3", "Approval gate")
    supervisor.create_task(task)

    with pytest.raises(ValueError, match="Invalid task transition"):
        supervisor.transition_task(task, "COMPLETED")

    assert task.status == "REQUESTED"
    assert supervisor.get_task_status("task-3") == "REQUESTED"
    connection.close()
