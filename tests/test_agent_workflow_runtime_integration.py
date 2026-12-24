import json

from planet_today.agent_catalog import ROLE_CONTRACTS
from planet_today.database import connect_database, initialize_database
from planet_today.runtime_task_store import RuntimeTaskStore
from scripts.runtime_worker import build_worker


ROLE_TOOL = {
    "chief_editor": "workflow.plan",
    "news_research": "rss.read",
    "scriptwriter": "script.generate",
    "language_editor": "parity.compare",
    "voice_audio": "tts.generate",
    "video_editor": "ffmpeg.assemble",
    "graphics_design": "graphics.render",
    "subtitle_accessibility": "subtitle.generate",
    "quality_assurance": "qc.run",
    "publishing_analytics": "youtube.metadata.validate",
}


def test_worker_executes_role_scoped_adapters_and_persists_payload_free_evidence(tmp_path):
    database = tmp_path / "agent-adapter-integration.sqlite3"
    connection = connect_database(database)
    initialize_database(connection)
    connection.close()

    called = []
    services = {
        tool: (lambda payload, _tool=tool: (called.append(_tool) or {"handled": _tool}))
        for tool in ROLE_TOOL.values()
    }

    def model_call(prompt):
        context = json.loads(prompt)
        agent_id = context["agent_id"]
        contract = context["role_contract"]
        if "tool_results" not in context:
            tool = ROLE_TOOL[agent_id]
            return json.dumps({"tool_calls": [{"name": tool, "arguments": {"probe": agent_id}}]})
        return json.dumps({field: [] for field in contract["output_schema"]["required"]})

    worker = build_worker(
        database, "adapter-integration-worker",
        agent_model_call=model_call,
        workflow_services=services,
    )
    store = RuntimeTaskStore(database)
    task_ids = {}
    for index, (agent_id, contract) in enumerate(ROLE_CONTRACTS.items()):
        required = contract["input_schema"].get("required", [])
        payload = {field: {"fixture": "safe"} for field in required}
        task = store.enqueue(
            f"adapter-integration:{agent_id}", "agent.execute",
            {"agent_id": agent_id, "input": payload}, now=100 + index,
        )
        task_ids[agent_id] = task["task_id"]

    outcomes = [worker.run_once(now=100 + index) for index in range(len(task_ids))]
    assert all(item["status"] == "COMPLETED" for item in outcomes)
    assert set(called) == set(ROLE_TOOL.values())
    assert all(store.get(task_id)["status"] == "COMPLETED" for task_id in task_ids.values())

    audit = connect_database(database)
    rows = audit.execute(
        "SELECT actor,action,target_type,target_id,details FROM audit_events "
        "WHERE action='AGENT_TOOL_EXECUTION'"
    ).fetchall()
    audit.close()
    assert len(rows) == len(ROLE_TOOL)
    recorded = {row["target_id"] for row in rows}
    assert recorded == set(ROLE_TOOL.values())
    for row in rows:
        details = json.loads(row["details"])
        assert details["status"] == "COMPLETED"
        assert "payload" not in details
        assert "arguments" not in details
        assert row["actor"].startswith("agent:")
