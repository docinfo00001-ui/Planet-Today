import sqlite3

from planet_today.database import initialize_database
from planet_today.runtime_queue import RuntimeTaskStore
from scripts.runtime_worker import enqueue_reviewed_feed_tasks, enqueue_selected_brief_draft_tasks


def _database(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    initialize_database(db)
    db.execute(
        "INSERT INTO feed_registry (feed_id,publisher,feed_url,status,active) VALUES (?,?,?,?,?)",
        ("approved-1", "Trusted News", "https://example.org/rss", "REVIEWED", 1),
    )
    db.execute(
        "INSERT INTO feed_registry (feed_id,publisher,feed_url,status,active) VALUES (?,?,?,?,?)",
        ("unreviewed-1", "Unreviewed", "https://example.net/rss", "UNREVIEWED", 1),
    )
    db.execute(
        "INSERT INTO feed_registry (feed_id,publisher,feed_url,status,active) VALUES (?,?,?,?,?)",
        ("disabled-1", "Disabled", "https://example.com/rss", "REVIEWED", 0),
    )
    db.commit()
    return db


def test_scheduler_enqueues_only_active_human_reviewed_feeds(tmp_path):
    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)

    results = enqueue_reviewed_feed_tasks(db, store, now=1800, interval_seconds=900)

    assert len(results) == 1
    assert results[0]["created"] is True
    task = store.get(results[0]["task_id"])
    assert task["task_type"] == "collect_reviewed_feed"
    assert task["payload"] == {"feed_id": "approved-1"}


def test_scheduler_is_idempotent_within_collection_interval(tmp_path):
    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)

    first = enqueue_reviewed_feed_tasks(db, store, now=1801, interval_seconds=900)
    again = enqueue_reviewed_feed_tasks(db, store, now=1899, interval_seconds=900)

    assert first[0]["task_id"] == again[0]["task_id"]
    assert first[0]["created"] is True
    assert again[0]["created"] is False


def test_scheduler_creates_new_collection_slot_after_interval(tmp_path):
    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)

    first = enqueue_reviewed_feed_tasks(db, store, now=1800, interval_seconds=900)
    later = enqueue_reviewed_feed_tasks(db, store, now=2700, interval_seconds=900)

    assert first[0]["task_id"] != later[0]["task_id"]


def test_worker_collects_only_a_feed_that_is_still_reviewed_and_active(tmp_path, monkeypatch):
    import scripts.runtime_worker as runtime_worker

    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)
    task = store.enqueue(
        "manual:approved-1", "collect_reviewed_feed", {"feed_id": "approved-1"}, now=10
    )
    called = []
    monkeypatch.setattr(
        runtime_worker,
        "run_live_research_cycle",
        lambda connection, feed_id, actor: (
            called.append((feed_id, actor)) or {
                "parsed_items": 2, "inserted_sources": 2, "brief_count": 1
            }
        ),
    )

    worker = runtime_worker.build_worker(path, "test-worker")
    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert called == [("approved-1", "planet-today-runtime-worker")]
    assert store.get(task["task_id"])["status"] == "COMPLETED"
    assert result["result"]["human_review_required"] is True
    assert result["result"]["publication_status"] == "NOT_PUBLISHED"
    db.close()


def test_worker_skips_feed_if_it_was_restricted_after_enqueue(tmp_path, monkeypatch):
    import scripts.runtime_worker as runtime_worker

    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)
    task = store.enqueue(
        "manual:revoked-1", "collect_reviewed_feed", {"feed_id": "approved-1"}, now=10
    )
    db.execute("UPDATE feed_registry SET active=0,status='RESTRICTED' WHERE feed_id='approved-1'")
    db.commit()
    monkeypatch.setattr(
        runtime_worker, "run_live_research_cycle",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not fetch restricted feed")),
    )

    worker = runtime_worker.build_worker(path, "test-worker")
    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"]["status"] == "SKIPPED"
    assert store.get(task["task_id"])["status"] == "COMPLETED"
    db.close()


