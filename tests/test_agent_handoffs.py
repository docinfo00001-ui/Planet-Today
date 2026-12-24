import pytest

from planet_today.agent_registry import AgentDefinition
from planet_today.database import connect_database
from planet_today.supervisor import Supervisor
from planet_today.task_manager import Task


def build_running_task():
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    supervisor.register_agent(AgentDefinition("research", "Research", "Research"))
    supervisor.register_agent(AgentDefinition("writer", "Writer", "Writing"))
    task = Task("story-1", "Prepare a bilingual news package")
    supervisor.create_task(task, assigned_agent_id="research")
    for state in ("PLANNED", "READY", "RUNNING"):
        supervisor.transition_task(task, state)
    return connection, supervisor


def test_handoff_is_durable_and_moves_through_requested_accepted_completed():
    connection, supervisor = build_running_task()

    handoff = supervisor.create_handoff(
        task_id="story-1",
        from_agent_id="research",
        to_agent_id="writer",
        idempotency_key="research-to-writer-v1",
        payload={"research_brief": "Three corroborated sources; one unresolved claim."},
    )
    assert handoff["status"] == "REQUESTED"

    accepted = supervisor.accept_handoff(handoff["handoff_id"], agent_id="writer")
    assert accepted["status"] == "ACCEPTED"

    completed = supervisor.complete_handoff(
        handoff["handoff_id"], agent_id="writer",
        result={"draft_reference": "artifact://script-v1"},
    )
    assert completed["status"] == "COMPLETED"
    assert completed["payload"]["research_brief"].startswith("Three corroborated")
    assert completed["result"] == {"draft_reference": "artifact://script-v1"}

    reopened = Supervisor(connection)
    stored = reopened.get_handoff(handoff["handoff_id"])
    assert stored == completed
    connection.close()


def test_handoff_creation_is_idempotent_and_rejects_key_reuse_with_different_payload():
    connection, supervisor = build_running_task()
    arguments = {
        "task_id": "story-1", "from_agent_id": "research",
        "to_agent_id": "writer", "idempotency_key": "same-handoff",
        "payload": {"brief": "Version one"},
    }
    first = supervisor.create_handoff(**arguments)
    replay = supervisor.create_handoff(**arguments)
    assert replay["handoff_id"] == first["handoff_id"]

    with pytest.raises(ValueError, match="different handoff payload"):
        supervisor.create_handoff(**{**arguments, "payload": {"brief": "Changed"}})
    connection.close()


def test_only_target_agent_can_accept_or_complete_handoff():
    connection, supervisor = build_running_task()
    handoff = supervisor.create_handoff(
        task_id="story-1", from_agent_id="research", to_agent_id="writer",
        idempotency_key="target-only", payload={"brief": "Ready"},
    )
    with pytest.raises(PermissionError, match="assigned target"):
        supervisor.accept_handoff(handoff["handoff_id"], agent_id="research")

    supervisor.accept_handoff(handoff["handoff_id"], agent_id="writer")
    with pytest.raises(PermissionError, match="assigned target"):
        supervisor.complete_handoff(
            handoff["handoff_id"], agent_id="research", result={"done": True}
        )
    connection.close()


def test_handoff_rejects_same_agent_disabled_target_and_non_running_task():
    connection, supervisor = build_running_task()
    supervisor.register_agent(AgentDefinition("disabled", "Disabled", "Writing", enabled=False))

    with pytest.raises(ValueError, match="different agents"):
        supervisor.create_handoff(
            task_id="story-1", from_agent_id="research", to_agent_id="research",
            idempotency_key="same-agent", payload={"brief": "x"},
        )
    with pytest.raises(ValueError, match="disabled"):
        supervisor.create_handoff(
            task_id="story-1", from_agent_id="research", to_agent_id="disabled",
            idempotency_key="disabled-target", payload={"brief": "x"},
        )
    supervisor.transition_task(
        Task("story-1", "Prepare a bilingual news package", status="RUNNING"),
        "REVIEW_REQUIRED",
    )
    with pytest.raises(ValueError, match="RUNNING"):
        supervisor.create_handoff(
            task_id="story-1", from_agent_id="research", to_agent_id="writer",
            idempotency_key="not-running", payload={"brief": "x"},
        )
    connection.close()
