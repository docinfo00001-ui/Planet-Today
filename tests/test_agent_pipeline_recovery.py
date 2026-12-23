import json

from planet_today.agent_catalog import register_default_agents
from planet_today.agent_orchestrator import AgentOrchestrator
from planet_today.agent_runtime import AgentExecutor, ToolRegistry
from planet_today.database import connect_database
from planet_today.supervisor import Supervisor


def _outputs():
    return {
        "news_research": {"sources": ["source-1"], "claim_evidence_map": [], "uncertainties": []},
        "scriptwriter": {"script": "Draft", "attributions": [], "source_references": []},
    }


def _open(path, calls):
    connection = connect_database(path)
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    outputs = _outputs()

    def model_call(prompt):
        request = json.loads(prompt)
        calls.append(request["agent_id"])
        return json.dumps(outputs[request["agent_id"]])

    executor = AgentExecutor(connection, ToolRegistry(), model_call=model_call)
    return connection, AgentOrchestrator(supervisor, executor)


def test_pipeline_resumes_from_durable_checkpoint_after_database_reopen(tmp_path):
    path = str(tmp_path / "pipeline.sqlite3")
    calls = []
    connection, orchestrator = _open(path, calls)
    steps = [
        {"agent_id": "news_research", "input": {"story_question": "What happened?"}},
        {"agent_id": "scriptwriter", "input": {"editorial_decision": "approved"},
         "input_from_previous": {"approved_research_brief": "sources"}},
    ]

    paused = orchestrator.run_pipeline(
        title="Restart recovery", steps=steps, task_id="restart-recovery", max_steps=1
    )
    assert paused["status"] == "PAUSED"
    assert paused["completed_step_count"] == 1
    assert calls == ["news_research"]
    connection.close()

    # A new connection and fresh in-process services simulate a process restart.
    connection, resumed = _open(path, calls)
    result = resumed.resume_pipeline("restart-recovery")
    assert result["status"] == "REVIEW_REQUIRED"
    assert [step["agent_id"] for step in result["steps"]] == ["news_research", "scriptwriter"]
    assert calls == ["news_research", "scriptwriter"]
    assert result["publication_permitted"] is False
    assert resumed.supervisor.get_task_status("restart-recovery") == "REVIEW_REQUIRED"
    connection.close()


def test_resume_rejects_a_changed_pipeline_definition(tmp_path):
    path = str(tmp_path / "changed.sqlite3")
    calls = []
    connection, orchestrator = _open(path, calls)
    steps = [{"agent_id": "news_research", "input": {"story_question": "Question"}}]
    orchestrator.run_pipeline(title="Immutable pipeline", steps=steps,
                              task_id="immutable-pipeline", max_steps=0)
    connection.close()

    connection, resumed = _open(path, calls)
    # Resume uses the persisted manifest; callers cannot replace it.
    with __import__("pytest").raises(ValueError, match="persisted pipeline"):
        resumed.resume_pipeline("immutable-pipeline", steps=[
            {"agent_id": "scriptwriter", "input": {"editorial_decision": "approved",
             "approved_research_brief": {"sources": []}}}
        ])
    connection.close()



def _crash_mid_agent_process(database_path):
    import os

    connection = connect_database(database_path)
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)

    def terminate_process(prompt):
        os._exit(86)

    executor = AgentExecutor(connection, ToolRegistry(), model_call=terminate_process)
    orchestrator = AgentOrchestrator(supervisor, executor)
    orchestrator.run_pipeline(
        title="Real process crash", task_id="process-crash",
        steps=[{"agent_id": "news_research", "input": {"story_question": "What happened?"}}],
    )


def test_real_process_crash_blocks_unsafe_replay_after_database_reopen(tmp_path):
    import multiprocessing

    path = str(tmp_path / "real-process-crash.sqlite3")
    context = multiprocessing.get_context("spawn")
    process = context.Process(target=_crash_mid_agent_process, args=(path,))
    process.start()
    process.join(timeout=30)
    if process.is_alive():
        process.terminate()
        process.join(timeout=5)
        raise AssertionError("Crash simulation child did not terminate within 30 seconds")

    assert process.exitcode == 86

    # The child exited abruptly without closing SQLite or running exception cleanup.
    calls = []
    connection, recovered = _open(path, calls)
    import pytest
    with pytest.raises(RuntimeError, match="uncertain in-flight step"):
        recovered.resume_pipeline("process-crash")
    assert recovered.supervisor.get_task_status("process-crash") == "RUNNING"
    assert calls == []
    connection.close()