def _add_selected_brief(connection, *, fact_checked=True):
    import json
    from planet_today.editorial_selection import record_editorial_decision
    from planet_today.fact_checking import create_claim, evaluate_claim
    from planet_today.research_subsystem import review_research_brief
    from planet_today.source_registry import add_claim_evidence, review_claim_evidence

    brief = {"stories": [{
        "story_id": "story-1", "title": "Verified source report",
        "summary": "A public institution issued a statement.",
        "sources": [
            {"source_id": "script-source-1", "publisher": "Publisher A",
             "url": "https://publisher-1.example/story"},
            {"source_id": "script-source-2", "publisher": "Publisher B",
             "url": "https://publisher-2.example/story"},
        ],
    }]}
    connection.execute("INSERT INTO stories (story_id,title) VALUES ('story-1','Verified source report')")
    for index, publisher in enumerate(("Publisher A", "Publisher B"), start=1):
        connection.execute(
            "INSERT INTO sources (source_id,story_id,url,publisher) VALUES (?,?,?,?)",
            (f"script-source-{index}", "story-1", f"https://publisher-{index}.example/story", publisher),
        )
    connection.execute(
        "INSERT INTO research_briefs (brief_id,candidate_title,payload_json) VALUES (?,?,?)",
        ("brief-script-1", "Verified source report", json.dumps(brief)),
    )
    connection.commit()
    review_research_brief(connection, "brief-script-1", "APPROVED", "editor", "Reviewed")
    if fact_checked:
        create_claim(connection, "script-claim-1", "story-1", "A public institution issued a statement.")
        for index in (1, 2):
            evidence_id = add_claim_evidence(
                connection, "script-claim-1", f"script-source-{index}",
                f"Publisher {index} confirms the statement."
            )
            review_claim_evidence(connection, evidence_id, "SUPPORTS", "editor")
        evaluate_claim(connection, "script-claim-1", "editor")
    return record_editorial_decision(
        connection, "brief-script-1", "SELECTED", "editor", 5, "Selected for bilingual draft"
    )


def test_script_scheduler_requires_configured_llm_and_selected_approved_brief(tmp_path, monkeypatch):
    path = tmp_path / "script-worker.sqlite3"
    db = _database(path)
    decision_id = _add_selected_brief(db)
    store = RuntimeTaskStore(path)

    monkeypatch.delenv("PLANET_TODAY_LLM_API_KEY", raising=False)
    assert enqueue_selected_brief_draft_tasks(db, store, now=1800) == []

    monkeypatch.setenv("PLANET_TODAY_LLM_API_KEY", "test-key")
    results = enqueue_selected_brief_draft_tasks(db, store, now=1800)

    assert len(results) == 1
    task = store.get(results[0]["task_id"])
    assert task["task_type"] == "draft_selected_brief"
    assert task["payload"] == {"brief_id": "brief-script-1", "decision_id": decision_id}


def test_worker_generates_unapproved_bilingual_script_draft_after_selection(tmp_path, monkeypatch):
    import json
    import scripts.runtime_worker as runtime_worker

    path = tmp_path / "script-worker.sqlite3"
    db = _database(path)
    decision_id = _add_selected_brief(db)
    store = RuntimeTaskStore(path)
    store.enqueue(
        f"ai-draft:brief-script-1:{decision_id}",
        "draft_selected_brief",
        {"brief_id": "brief-script-1", "decision_id": decision_id},
        now=10,
    )
    monkeypatch.setenv("PLANET_TODAY_LLM_API_KEY", "test-key")

    prompts = []
    def fake_model(prompt):
        prompts.append(prompt)
        if "research analyst" in prompt.lower():
            return json.dumps({
                "summary": "A public institution issued a statement.",
                "key_points": [{"point": "Statement issued", "source_ids": ["script-source-1", "script-source-2"]}],
                "disagreements": [], "unknowns": [], "follow_up_questions": [],
                "confidence": "LOW", "editorial_warning": "Human review required",
            })
        return json.dumps({
            "en": {"headline": "Institution issues statement",
                   "narration": "A public institution issued a statement.",
                   "source_ids": ["script-source-1", "script-source-2"]},
            "bn": {"headline": "প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে",
                   "narration": "একটি প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে।",
                   "source_ids": ["script-source-1", "script-source-2"]},
        })

    monkeypatch.setattr(runtime_worker, "call_configured_model", fake_model)
    worker = runtime_worker.build_worker(path, "script-worker")
    result = worker.run_once(now=10)

    draft = db.execute(
        "SELECT status,script_json,analysis_json FROM ai_script_drafts WHERE brief_id='brief-script-1'"
    ).fetchone()
    script = json.loads(draft["script_json"])
    saved_analysis = json.loads(draft["analysis_json"])

    assert result["status"] == "COMPLETED"
    assert draft["status"] == "DRAFT_REVIEW_REQUIRED"
    assert set(script["languages"]) == {"en", "bn"}
    assert script["human_review_required"] is True
    assert script["publication_status"] == "NOT_PUBLISHED"
    assert "parity_review" not in script
    assert len(prompts) == 2  # Research analysis + script generation; no extra LLM call.
    assert any("private_agent_memory" in prompt for prompt in prompts)
    from planet_today.memory_store import MemoryStore
    writer_memory = MemoryStore(db).get_agent_memory(
        agent_id="scriptwriter", requester_agent_id="scriptwriter"
    )
    assert any(record["payload"].get("event") == "AGENT_EXECUTION_COMPLETED"
               for record in writer_memory)
    assert "private_agent_memory" not in saved_analysis
    assert "shared_memory_context" not in saved_analysis
    assert saved_analysis["agent_run_id"]


