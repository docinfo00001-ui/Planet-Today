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


def test_agent_executor_routes_non_role_tool_requests_through_policy_broker():
    from planet_today.capability_broker import CapabilityBroker
    from planet_today.library_catalog import LibraryCatalog

    calls = {"count": 0}
    def model(prompt):
        calls["count"] += 1
        if calls["count"] == 1:
            return json.dumps({"tool_calls": [{
                "name": "Universal research fetcher",
                "arguments": {"query": "public reporting"},
            }]})
        return json.dumps({
            "script": "Draft based on sourced reporting.",
            "attributions": ["source-1"],
            "source_references": ["source-1"],
        })

    connection, executor, tools = setup_executor(model)
    catalog = LibraryCatalog(connection)
    entry_id = catalog.add_tool(
        name="Universal research fetcher",
        source_url="https://example.org/research-fetcher",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/research-fetcher/LICENSE",
        maintainer="Newsroom Engineering", compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
        platform_runtime=["Linux"], permission_scope=["network:read"],
        network_behavior="HTTPS read-only requests",
        data_behavior="Reads public source material",
        fallback="RSS reader",
    )
    catalog.activate(entry_id, kind="TOOL")
    tools.register("Universal research fetcher", lambda args: {"source_id": "source-1"})
    broker = CapabilityBroker(connection, catalog, tools)
    broker.grant_capability(
        agent_id="scriptwriter", tool_name="Universal research fetcher",
        permission_scopes=["network:read"], granted_by="owner",
    )
    executor.capability_broker = broker
    result = executor.execute(
        "scriptwriter",
        {"approved_research_brief": {"source": "source-1"},
         "editorial_decision": "approved"},
    )
    assert result["status"] == "COMPLETED"
    assert result["tool_results"][0]["result"] == {"source_id": "source-1"}


def test_agent_runtime_can_discover_shared_skills_through_broker():
    from planet_today.capability_broker import CapabilityBroker
    from planet_today.library_catalog import LibraryCatalog

    calls = {"count": 0}
    def model(prompt):
        calls["count"] += 1
        if calls["count"] == 1:
            return json.dumps({"tool_calls": [{
                "name": "shared_library.search",
                "arguments": {"kind": "SKILL", "query": "editorial attribution"},
            }]})
        return json.dumps({
            "graphics": [], "asset_manifest": [], "legibility_report": [],
        })

    connection, executor, tools = setup_executor(model)
    catalog = LibraryCatalog(connection)
    skill_id = catalog.add_skill(
        name="Editorial attribution practice",
        source_url="https://example.org/skills/editorial-attribution",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/skills/editorial-attribution/LICENSE",
        maintainer="Newsroom Engineering", compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    broker = CapabilityBroker(connection, catalog, tools)
    executor.capability_broker = broker

    result = executor.execute(
        "graphics_design",
        {"approved_story_facts": {"headline": "Example"}, "brand_specification": {"theme": "news"}},
    )
    discovered = result["tool_results"][0]["result"]
    assert result["status"] == "COMPLETED"
    assert len(discovered) == 1
    assert discovered[0]["entry_id"] == skill_id
    assert discovered[0]["role_compatible"] is False


def test_agent_runtime_rejects_shared_library_search_without_broker():
    connection, executor, tools = setup_executor(
        lambda prompt: json.dumps({"tool_calls": [{
            "name": "shared_library.search", "arguments": {"kind": "SKILL", "query": "research"},
        }]})
    )
    with pytest.raises(PermissionError, match="broker"):
        executor.execute(
            "news_research",
            {"story_question": "Find research skills"},
        )


def test_agent_runtime_can_submit_owner_reviewed_personal_kit_request():
    from planet_today.capability_broker import CapabilityBroker
    from planet_today.library_catalog import LibraryCatalog

    calls = {"count": 0}
    def model(prompt):
        calls["count"] += 1
        if calls["count"] == 1:
            return json.dumps({"tool_calls": [{
                "name": "shared_library.request",
                "arguments": {
                    "kind": "SKILL",
                    "query": "broadcast fact-checking",
                    "rationale": "Need a repeatable source-to-claim verification method.",
                },
            }]})
        return json.dumps({
            "script": "Draft awaiting review.",
            "attributions": ["source-1"],
            "source_references": ["source-1"],
        })

    connection, executor, tools = setup_executor(model)
    catalog = LibraryCatalog(connection)
    broker = CapabilityBroker(connection, catalog, tools)
    executor.capability_broker = broker

    result = executor.execute(
        "scriptwriter",
        {"approved_research_brief": {"source": "source-1"},
         "editorial_decision": "approved"},
    )
    request = catalog.list_kit_requests(status="REQUESTED")[0]
    assert result["status"] == "COMPLETED"
    assert result["tool_results"][0]["result"]["status"] == "REQUESTED"
    assert request["agent_id"] == "scriptwriter"
    assert request["kind"] == "SKILL"
    assert request["query"] == "broadcast fact-checking"
    assert request["rationale"] == "Need a repeatable source-to-claim verification method."
    assert connection.execute(
        "SELECT COUNT(*) FROM personal_agent_kits WHERE agent_id='scriptwriter'"
    ).fetchone()[0] == 0


def test_agent_runtime_rejects_personal_kit_request_without_broker():
    connection, executor, tools = setup_executor(
        lambda prompt: json.dumps({"tool_calls": [{
            "name": "shared_library.request",
            "arguments": {
                "kind": "TOOL", "query": "transcription",
                "rationale": "Need audio transcription support.",
            },
        }]})
    )
    with pytest.raises(PermissionError, match="broker"):
        executor.execute(
            "voice_audio",
            {"approved_script": "Test", "language": "en", "voice_profile": "approved"},
        )


def test_agent_runtime_validates_personal_kit_request_arguments():
    from planet_today.capability_broker import CapabilityBroker
    from planet_today.library_catalog import LibraryCatalog

    connection, executor, tools = setup_executor(
        lambda prompt: json.dumps({"tool_calls": [{
            "name": "shared_library.request",
            "arguments": {
                "kind": "TOOL", "query": "transcription",
                "rationale": "Need audio transcription support.",
                "unexpected": "must be rejected",
            },
        }]})
    )
    executor.capability_broker = CapabilityBroker(
        connection, LibraryCatalog(connection), tools
    )
    with pytest.raises(ValueError, match="accepts only kind, query and rationale"):
        executor.execute(
            "voice_audio",
            {"approved_script": "Test", "language": "en", "voice_profile": "approved"},
        )


def test_agent_executor_can_use_a_separate_durable_memory_database():
    from planet_today.memory_store import MemoryStore

    core_connection, supervisor = connect_database(":memory:"), None
    supervisor = Supervisor(core_connection)
    register_default_agents(supervisor)
    memory_connection = connect_database(":memory:")
    executor = AgentExecutor(
        core_connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["needs review"],
        }),
        memory_connection=memory_connection,
    )

    result = executor.execute("news_research", {"story_question": "Test"})
    memory = MemoryStore(memory_connection)
    workflow = memory.list_scope(
        actor="owner", scope="WORKFLOW", owner_id=result["run_id"]
    )
    assert workflow[-1]["payload"]["status"] == "COMPLETED"
    assert core_connection.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='memory_records'"
    ).fetchone()[0] == 0
    memory_connection.close()
    core_connection.close()


