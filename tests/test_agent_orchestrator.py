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

def test_pipeline_orchestrates_all_ten_canonical_agents_with_nine_handoffs():
    outputs = {
        "chief_editor": {"assignment_plan": [], "handoff_ids": [], "escalations": []},
        "news_research": {"sources": [], "claim_evidence_map": [], "uncertainties": []},
        "scriptwriter": {"script": "draft", "attributions": [], "source_references": []},
        "language_editor": {"localized_script": "localized", "semantic_parity_report": {}},
        "voice_audio": {"audio_artifact": {}, "audio_qc_report": {}, "voice_provenance": {}},
        "video_editor": {"video_artifacts": [], "edit_manifest": {}, "media_metadata": {}},
        "graphics_design": {"graphics": [], "asset_manifest": {}, "legibility_report": {}},
        "subtitle_accessibility": {"subtitle_file": {}, "timing_report": {}, "readability_report": {}},
        "quality_assurance": {"test_results": [], "defects": [], "release_recommendation": "REVIEW"},
        "publishing_analytics": {"upload_readiness": "REVIEW_ONLY", "metadata_validation": {}, "analytics_report": {}},
    }
    inputs = {
        "chief_editor": {"approved_research_brief_or_task": {"task": "Produce bilingual news draft"}},
        "news_research": {"story_question": "What happened?"},
        "scriptwriter": {"approved_research_brief": {"sources": ["source-1"]}, "editorial_decision": "approved"},
        "language_editor": {"source_script": "Draft", "source_language": "en", "target_language": "bn"},
        "voice_audio": {"approved_script": "Approved draft", "language": "bn", "voice_profile": "approved-bn"},
        "video_editor": {"approved_scripts": {"en": "Draft", "bn": "খসড়া"}, "cleared_assets": [], "audio_artifacts": []},
        "graphics_design": {"approved_story_facts": [], "brand_specification": {}},
        "subtitle_accessibility": {"approved_script": "Approved draft", "audio_artifact": {}, "language": "bn"},
        "quality_assurance": {"production_package": {}, "acceptance_matrix": {}},
        "publishing_analytics": {"owner_approved_artifact_hash": "sha256:owner-review-only", "metadata_package": {}},
    }

    def model_call(prompt):
        request = json.loads(prompt)
        return json.dumps(outputs[request["agent_id"]])

    connection, supervisor, orchestrator = make_orchestrator(model_call)
    ordered_agents = list(inputs)
    result = orchestrator.run_pipeline(
        title="All ten newsroom roles",
        steps=[
            {"agent_id": agent_id, "input": inputs[agent_id]}
            for agent_id in ordered_agents
        ],
        task_id="p1a-all-ten",
    )

    assert result["status"] == "REVIEW_REQUIRED"
    assert [item["agent_id"] for item in result["steps"]] == ordered_agents
    assert len(result["handoff_ids"]) == 9
    assert all(supervisor.get_handoff(handoff_id)["status"] == "COMPLETED"
               for handoff_id in result["handoff_ids"])
    assert supervisor.get_task_status("p1a-all-ten") == "REVIEW_REQUIRED"
    assert result["owner_review_required"] is True
    assert result["publication_permitted"] is False
    connection.close()