def test_script_scheduler_blocks_briefs_without_supported_fact_checks(tmp_path, monkeypatch):
    path = tmp_path / "unverified-script.sqlite3"
    db = _database(path)
    _add_selected_brief(db, fact_checked=False)
    store = RuntimeTaskStore(path)
    monkeypatch.setenv("PLANET_TODAY_LLM_API_KEY", "test-key")

    assert enqueue_selected_brief_draft_tasks(db, store, now=1800) == []


def test_worker_rechecks_fact_check_evidence_before_drafting(tmp_path, monkeypatch):
    import scripts.runtime_worker as runtime_worker

    path = tmp_path / "fact-check-recheck.sqlite3"
    db = _database(path)
    decision_id = _add_selected_brief(db, fact_checked=True)
    store = RuntimeTaskStore(path)
    store.enqueue(
        f"ai-draft:brief-script-1:{decision_id}",
        "draft_selected_brief",
        {"brief_id": "brief-script-1", "decision_id": decision_id},
        now=10,
    )
    db.execute("UPDATE claim_evidence SET assessment='CONTEXT' WHERE claim_id='script-claim-1'")
    db.execute("UPDATE claims SET verification_status='UNVERIFIED' WHERE claim_id='script-claim-1'")
    db.commit()
    monkeypatch.setenv("PLANET_TODAY_LLM_API_KEY", "test-key")
    monkeypatch.setattr(
        runtime_worker, "call_configured_model",
        lambda prompt: (_ for _ in ()).throw(AssertionError("LLM must not run without supported facts")),
    )

    result = runtime_worker.build_worker(path, "fact-check-worker").run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"]["status"] == "SKIPPED"
    assert "fact-check evidence" in result["result"]["reason"].lower()


def _add_approved_production_draft(connection):
    import json
    _add_selected_brief(connection)
    script = {
        "languages": {"en": {"headline": "English", "narration": "English narration", "source_ids": ["script-source-1"]},
                      "bn": {"headline": "বাংলা", "narration": "বাংলা narration", "source_ids": ["script-source-1"]}},
        "parity_review": {"status": "PASS", "reviewer": "editor"},
        "human_review_required": True,
        "publication_status": "NOT_PUBLISHED",
    }
    connection.execute(
        """INSERT INTO ai_script_drafts
           (draft_id,brief_id,writer,analysis_json,script_json,status)
           VALUES ('approved-production-1','brief-script-1','editor','{}',?,'APPROVED_FOR_PRODUCTION')""",
        (json.dumps(script, ensure_ascii=False),),
    )
    connection.commit()
    return "approved-production-1"


def test_production_scheduler_enqueues_only_approved_parity_reviewed_scripts(tmp_path):
    from scripts.runtime_worker import enqueue_approved_production_tasks

    path = tmp_path / "production-worker.sqlite3"
    db = _database(path)
    draft_id = _add_approved_production_draft(db)
    store = RuntimeTaskStore(path)

    first = enqueue_approved_production_tasks(db, store, now=100)
    again = enqueue_approved_production_tasks(db, store, now=101)

    assert len(first) == 1
    assert first[0]["created"] is True
    assert again[0]["created"] is False
    task = store.get(first[0]["task_id"])
    assert task["task_type"] == "produce_approved_script"
    assert task["payload"] == {"draft_id": draft_id}


def test_production_worker_rechecks_approval_and_never_publishes(tmp_path, monkeypatch):
    import scripts.runtime_worker as runtime_worker

    path = tmp_path / "production-worker-recheck.sqlite3"
    db = _database(path)
    draft_id = _add_approved_production_draft(db)
    store = RuntimeTaskStore(path)
    store.enqueue("production:approved-production-1", "produce_approved_script",
                  {"draft_id": draft_id}, now=10)
    called = []
    monkeypatch.setattr(
        runtime_worker, "run_approved_newsroom_workflow",
        lambda connection, selected_draft_id, output_dir: (
            called.append(selected_draft_id) or {
                "draft_id": selected_draft_id, "status": "REVIEW_REQUIRED",
                "publication_status": "NOT_PUBLISHED", "owner_approval_required": True,
            }
        ),
    )

    db.execute("UPDATE ai_script_drafts SET status='REJECTED' WHERE draft_id=?", (draft_id,))
    db.commit()
    result = runtime_worker.build_worker(path, "production-worker").run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"]["status"] == "SKIPPED"
    assert called == []



