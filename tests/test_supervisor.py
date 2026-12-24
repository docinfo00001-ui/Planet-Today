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



def test_supervisor_rehydrates_registered_agents_after_database_reopen(tmp_path):
    database_path = tmp_path / "supervisor-persistence.sqlite3"
    first_connection = connect_database(database_path)
    first_supervisor = Supervisor(first_connection)
    first_supervisor.register_agent(
        AgentDefinition("research", "Research Agent", "Research")
    )
    first_connection.close()

    reopened_connection = connect_database(database_path)
    reopened_supervisor = Supervisor(reopened_connection)
    task = Task("task-after-restart", "Continue research after restart")

    reopened_supervisor.create_task(
        task, task_type="RESEARCH", assigned_agent_id="research"
    )

    stored = reopened_connection.execute(
        "SELECT assigned_agent_id, status FROM tasks WHERE task_id = ?",
        (task.task_id,),
    ).fetchone()
    assert stored["assigned_agent_id"] == "research"
    assert stored["status"] == "REQUESTED"
    reopened_connection.close()


def test_supervisor_rejects_assignment_to_disabled_agent():
    connection = connect_database()
    supervisor = Supervisor(connection)
    supervisor.register_agent(
        AgentDefinition("disabled", "Disabled Agent", "Research", enabled=False)
    )

    with pytest.raises(ValueError, match="disabled agent"):
        supervisor.create_task(
            Task("task-disabled", "Must not be assigned"),
            assigned_agent_id="disabled",
        )

    assert connection.execute(
        "SELECT COUNT(*) FROM tasks WHERE task_id = ?", ("task-disabled",)
    ).fetchone()[0] == 0
    connection.close()


def test_supervisor_requires_new_tasks_to_start_in_requested_state():
    connection = connect_database()
    supervisor = Supervisor(connection)
    task = Task("task-pretransitioned", "Must start at requested", status="READY")

    with pytest.raises(ValueError, match="must start in REQUESTED"):
        supervisor.create_task(task)

    assert connection.execute(
        "SELECT COUNT(*) FROM tasks WHERE task_id = ?", (task.task_id,)
    ).fetchone()[0] == 0
    connection.close()


def test_failed_agent_persistence_does_not_pollute_in_memory_registry():
    import sqlite3

    connection = connect_database()
    supervisor = Supervisor(connection)
    connection.execute("""
        CREATE TRIGGER reject_agent_insert BEFORE INSERT ON agents
        BEGIN SELECT RAISE(ABORT, 'simulated storage failure'); END
    """)
    connection.commit()

    with pytest.raises(sqlite3.IntegrityError, match="simulated storage failure"):
        supervisor.register_agent(
            AgentDefinition("research", "Research Agent", "Research")
        )

    assert supervisor.registry.list_agents() == []
    assert connection.execute(
        "SELECT COUNT(*) FROM agents WHERE agent_id = 'research'"
    ).fetchone()[0] == 0
    connection.close()


def test_failed_status_audit_does_not_leave_task_in_memory_ahead_of_database():
    import sqlite3

    connection = connect_database()
    supervisor = Supervisor(connection)
    task = Task("task-audit-failure", "Keep task state consistent")
    supervisor.create_task(task)
    connection.execute("""
        CREATE TRIGGER reject_task_status_audit BEFORE INSERT ON audit_events
        WHEN NEW.action = 'TASK_STATUS_CHANGED'
        BEGIN SELECT RAISE(ABORT, 'simulated audit storage failure'); END
    """)
    connection.commit()

    with pytest.raises(sqlite3.IntegrityError, match="simulated audit storage failure"):
        supervisor.transition_task(task, "PLANNED")

    assert task.status == "REQUESTED"
    assert supervisor.get_task_status(task.task_id) == "REQUESTED"
    connection.close()



def test_agent_handoff_lifecycle_is_durable_and_auditable(tmp_path):
    database_path = tmp_path / "handoff-lifecycle.sqlite3"
    connection = connect_database(database_path)
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition("editor", "Editor", "Editorial"))
    supervisor.register_agent(AgentDefinition("research", "Research", "Research"))
    task = Task("handoff-task", "Research and verify story")
    supervisor.create_task(task, task_type="NEWS", assigned_agent_id="editor")
    for status in ("PLANNED", "READY", "RUNNING"):
        supervisor.transition_task(task, status)

    handoff = supervisor.create_handoff(
        task_id=task.task_id, from_agent_id="editor", to_agent_id="research",
        idempotency_key="research-stage-1",
        payload={"brief": "Verify the claims", "language": "en"},
    )
    assert handoff["status"] == "REQUESTED"
    accepted = supervisor.accept_handoff(handoff["handoff_id"], agent_id="research")
    assert accepted["status"] == "ACCEPTED"
    assert supervisor.get_handoff(handoff["handoff_id"])["status"] == "ACCEPTED"
    completed = supervisor.complete_handoff(
        handoff["handoff_id"], agent_id="research",
        result={"evidence_count": 4, "status": "ready_for_editorial_review"},
    )
    assert completed["status"] == "COMPLETED"
    assert completed["result"]["evidence_count"] == 4
    assert supervisor.get_task_status(task.task_id) == "RUNNING"
    connection.close()

    reopened = connect_database(database_path)
    restored = Supervisor(reopened).get_handoff(handoff["handoff_id"])
    assert restored["status"] == "COMPLETED"
    assert restored["payload"]["brief"] == "Verify the claims"
    assert restored["result"]["status"] == "ready_for_editorial_review"
    reopened.close()