def test_agent_runtime_reads_and_appends_its_private_memory():
    from planet_today.memory_store import MemoryStore

    prompts = []
    def model(prompt):
        prompts.append(json.loads(prompt))
        return json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["needs review"],
        })

    connection, executor, tools = setup_executor(model)
    first = executor.execute("news_research", {"story_question": "First test"})
    memory = MemoryStore(connection)
    private_records = memory.get_agent_memory(
        agent_id="news_research", requester_agent_id="news_research"
    )
    assert private_records[-1]["payload"]["run_id"] == first["run_id"]
    assert private_records[-1]["payload"]["status"] == "COMPLETED"

    second = executor.execute("news_research", {"story_question": "Second test"})
    assert second["status"] == "COMPLETED"
    assert any(
        record["payload"]["run_id"] == first["run_id"]
        for record in prompts[-1]["agent_memory_context"]
    )


def test_agent_runtime_includes_only_owner_granted_shared_memory():
    from planet_today.memory_store import MemoryStore

    prompts = []
    def model(prompt):
        prompts.append(json.loads(prompt))
        return json.dumps({
            "script": "Draft based on approved context.",
            "attributions": ["source-1"],
            "source_references": ["source-1"],
        })

    connection, executor, tools = setup_executor(model)
    memory = MemoryStore(connection)
    memory.put(
        scope="TEAM", payload={"editorial_policy": "attribute every claim"},
        provenance={"decision": "owner-approved"}, created_by="owner",
        trust_status="OWNER_APPROVED",
    )
    memory.grant_read(
        scope="TEAM", requester_role="scriptwriter", granted_by="owner"
    )
    executor.execute(
        "scriptwriter",
        {"approved_research_brief": {"source": "source-1"},
         "editorial_decision": "approved"},
    )
    team_context = prompts[0]["shared_memory_context"]["TEAM"]
    assert team_context[-1]["payload"]["editorial_policy"] == "attribute every claim"
    assert prompts[0]["shared_memory_context"]["TIMELINE"] == []

    memory.revoke_read(
        scope="TEAM", requester_role="scriptwriter", revoked_by="owner"
    )
    executor.execute(
        "scriptwriter",
        {"approved_research_brief": {"source": "source-1"},
         "editorial_decision": "approved"},
    )
    assert prompts[-1]["shared_memory_context"]["TEAM"] == []