def test_production_scheduler_can_target_only_the_selected_draft(tmp_path):
    import json
    from scripts.runtime_worker import enqueue_approved_production_tasks

    path = tmp_path / "selected-production-worker.sqlite3"
    db = _database(path)
    selected_draft_id = _add_approved_production_draft(db)
    selected_row = db.execute(
        "SELECT brief_id, writer, analysis_json, script_json FROM ai_script_drafts WHERE draft_id=?",
        (selected_draft_id,),
    ).fetchone()
    db.execute(
        """INSERT INTO ai_script_drafts
           (draft_id,brief_id,writer,analysis_json,script_json,status)
           VALUES ('other-approved-draft',?,?,?,?,'APPROVED_FOR_PRODUCTION')""",
        tuple(selected_row),
    )
    db.commit()
    store = RuntimeTaskStore(path)

    queued = enqueue_approved_production_tasks(
        db, store, now=200, draft_id=selected_draft_id
    )

    assert len(queued) == 1
    task = store.get(queued[0]["task_id"])
    assert task["payload"] == {"draft_id": selected_draft_id}
    assert store.health(now=200)["task_counts"]["PENDING"] == 1


def test_production_retry_creates_new_attempt_only_after_blocked_completion(tmp_path):
    import pytest
    from scripts.runtime_worker import enqueue_approved_production_tasks

    path = tmp_path / "production-retry.sqlite3"
    db = _database(path)
    draft_id = _add_approved_production_draft(db)
    store = RuntimeTaskStore(path)

    first = enqueue_approved_production_tasks(db, store, now=100, draft_id=draft_id)
    store.claim_next("worker", now=100)
    store.complete(
        first[0]["task_id"], "worker", now=101,
        result={"status": "BLOCKED_AUDIO", "publication_status": "NOT_PUBLISHED"},
    )

    retry = enqueue_approved_production_tasks(
        db, store, now=200, draft_id=draft_id,
        retry=True, previous_task_id=first[0]["task_id"],
    )

    assert len(retry) == 1
    assert retry[0]["created"] is True
    assert retry[0]["task_id"] != first[0]["task_id"]
    assert store.get(retry[0]["task_id"])["status"] == "PENDING"


def test_production_retry_rejects_a_task_that_is_still_running(tmp_path):
    import pytest
    from scripts.runtime_worker import enqueue_approved_production_tasks

    path = tmp_path / "production-retry-running.sqlite3"
    db = _database(path)
    draft_id = _add_approved_production_draft(db)
    store = RuntimeTaskStore(path)

    first = enqueue_approved_production_tasks(db, store, now=100, draft_id=draft_id)
    store.claim_next("worker", now=100)

    with pytest.raises(ValueError, match="terminal production task"):
        enqueue_approved_production_tasks(
            db, store, now=200, draft_id=draft_id,
            retry=True, previous_task_id=first[0]["task_id"],
        )


def test_multiple_blocked_retries_in_same_second_create_distinct_attempts(tmp_path):
    from scripts.runtime_worker import enqueue_approved_production_tasks

    path = tmp_path / "production-retry-collision.sqlite3"
    db = _database(path)
    draft_id = _add_approved_production_draft(db)
    store = RuntimeTaskStore(path)

    first = enqueue_approved_production_tasks(db, store, now=100, draft_id=draft_id)
    store.claim_next("worker", now=100)
    store.complete(first[0]["task_id"], "worker", now=101,
                   result={"status": "BLOCKED_AUDIO"})
    second = enqueue_approved_production_tasks(
        db, store, now=200, draft_id=draft_id, retry=True,
        previous_task_id=first[0]["task_id"],
    )
    store.claim_next("worker", now=200)
    store.complete(second[0]["task_id"], "worker", now=201,
                   result={"status": "BLOCKED_AUDIO"})
    third = enqueue_approved_production_tasks(
        db, store, now=200, draft_id=draft_id, retry=True,
        previous_task_id=second[0]["task_id"],
    )

    assert third[0]["created"] is True
    assert third[0]["task_id"] not in {first[0]["task_id"], second[0]["task_id"]}