def test_agent_handoff_idempotency_rejects_reused_key_with_changed_payload():
    connection = connect_database()
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition("editor", "Editor", "Editorial"))
    supervisor.register_agent(AgentDefinition("research", "Research", "Research"))
    task = Task("handoff-idempotency", "Research a story")
    supervisor.create_task(task, assigned_agent_id="editor")
    for status in ("PLANNED", "READY", "RUNNING"):
        supervisor.transition_task(task, status)

    first = supervisor.create_handoff(
        task_id=task.task_id, from_agent_id="editor", to_agent_id="research",
        idempotency_key="same-operation",
        payload={"brief": "Original brief"},
    )
    retry = supervisor.create_handoff(
        task_id=task.task_id, from_agent_id="editor", to_agent_id="research",
        idempotency_key="same-operation",
        payload={"brief": "Original brief"},
    )
    assert retry["handoff_id"] == first["handoff_id"]

    with pytest.raises(ValueError, match="different handoff payload"):
        supervisor.create_handoff(
            task_id=task.task_id, from_agent_id="editor", to_agent_id="research",
            idempotency_key="same-operation",
            payload={"brief": "Changed brief"},
        )
    connection.close()


def test_only_target_agent_can_accept_or_complete_handoff():
    connection = connect_database()
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition("editor", "Editor", "Editorial"))
    supervisor.register_agent(AgentDefinition("research", "Research", "Research"))
    supervisor.register_agent(AgentDefinition("writer", "Writer", "Writing"))
    task = Task("handoff-authority", "Research then write")
    supervisor.create_task(task, assigned_agent_id="editor")
    for status in ("PLANNED", "READY", "RUNNING"):
        supervisor.transition_task(task, status)
    handoff = supervisor.create_handoff(
        task_id=task.task_id, from_agent_id="editor", to_agent_id="research",
        idempotency_key="target-only",
        payload={"brief": "Research this"},
    )

    with pytest.raises(PermissionError, match="target agent"):
        supervisor.accept_handoff(handoff["handoff_id"], agent_id="writer")
    assert supervisor.get_task_status(task.task_id) == "RUNNING"
    accepted = supervisor.accept_handoff(handoff["handoff_id"], agent_id="research")
    assert accepted["status"] == "ACCEPTED"
    with pytest.raises(PermissionError, match="target agent"):
        supervisor.complete_handoff(
            handoff["handoff_id"], agent_id="writer", result={"done": True}
        )
    assert supervisor.get_handoff(handoff["handoff_id"])["status"] == "ACCEPTED"
    connection.close()



def test_agent_handoff_failure_marks_task_failed_for_durable_retry():
    connection = connect_database()
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition("editor", "Editor", "Editorial"))
    supervisor.register_agent(AgentDefinition("research", "Research", "Research"))
    task = Task("handoff-failure", "Research a story")
    supervisor.create_task(task, assigned_agent_id="editor")
    for status in ("PLANNED", "READY", "RUNNING"):
        supervisor.transition_task(task, status)
    handoff = supervisor.create_handoff(
        task_id=task.task_id, from_agent_id="editor", to_agent_id="research",
        idempotency_key="research-attempt-1", payload={"brief": "Verify claims"},
    )
    supervisor.accept_handoff(handoff["handoff_id"], agent_id="research")

    failed = supervisor.fail_handoff(
        handoff["handoff_id"], agent_id="research",
        reason="Required source material was unavailable",
    )

    assert failed["status"] == "FAILED"
    assert failed["failure_reason"] == "Required source material was unavailable"
    assert supervisor.get_task_status(task.task_id) == "FAILED"
    events = connection.execute(
        "SELECT action FROM audit_events WHERE target_id=? ORDER BY event_id",
        (handoff["handoff_id"],),
    ).fetchall()
    assert [row["action"] for row in events] == [
        "AGENT_HANDOFF_REQUESTED", "AGENT_HANDOFF_ACCEPTED", "AGENT_HANDOFF_FAILED"
    ]
    connection.close()


def test_only_target_agent_can_fail_an_accepted_handoff():
    connection = connect_database()
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition("editor", "Editor", "Editorial"))
    supervisor.register_agent(AgentDefinition("research", "Research", "Research"))
    supervisor.register_agent(AgentDefinition("writer", "Writer", "Writing"))
    task = Task("handoff-failure-owner", "Research then write")
    supervisor.create_task(task, assigned_agent_id="editor")
    for status in ("PLANNED", "READY", "RUNNING"):
        supervisor.transition_task(task, status)
    handoff = supervisor.create_handoff(
        task_id=task.task_id, from_agent_id="editor", to_agent_id="research",
        idempotency_key="target-failure-only", payload={"brief": "Research this"},
    )
    supervisor.accept_handoff(handoff["handoff_id"], agent_id="research")

    with pytest.raises(PermissionError, match="target agent"):
        supervisor.fail_handoff(
            handoff["handoff_id"], agent_id="writer", reason="Not my handoff"
        )
    assert supervisor.get_handoff(handoff["handoff_id"])["status"] == "ACCEPTED"
    assert supervisor.get_task_status(task.task_id) == "RUNNING"
    connection.close()
