import json
import sqlite3

from planet_today.agent_catalog import register_default_agents
from planet_today.agent_evaluation import AgentEvaluator
from planet_today.agent_runtime import AgentExecutor, ToolRegistry
from planet_today.database import connect_database
from planet_today.supervisor import Supervisor


def test_agent_evaluation_records_evidence_and_awards_only_earned_foundation_level():
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["unverified"]
        }),
    )
    evaluator = AgentEvaluator(connection, executor)
    cases = [
        {"case_id": f"case-{i}", "input": {"story_question": f"Question {i}"},
         "expected_fields": {"sources": ["source-1"]}}
        for i in range(3)
    ]
    result = evaluator.evaluate("news_research", suite_version="news-research-v1",
                                cases=cases)
    assert result["status"] == "PASSED"
    assert result["proficiency_level"] == "FOUNDATION"
    assert result["score"] == 1.0
    history = evaluator.history("news_research")
    assert len(history) == 1
    assert len(history[0]["evidence"]["case_results"]) == 3


def test_agent_evaluation_does_not_award_level_below_threshold():
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({"sources": []}),
    )
    evaluator = AgentEvaluator(connection, executor)
    cases = [
        {"case_id": f"case-{i}", "input": {"story_question": f"Question {i}"},
         "expected_fields": {"sources": ["expected"]}}
        for i in range(3)
    ]
    result = evaluator.evaluate("news_research", suite_version="news-research-v1",
                                cases=cases)
    assert result["status"] == "FAILED"
    assert result["proficiency_level"] is None
    assert result["next_training_needs"] == ["case-0", "case-1", "case-2"]