def test_production_worker_builder_accepts_extensions_without_replacing_builtin_gates(tmp_path):
    import pytest
    from planet_today.runtime_task_registry import RuntimeTaskHandlerRegistry
    from scripts.runtime_worker import build_worker

    database_path = tmp_path / "production-worker-extensions.sqlite3"
    store = RuntimeTaskStore(database_path)
    task = store.enqueue(
        "runtime-extension:1", "custom_runtime_task", {"value": 9}, now=10
    )
    registry = RuntimeTaskHandlerRegistry()
    registry.register(
        "custom_runtime_task",
        lambda payload: {"status": "EXTENSION_COMPLETED", "value": payload["value"] + 1},
    )

    worker = build_worker(database_path, "production-worker", extension_registry=registry)
    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"] == {"status": "EXTENSION_COMPLETED", "value": 10}
    assert store.get(task["task_id"])["status"] == "COMPLETED"

    protected = RuntimeTaskHandlerRegistry()
    protected.register("collect_reviewed_feed", lambda payload: {"bypass": True})
    with pytest.raises(ValueError, match="already registered"):
        build_worker(database_path, "unsafe-worker", extension_registry=protected)


def test_production_worker_adapts_p1_agent_extension_into_a_runtime_task(tmp_path):
    from planet_today.extension_contracts import ExtensionKind, ExtensionManifest
    from planet_today.extension_registry import ExtensionRegistry
    from scripts.runtime_worker import build_worker

    class EchoAgent:
        manifest = ExtensionManifest(
            extension_id="echo-agent", name="Echo agent",
            kind=ExtensionKind.AGENT, version="1.0.0",
        )

        def execute(self, task, config):
            return {"status": "AGENT_COMPLETED", "value": task["value"] * 3}

    extensions = ExtensionRegistry()
    extensions.register(EchoAgent())
    store = RuntimeTaskStore(tmp_path / "p1-agent-extension.sqlite3")
    task = store.enqueue(
        "agent:echo:1", "extension.agent.echo-agent", {"value": 4}, now=10
    )

    result = build_worker(
        tmp_path / "p1-agent-extension.sqlite3", "p1-agent-worker",
        extension_registry=extensions,
    ).run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"] == {"status": "AGENT_COMPLETED", "value": 12}
    assert store.get(task["task_id"])["status"] == "COMPLETED"


def test_production_worker_adapts_p1_workflow_stage_extension_into_a_runtime_task(tmp_path):
    from planet_today.extension_contracts import ExtensionKind, ExtensionManifest
    from planet_today.extension_registry import ExtensionRegistry
    from scripts.runtime_worker import build_worker

    class Stage:
        manifest = ExtensionManifest(
            extension_id="visual-stage", name="Visual stage",
            kind=ExtensionKind.WORKFLOW_STAGE, version="1.0.0",
        )

        def run(self, context, config):
            return {"status": "STAGE_COMPLETED", "asset_count": context["asset_count"]}

    extensions = ExtensionRegistry()
    extensions.register(Stage())
    store = RuntimeTaskStore(tmp_path / "p1-stage-extension.sqlite3")
    task = store.enqueue(
        "stage:visual:1", "extension.stage.visual-stage", {"asset_count": 3}, now=10
    )

    result = build_worker(
        tmp_path / "p1-stage-extension.sqlite3", "p1-stage-worker",
        extension_registry=extensions,
    ).run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"] == {"status": "STAGE_COMPLETED", "asset_count": 3}
    assert store.get(task["task_id"])["status"] == "COMPLETED"


def test_production_worker_executes_canonical_agent_with_persistent_private_memory(tmp_path):
    import json
    from planet_today.memory_store import MemoryStore
    from planet_today.database import connect_database
    from scripts.runtime_worker import build_worker

    path = tmp_path / "memory-aware-production-worker.sqlite3"
    db = _database(path)
    db.close()
    store = RuntimeTaskStore(path)
    observed_memory = []

    def model_call(prompt):
        context = json.loads(prompt)
        observed_memory.append(context["agent_memory_context"])
        return json.dumps({
            "sources": ["source-verified"],
            "claim_evidence_map": [{"claim": "claim-1", "source": "source-verified"}],
            "uncertainties": ["requires editorial review"],
        })

    first = store.enqueue(
        "agent-execution:news-research:1", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "What happened in the verified report?"}},
        now=10,
    )
    worker = build_worker(path, "memory-aware-worker", agent_model_call=model_call)
    first_result = worker.run_once(now=10)

    second = store.enqueue(
        "agent-execution:news-research:2", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "What changed in the follow-up report?"}},
        now=20,
    )
    second_result = worker.run_once(now=20)

    assert first_result["status"] == second_result["status"] == "COMPLETED"
    assert first_result["result"]["agent_id"] == "news_research"
    assert first_result["result"]["publication_status"] == "NOT_PUBLISHED"
    assert first_result["result"]["owner_approval_required"] is True
    assert store.get(first["task_id"])["status"] == "COMPLETED"
    assert store.get(second["task_id"])["status"] == "COMPLETED"
    assert observed_memory[0] == []
    assert any(item["payload"].get("event") == "AGENT_EXECUTION_COMPLETED"
               for item in observed_memory[1])
    db = connect_database(path)
    try:
        private_records = MemoryStore(db).get_agent_memory(
            agent_id="news_research", requester_agent_id="news_research"
        )
        assert len(private_records) >= 2
        assert all(item["namespace"] == "agent:news_research" for item in private_records)
    finally:
        db.close()


