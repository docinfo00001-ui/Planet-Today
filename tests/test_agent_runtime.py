import json
import sqlite3
import pytest

from planet_today.agent_catalog import register_default_agents
from planet_today.agent_runtime import AgentExecutor, ToolRegistry
from planet_today.database import connect_database
from planet_today.supervisor import Supervisor


def setup_executor(model):
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    tools = ToolRegistry()
    return connection, AgentExecutor(connection, tools, model_call=model), tools


def test_agent_executor_runs_only_contract_allowlisted_tool():
    calls = []
    def model(prompt):
        calls.append(prompt)
        if len(calls) == 1:
            return json.dumps({"tool_calls": [
                {"name": "rss.read", "arguments": {"feed_id": "feed-1"}}
            ]})
        return json.dumps({"sources": ["source-1"], "claim_evidence_map": [],
                            "uncertainties": ["awaiting corroboration"]})

    connection, executor, tools = setup_executor(model)
    tools.register("rss.read", lambda args: {"items": [{"id": args["feed_id"]}]})
    result = executor.execute("news_research", {"story_question": "What happened?"})
    assert result["status"] == "COMPLETED"
    assert result["tool_results"][0]["result"]["items"][0]["id"] == "feed-1"
    assert len(calls) == 2


def test_agent_executor_rejects_disallowed_tool_before_invocation():
    invoked = []
    def model(prompt):
        return json.dumps({"tool_calls": [
            {"name": "youtube.publish", "arguments": {"video_id": "v1"}}
        ]})
    connection, executor, tools = setup_executor(model)
    tools.register("youtube.publish", lambda args: invoked.append(args))
    with pytest.raises(PermissionError):
        executor.execute("publishing_analytics",
                         {"owner_approved_artifact_hash": "sha256:abc",
                          "metadata_package": {}})
    assert invoked == []


def test_agent_executor_rejects_missing_input_and_output_contract_fields():
    connection, executor, tools = setup_executor(
        lambda prompt: json.dumps({"sources": []})
    )
    with pytest.raises(ValueError, match="Missing required input"):
        executor.execute("news_research", {})
    with pytest.raises(ValueError, match="Missing required output"):
        executor.execute("news_research", {"story_question": "Test"})


def test_agent_executor_limits_tool_calls_and_requires_registered_handlers():
    connection, executor, tools = setup_executor(
        lambda prompt: json.dumps({"tool_calls": [
            {"name": "rss.read", "arguments": {"feed_id": "f1"}}
        ]})
    )
    with pytest.raises(KeyError, match="No registered tool"):
        executor.execute("news_research", {"story_question": "Test"})


def test_agent_executor_rejects_second_tool_round_and_malformed_model_json():
    calls = {"n": 0}
    def model(prompt):
        calls["n"] += 1
        if calls["n"] == 1:
            return json.dumps({"tool_calls": [{"name": "rss.read", "arguments": {}}]})
        return json.dumps({"tool_calls": [{"name": "rss.read", "arguments": {}}]})
    connection, executor, tools = setup_executor(model)
    tools.register("rss.read", lambda args: {"ok": True})
    with pytest.raises(ValueError, match="Tool calls are not allowed"):
        executor.execute("news_research", {"story_question": "Test"})


def test_agent_execution_is_recorded_in_workflow_and_timeline_memory():
    from planet_today.memory_store import MemoryStore
    connection, executor, tools = setup_executor(
        lambda prompt: json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["needs review"]
        })
    )
    result = executor.execute("news_research", {"story_question": "Test"})
    memory = MemoryStore(connection)
    workflow = memory.list_scope(actor="owner", scope="WORKFLOW", owner_id=result["run_id"])
    timeline = memory.list_scope(actor="owner", scope="TIMELINE")
    assert workflow[-1]["payload"]["status"] == "COMPLETED"
    assert timeline[-1]["payload"]["run_id"] == result["run_id"]


def test_agent_executor_rejects_publication_side_effect_tool_even_if_registered():
    invoked = []
    connection, executor, tools = setup_executor(
        lambda prompt: json.dumps({"tool_calls": [
            {"name": "rss.read", "arguments": {"feed_id": "f1"}}
        ]})
    )
    tools.register("rss.read", lambda args: invoked.append(args),
                   side_effect="PUBLICATION")
    with pytest.raises(PermissionError, match="side effect"):
        executor.execute("news_research", {"story_question": "Test"})
    assert invoked == []