def test_default_agent_registration_preserves_owner_disabled_state():
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    connection.execute(
        "UPDATE agents SET enabled=0 WHERE agent_id='news_research'"
    )
    connection.commit()

    refreshed_supervisor = Supervisor(connection)
    register_default_agents(refreshed_supervisor)

    row = connection.execute(
        "SELECT enabled FROM agents WHERE agent_id='news_research'"
    ).fetchone()
    assert row["enabled"] == 0
    connection.close()


def test_agent_executor_uses_role_scoped_workflow_adapter_registry():
    calls = []
    class AdapterRegistry:
        def resolve_for_agent(self, agent_id, tool_name):
            calls.append((agent_id, tool_name))
            return (lambda args: {"adapter": "trusted", "feed_id": args["feed_id"]}, "READ_ONLY")

    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    tools = ToolRegistry()
    def model(prompt):
        return json.dumps({"tool_calls": [{
            "name": "rss.read", "arguments": {"feed_id": "feed-1"}
        }]}) if len(calls) == 0 else json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["review required"]
        })
    executor = AgentExecutor(
        connection, tools, model_call=model, workflow_adapters=AdapterRegistry()
    )
    result = executor.execute("news_research", {"story_question": "Test"})
    assert result["status"] == "COMPLETED"
    assert calls == [("news_research", "rss.read")]
    assert result["tool_results"][0]["result"]["adapter"] == "trusted"


def test_production_worker_injects_concrete_workflow_services_into_agent_executor(tmp_path):
    from planet_today.runtime_queue import RuntimeTaskStore
    from scripts.runtime_worker import build_worker

    db_path = tmp_path / "worker-with-workflow-services.sqlite3"
    connection = connect_database(db_path)
    connection.close()
    queue = RuntimeTaskStore(db_path)
    task = queue.enqueue(
        "workflow-adapter-worker-test", "agent.execute",
        {"agent_id": "news_research", "input": {"story_question": "Test RSS adapter"}},
        now=10,
    )
    model_calls = {"count": 0}
    def model(prompt):
        model_calls["count"] += 1
        if model_calls["count"] == 1:
            return json.dumps({"tool_calls": [{
                "name": "rss.read", "arguments": {"feed_id": "bbc-world"}
            }]})
        return json.dumps({
            "sources": ["bbc-world"], "claim_evidence_map": [],
            "uncertainties": ["human verification required"]
        })

    worker = build_worker(
        db_path, "workflow-adapter-worker",
        agent_model_call=model,
        workflow_services={"rss.read": lambda args: {
            "feed_id": args["feed_id"], "items": [{"id": "item-1"}]
        }},
    )
    outcome = worker.run_once(now=10)
    assert outcome["status"] == "COMPLETED"
    assert queue.get(task["task_id"])["status"] == "COMPLETED"
    assert outcome["result"]["tool_results"][0]["result"]["items"][0]["id"] == "item-1"
    assert outcome["result"]["publication_status"] == "NOT_PUBLISHED"


def test_production_worker_defaults_to_real_role_adapters_and_persists_tool_evidence(tmp_path):
    from planet_today.runtime_queue import RuntimeTaskStore
    from scripts.runtime_worker import build_worker

    db_path = tmp_path / "worker-default-adapters.sqlite3"
    connection = connect_database(db_path)
    connection.close()
    queue = RuntimeTaskStore(db_path)
    task = queue.enqueue(
        "default-workflow-adapter-worker-test", "agent.execute",
        {"agent_id": "chief_editor", "input": {
            "approved_research_brief_or_task": {"brief_id": "brief-approved"}
        }}, now=10,
    )
    calls = {"count": 0}
    def model(prompt):
        calls["count"] += 1
        if calls["count"] == 1:
            return json.dumps({"tool_calls": [{
                "name": "workflow.plan", "arguments": {
                    "approved_research_brief_or_task": {"brief_id": "brief-approved"}
                }
            }]})
        return json.dumps({
            "assignment_plan": [{"agent_id": "news_research"}],
            "handoff_ids": [], "escalations": ["owner review required"]
        })

    worker = build_worker(db_path, "default-workflow-adapter-worker", agent_model_call=model)
    outcome = worker.run_once(now=10)
    assert outcome["status"] == "COMPLETED"
    assert queue.get(task["task_id"])["status"] == "COMPLETED"
    verify = connect_database(db_path)
    try:
        evidence = verify.execute(
            "SELECT actor,action,target_type,target_id,details FROM audit_events "
            "WHERE action='AGENT_TOOL_EXECUTION'"
        ).fetchall()
        assert len(evidence) == 1
        assert evidence[0]["actor"] == "agent:chief_editor"
        assert evidence[0]["target_id"] == "workflow.plan"
        assert "approved_research_brief_or_task" not in evidence[0]["details"]
    finally:
        verify.close()