def test_production_worker_agent_task_fails_closed_for_unknown_agents(tmp_path):
    import pytest
    from scripts.runtime_worker import build_worker

    path = tmp_path / "agent-worker-unknown.sqlite3"
    db = _database(path)
    db.close()
    store = RuntimeTaskStore(path)
    task = store.enqueue(
        "agent-execution:unknown:1", "agent.execute",
        {"agent_id": "unknown_agent",
         "input": {"story_question": "Do not run this"}},
        now=10,
    )
    worker = build_worker(
        path, "unknown-agent-worker",
        agent_model_call=lambda prompt: pytest.fail("unknown agent reached the model"),
    )
    result = worker.run_once(now=10)

    assert result["status"] == "RETRY"
    assert "No persisted execution contract" in result["error"]
    assert store.get(task["task_id"])["status"] == "RETRY"


def test_production_worker_uses_configured_separate_durable_memory_database(tmp_path, monkeypatch):
    import json
    from planet_today.database import connect_database
    from planet_today.memory_store import MemoryStore
    from scripts.runtime_worker import build_worker

    newsroom_path = tmp_path / "newsroom.sqlite3"
    db = _database(newsroom_path)
    db.close()
    memory_path = tmp_path / "shared-memory.sqlite3"
    monkeypatch.setenv("PLANET_TODAY_MEMORY_DATABASE_URL", str(memory_path))
    store = RuntimeTaskStore(newsroom_path)
    task = store.enqueue(
        "agent-execution:separate-memory:1", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "Test separate durable memory storage"}},
        now=10,
    )
    worker = build_worker(
        newsroom_path, "separate-memory-worker",
        agent_model_call=lambda prompt: json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["human review required"],
        }),
    )

    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert store.get(task["task_id"])["status"] == "COMPLETED"
    newsroom_db = connect_database(newsroom_path)
    memory_db = connect_database(memory_path)
    try:
        newsroom_memory_table = newsroom_db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_records'"
        ).fetchone()
        assert newsroom_memory_table is None
        records = MemoryStore(memory_db).get_agent_memory(
            agent_id="news_research", requester_agent_id="news_research"
        )
        assert any(record["payload"].get("event") == "AGENT_EXECUTION_COMPLETED"
                   for record in records)
    finally:
        newsroom_db.close()
        memory_db.close()


def test_production_worker_rejects_ephemeral_configured_memory_database(tmp_path, monkeypatch):
    import json
    from scripts.runtime_worker import build_worker

    path = tmp_path / "ephemeral-memory-worker.sqlite3"
    db = _database(path)
    db.close()
    store = RuntimeTaskStore(path)
    task = store.enqueue(
        "agent-execution:ephemeral-memory:1", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "This must not execute"}},
        now=10,
    )
    monkeypatch.setenv("PLANET_TODAY_MEMORY_DATABASE_URL", ":memory:")
    worker = build_worker(
        path, "ephemeral-memory-worker",
        agent_model_call=lambda prompt: json.dumps({
            "sources": [], "claim_evidence_map": [], "uncertainties": [],
        }),
    )

    result = worker.run_once(now=10)

    assert result["status"] == "RETRY"
    assert "must be durable" in result["error"]
    assert store.get(task["task_id"])["status"] == "RETRY"


