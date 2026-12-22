import json

import pytest

from planet_today.agent_catalog import register_default_agents
from planet_today.agent_orchestrator import AgentOrchestrator
from planet_today.agent_runtime import AgentExecutor, ToolRegistry
from planet_today.database import connect_database
from planet_today.supervisor import Supervisor


def make_orchestrator(model_call):
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    executor = AgentExecutor(connection, ToolRegistry(), model_call=model_call)
    return connection, supervisor, AgentOrchestrator(supervisor, executor)


def test_pipeline_executes_two_agents_with_durable_handoff_and_stops_for_review():
    received_inputs = {}

    def model_call(prompt):
        request = json.loads(prompt)
        received_inputs[request["agent_id"]] = request["input"]
        if request["agent_id"] == "news_research":
            return json.dumps({
                "sources": ["source-1"],
                "claim_evidence_map": [{"claim": "A", "source": "source-1"}],
                "uncertainties": [],
            })
        return json.dumps({
            "script": "A sourced draft.",
            "attributions": ["source-1"],
            "source_references": ["source-1"],
        })

    connection, supervisor, orchestrator = make_orchestrator(model_call)
    result = orchestrator.run_pipeline(
        title="Research and draft",
        steps=[
            {"agent_id": "news_research", "input": {"story_question": "What happened?"}},
            {"agent_id": "scriptwriter", "input": {
                "editorial_decision": "approved",
            }, "input_from_previous": {
                "approved_research_brief": "sources",
            }},
        ],
        task_id="p1a-success",
    )

    assert result["status"] == "REVIEW_REQUIRED"
    assert [item["agent_id"] for item in result["steps"]] == [
        "news_research", "scriptwriter"
    ]
    assert len(result["handoff_ids"]) == 1
    handoff = supervisor.get_handoff(result["handoff_ids"][0])
    assert handoff["status"] == "COMPLETED"
    assert handoff["from_agent_id"] == "news_research"
    assert handoff["to_agent_id"] == "scriptwriter"
    assert supervisor.get_task_status("p1a-success") == "REVIEW_REQUIRED"
    assert received_inputs["scriptwriter"]["approved_research_brief"] == ["source-1"]
    connection.close()


def test_pipeline_failure_marks_accepted_handoff_and_task_failed():
    def model_call(prompt):
        request = json.loads(prompt)
        if request["agent_id"] == "news_research":
            return json.dumps({
                "sources": ["source-1"],
                "claim_evidence_map": [],
                "uncertainties": [],
            })
        return "not-json"

    connection, supervisor, orchestrator = make_orchestrator(model_call)
    with pytest.raises(ValueError, match="valid JSON object"):
        orchestrator.run_pipeline(
            title="Fail safely",
            steps=[
                {"agent_id": "news_research", "input": {"story_question": "Question"}},
                {"agent_id": "scriptwriter", "input": {
                    "approved_research_brief": {"source": "source-1"},
                    "editorial_decision": "approved",
                }},
            ],
            task_id="p1a-failure",
        )

    assert supervisor.get_task_status("p1a-failure") == "FAILED"
    handoffs = connection.execute(
        "SELECT status FROM agent_handoffs WHERE task_id='p1a-failure'"
    ).fetchall()
    assert [row["status"] for row in handoffs] == ["FAILED"]
    connection.close()


def test_pipeline_rejects_empty_or_malformed_steps_before_creating_task():
    connection, supervisor, orchestrator = make_orchestrator(
        lambda prompt: json.dumps({})
    )
    with pytest.raises(ValueError, match="at least one agent step"):
        orchestrator.run_pipeline(title="Empty", steps=[], task_id="empty")
    assert connection.execute(
        "SELECT COUNT(*) FROM tasks WHERE task_id='empty'"
    ).fetchone()[0] == 0

    with pytest.raises(ValueError, match="agent_id and input"):
        orchestrator.run_pipeline(
            title="Malformed", steps=[{"agent_id": "news_research"}],
            task_id="malformed",
        )
    connection.close()