def test_production_worker_routes_agent_memory_to_postgres_when_configured(tmp_path, monkeypatch):
    import json
    import os
    import pytest
    from planet_today.database import connect_database
    from planet_today.memory_store import connect_memory_store
    from scripts.runtime_worker import build_worker

    dsn = os.environ.get("PLANET_TODAY_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("PostgreSQL integration DSN is not configured")
    newsroom_path = tmp_path / "newsroom-postgres-memory.sqlite3"
    db = _database(newsroom_path)
    db.close()
    monkeypatch.setenv("PLANET_TODAY_MEMORY_DATABASE_URL", dsn)
    store = RuntimeTaskStore(newsroom_path)
    task = store.enqueue(
        "agent-execution:postgres-memory:1", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "Verify PostgreSQL-backed agent memory"}},
        now=10,
    )
    worker = build_worker(
        newsroom_path, "postgres-memory-worker",
        agent_model_call=lambda prompt: json.dumps({
            "sources": ["postgres-source"], "claim_evidence_map": [],
            "uncertainties": ["human review required"],
        }),
    )

    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert store.get(task["task_id"])["status"] == "COMPLETED"
    memory_store = connect_memory_store(dsn)
    newsroom_db = connect_database(newsroom_path)
    try:
        records = memory_store.get_agent_memory(
            agent_id="news_research", requester_agent_id="news_research"
        )
        assert any(record["payload"].get("run_id") == result["result"]["run_id"]
                   for record in records)
        assert newsroom_db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_records'"
        ).fetchone() is None
    finally:
        memory_store.connection.close()
        newsroom_db.close()


def test_production_worker_routes_all_ten_canonical_roles_through_agent_executor(tmp_path):
    import json
    from planet_today.agent_catalog import ROLE_CONTRACTS
    from scripts.runtime_worker import build_worker

    path = tmp_path / "all-ten-agent-worker.sqlite3"
    db = _database(path)
    db.close()
    store = RuntimeTaskStore(path)
    observed_agents = []

    def model_call(prompt):
        context = json.loads(prompt)
        observed_agents.append(context["agent_id"])
        required = context["role_contract"]["output_schema"]["required"]
        return json.dumps({field: [] for field in required})

    worker = build_worker(path, "all-ten-agent-worker", agent_model_call=model_call)
    tasks = {}
    for index, (agent_id, contract) in enumerate(ROLE_CONTRACTS.items()):
        input_payload = {
            field: "deterministic acceptance fixture"
            for field in contract["input_schema"].get("required", [])
        }
        task = store.enqueue(
            f"agent-execution:all-ten:{agent_id}", "agent.execute",
            {"agent_id": agent_id, "input": input_payload},
            now=100 + index,
        )
        tasks[agent_id] = task["task_id"]

    outcomes = [worker.run_once(now=100 + index) for index in range(len(tasks))]

    assert all(outcome["status"] == "COMPLETED" for outcome in outcomes)
    assert set(observed_agents) == set(ROLE_CONTRACTS)
    assert all(store.get(task_id)["status"] == "COMPLETED"
               for task_id in tasks.values())
    for agent_id in ROLE_CONTRACTS:
        outcome = next(item for item in outcomes
                       if item["result"]["agent_id"] == agent_id)
        assert outcome["result"]["publication_status"] == "NOT_PUBLISHED"
        assert outcome["result"]["owner_approval_required"] is True


def test_production_worker_applies_shared_memory_grant_revocation_between_tasks(tmp_path, monkeypatch):
    import json
    from planet_today.database import connect_database
    from planet_today.memory_store import MemoryStore
    from scripts.runtime_worker import build_worker

    newsroom_path = tmp_path / "worker-shared-memory-newsroom.sqlite3"
    db = _database(newsroom_path)
    db.close()
    memory_path = tmp_path / "worker-shared-memory.sqlite3"
    memory_db = connect_database(memory_path)
    memory = MemoryStore(memory_db)
    memory.put(
        scope="TEAM", payload={"editorial_note": "owner-approved guidance"},
        provenance={"source": "owner"}, created_by="owner",
        trust_status="OWNER_APPROVED",
    )
    memory.grant_read(scope="TEAM", requester_role="news_research", granted_by="owner")
    memory_db.close()
    monkeypatch.setenv("PLANET_TODAY_MEMORY_DATABASE_URL", str(memory_path))
    store = RuntimeTaskStore(newsroom_path)
    observed_shared_context = []

    def model_call(prompt):
        context = json.loads(prompt)
        observed_shared_context.append(context["shared_memory_context"]["TEAM"])
        return json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["human review required"],
        })

    worker = build_worker(
        newsroom_path, "worker-shared-memory-revocation",
        agent_model_call=model_call,
    )
    first = store.enqueue(
        "agent-execution:shared-grant:1", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "Read owner-granted newsroom guidance"}},
        now=10,
    )
    first_result = worker.run_once(now=10)
    assert first_result["status"] == "COMPLETED"
    assert any(item["payload"].get("editorial_note") == "owner-approved guidance"
               for item in observed_shared_context[0])

    revoke_db = connect_database(memory_path)
    try:
        assert MemoryStore(revoke_db).revoke_read(
            scope="TEAM", requester_role="news_research", revoked_by="owner"
        ) is True
    finally:
        revoke_db.close()

    second = store.enqueue(
        "agent-execution:shared-grant:2", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "Check that revoked guidance is unavailable"}},
        now=20,
    )
    second_result = worker.run_once(now=20)

    assert second_result["status"] == "COMPLETED"
    assert observed_shared_context[1] == []
    assert store.get(first["task_id"])["status"] == "COMPLETED"
    assert store.get(second["task_id"])["status"] == "COMPLETED"


def test_worker_heartbeat_default_path_uses_platform_temp_directory(monkeypatch):
    import tempfile
    import scripts.runtime_worker as runtime_worker

    monkeypatch.setattr(tempfile, "gettempdir", lambda: "/private/runtime-temp")

    assert runtime_worker.default_worker_heartbeat_path().as_posix() == (
        "/private/runtime-temp/runtime-worker-heartbeat.json"
    )


def test_production_worker_preserves_owner_disabled_agent_and_never_calls_model(tmp_path):
    import pytest
    from planet_today.agent_catalog import register_default_agents
    from planet_today.database import connect_database
    from planet_today.supervisor import Supervisor
    from scripts.runtime_worker import build_worker

    path = tmp_path / "agent-worker-owner-disabled.sqlite3"
    db = _database(path)
    db.close()
    connection = connect_database(path)
    register_default_agents(Supervisor(connection))
    connection.execute(
        "UPDATE agents SET enabled=0 WHERE agent_id='news_research'"
    )
    connection.commit()
    connection.close()

    store = RuntimeTaskStore(path)
    task = store.enqueue(
        "agent-execution:owner-disabled:1", "agent.execute",
        {"agent_id": "news_research",
         "input": {"story_question": "This disabled agent must not run"}},
        now=10,
    )
    worker = build_worker(
        path, "owner-disabled-worker",
        agent_model_call=lambda prompt: pytest.fail("disabled agent reached the model"),
    )

    result = worker.run_once(now=10)

    assert result["status"] == "RETRY"
    assert "Agent is disabled" in result["error"]
    assert store.get(task["task_id"])["status"] == "RETRY"
    verify = connect_database(path)
    try:
        enabled = verify.execute(
            "SELECT enabled FROM agents WHERE agent_id='news_research'"
        ).fetchone()["enabled"]
        assert enabled == 0
    finally:
        verify.close()



def test_memory_backend_startup_validation_connects_and_closes_configured_store(monkeypatch):
    import scripts.runtime_worker as runtime_worker

    events = []

    class FakeConnection:
        def execute(self, statement):
            events.append(("execute", statement))
            return self

        def fetchone(self):
            return (1,)

        def close(self):
            events.append(("close",))

    class FakeStore:
        connection = FakeConnection()

    def fake_connect(database_url):
        events.append(("connect", database_url))
        return FakeStore()

    monkeypatch.setenv(
        "PLANET_TODAY_MEMORY_DATABASE_URL",
        "postgresql://user:pass@db.internal:5432/planet_today",
    )
    monkeypatch.setattr(
        "planet_today.memory_store.connect_memory_store", fake_connect
    )

    result = runtime_worker.validate_memory_backend_startup()

    assert result["configured"] is True
    assert result["backend"] == "postgresql"
    assert events == [
        ("connect", "postgresql://user:pass@db.internal:5432/planet_today"),
        ("execute", "SELECT 1"),
        ("close",),
    ]


def test_memory_backend_startup_validation_fails_fast_on_unreachable_store(monkeypatch):
    import pytest
    import scripts.runtime_worker as runtime_worker

    class FakeConnection:
        def execute(self, statement):
            raise OSError("database unavailable")

        def close(self):
            self.closed = True

    connection = FakeConnection()

    class FakeStore:
        pass

    store = FakeStore()
    store.connection = connection

    monkeypatch.setenv("PLANET_TODAY_MEMORY_DATABASE_URL", "/data/shared-memory.sqlite3")
    monkeypatch.setattr(
        "planet_today.memory_store.connect_memory_store", lambda database_url: store
    )

    with pytest.raises(OSError, match="database unavailable"):
        runtime_worker.validate_memory_backend_startup()

    assert connection.closed is True
