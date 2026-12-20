"""Supervised worker for scheduled collection from reviewed RSS feeds.

Only feeds explicitly reviewed and enabled by a human are scheduled. After a
human approves and selects a brief, this worker may create unapproved bilingual
script drafts, review-only voice auditions, and approval-gated production previews.
It never approves content or publishes.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import time
import threading
import uuid
from pathlib import Path


def write_worker_heartbeat(path: str | Path, *, now: float, consecutive_errors: int,
                           last_status: str, voice_runtime_ready: bool | None = None) -> None:
    """Atomically publish loop liveness for the container health probe."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    temporary.write_text(json.dumps({
        "heartbeat_at": now,
        "consecutive_errors": consecutive_errors,
        "last_status": last_status,
        "voice_runtime_ready": voice_runtime_ready,
    }), encoding="utf-8")
    os.replace(temporary, target)

from planet_today.ai_research_analyst import analyze_research_brief
from planet_today.ai_script_drafts import generate_bilingual_script, save_ai_script_draft
from planet_today.database import connect_database, initialize_database
from planet_today.fact_checking import story_fact_check_status
from planet_today.llm_provider import call_configured_model
from planet_today.research_subsystem import run_live_research_cycle
from planet_today.runtime_queue import RuntimeTaskStore, RuntimeWorker
from scripts.runtime_worker_healthcheck import check_voice_runtime, read_voice_worker_status
from planet_today.newsroom_workflow import run_approved_newsroom_workflow


def ensure_voice_runtime_ready() -> bool | None:
    """Report whether the selected local CPU/GPU TTS runtime is ready."""
    required = os.environ.get("PLANET_TODAY_REQUIRE_VOICE_RUNTIME", "").strip().lower()
    if required not in {"1", "true", "yes"}:
        return None
    mode = os.environ.get("PLANET_TODAY_WORKER_MODE", "auto").strip().lower()
    return check_voice_runtime(mode=mode)


def enqueue_voice_audition_task(store: RuntimeTaskStore, *, now: float,
                               request_id: str | None = None) -> dict:
    """Queue one explicit owner-requested voice audition pack, idempotently."""
    if request_id is None:
        request_id = uuid.uuid4().hex
    try:
        normalized = uuid.UUID(request_id).hex
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError("request_id must be 32 lowercase hexadecimal characters") from exc
    if normalized != request_id:
        raise ValueError("request_id must be 32 lowercase hexadecimal characters")
    return store.enqueue(
        f"voice-auditions:{request_id}",
        "generate_voice_auditions",
        {"request_id": request_id},
        now=now,
        max_attempts=1,
    )


def enqueue_reviewed_feed_tasks(connection, store: RuntimeTaskStore, *, now: float,
                                interval_seconds: int = 900) -> list[dict]:
    """Enqueue one idempotent collection task per active, human-reviewed feed."""
    if interval_seconds < 60:
        raise ValueError("interval_seconds must be at least 60")
    slot = int(now // interval_seconds)
    feeds = connection.execute(
        """SELECT feed_id FROM feed_registry
           WHERE status='REVIEWED' AND active=1
           ORDER BY feed_id"""
    ).fetchall()
    results = []
    for row in feeds:
        feed_id = row["feed_id"]
        results.append(store.enqueue(
            f"rss-collection:{feed_id}:{slot}",
            "collect_reviewed_feed",
            {"feed_id": feed_id},
            now=now,
            max_attempts=3,
        ))
    return results


def enqueue_selected_brief_draft_tasks(connection, store: RuntimeTaskStore, *,
                                       now: float) -> list[dict]:
    """Queue LLM draft generation only after an editor approves and selects a brief.

    The configured model key is required. Drafts remain unapproved and unpublished.
    """
    if not os.environ.get("PLANET_TODAY_LLM_API_KEY", "").strip():
        return []
    rows = connection.execute(
        """SELECT b.brief_id, b.payload_json, d.decision_id
           FROM research_briefs b
           JOIN editorial_decisions d ON d.brief_id=b.brief_id
           WHERE b.editorial_status='APPROVED'
             AND d.decision='SELECTED'
             AND d.rowid=(
               SELECT d2.rowid FROM editorial_decisions d2
               WHERE d2.brief_id=b.brief_id
               ORDER BY d2.created_at DESC,d2.rowid DESC LIMIT 1
             )
             AND NOT EXISTS (
               SELECT 1 FROM ai_script_drafts a WHERE a.brief_id=b.brief_id
             )
           ORDER BY b.generated_at,b.brief_id"""
    ).fetchall()
    results = []
    for row in rows:
        brief_id, decision_id = row["brief_id"], row["decision_id"]
        brief_payload = json.loads(row["payload_json"])
        stories = brief_payload.get("stories", [])
        if not stories or not all(
            story.get("story_id")
            and story_fact_check_status(connection, story["story_id"])["ready"]
            for story in stories
        ):
            continue
        results.append(store.enqueue(
            f"ai-draft:{brief_id}:{decision_id}",
            "draft_selected_brief",
            {"brief_id": brief_id, "decision_id": decision_id},
            now=now,
            max_attempts=3,
        ))
    return results


def _production_script_is_eligible(row) -> bool:
    """Require an explicit production approval and a passing bilingual parity review."""
    if row["status"] != "APPROVED_FOR_PRODUCTION":
        return False
    try:
        script = json.loads(row["script_json"])
    except (TypeError, json.JSONDecodeError):
        return False
    parity = script.get("parity_review")
    if not isinstance(parity, dict) or parity.get("status") != "PASS":
        return False
    languages = script.get("languages")
    if not isinstance(languages, dict) or not {"en", "bn"}.issubset(languages):
        return False
    for language in ("en", "bn"):
        version = languages.get(language)
        if not isinstance(version, dict):
            return False
        if not str(version.get("headline", "")).strip() or not str(version.get("narration", "")).strip():
            return False
        if not isinstance(version.get("source_ids"), list) or not version["source_ids"]:
            return False
    return True


def enqueue_approved_production_tasks(connection, store: RuntimeTaskStore, *,
                                      now: float, draft_id: str | None = None,
                                      retry: bool = False,
                                      previous_task_id: str | None = None,
                                      voice_mode: str = "auto") -> list[dict]:
    """Queue approved previews to the matching CPU/GPU worker; auto prefers a ready GPU."""
    if draft_id is not None and not draft_id.strip():
        raise ValueError("draft_id must not be blank")
    if voice_mode not in {"auto", "gpu", "cpu"}:
        raise ValueError("voice_mode must be auto, gpu or cpu")
    if voice_mode == "auto":
        gpu_heartbeat = os.environ.get(
            "PLANET_TODAY_GPU_WORKER_HEARTBEAT",
            "/data/runtime-worker-gpu-heartbeat.json",
        )
        selected_mode = "gpu" if read_voice_worker_status(gpu_heartbeat)["ready"] else "cpu"
    else:
        selected_mode = voice_mode
    query = """SELECT draft_id,script_json,status FROM ai_script_drafts
               WHERE status='APPROVED_FOR_PRODUCTION'"""
    parameters = ()
    if draft_id is not None:
        query += " AND draft_id=?"
        parameters = (draft_id.strip(),)
    query += " ORDER BY created_at,draft_id"
    rows = connection.execute(query, parameters).fetchall()
    results = []
    for row in rows:
        if not _production_script_is_eligible(row):
            continue
        selected_draft_id = row["draft_id"]
        task_type = f"produce_approved_script_{selected_mode}"
        idempotency_key = f"production:{selected_draft_id}:{selected_mode}"
        if retry:
            if not previous_task_id:
                raise ValueError("previous_task_id is required for a production retry")
            previous = store.get(previous_task_id)
            if previous is None or previous["status"] not in {"COMPLETED", "FAILED"}:
                raise ValueError("Only a terminal production task can be retried")
            previous_result = previous.get("result") or {}
            retryable = previous["status"] == "FAILED" or (
                isinstance(previous_result, dict)
                and previous_result.get("status") in {
                    "BLOCKED", "BLOCKED_AUDIO", "BLOCKED_MEDIA", "BLOCKED_QC"
                }
            )
            if not retryable:
                raise ValueError("The previous production task did not finish in a retryable blocked state")
            idempotency_key = (
                f"production:{selected_draft_id}:{selected_mode}:retry:{previous_task_id}"
            )
        task_payload = {"draft_id": selected_draft_id, "voice_mode": selected_mode}
        if retry:
            queued = store.enqueue(
                idempotency_key,
                task_type,
                task_payload,
                now=now,
                max_attempts=2,
            )
        else:
            # Auto routing may change from GPU to CPU as heartbeats change.
            # Treat both routes as one logical production request so a mode
            # transition cannot enqueue a second render for the same draft.
            queued = store.enqueue_once(
                f"production:{selected_draft_id}:",
                idempotency_key,
                task_type,
                task_payload,
                now=now,
                max_attempts=2,
            )
        queued["voice_mode"] = queued.get("payload", {}).get("voice_mode", selected_mode)
        results.append(queued)
    return results


def build_worker(database_path: str | Path, worker_id: str | None = None, *,
                 extension_registry=None) -> RuntimeWorker:
    """Create the runtime worker and its safe, review-preserving handlers."""
    database_path = str(database_path)
    store = RuntimeTaskStore(database_path)

    def collect_reviewed_feed(payload: dict) -> dict:
        feed_id = str(payload.get("feed_id", "")).strip()
        if not feed_id:
            raise ValueError("feed_id is required")
        connection = connect_database(database_path)
        try:
            initialize_database(connection)
            feed = connection.execute(
                """SELECT feed_id FROM feed_registry
                   WHERE feed_id=? AND status='REVIEWED' AND active=1""",
                (feed_id,),
            ).fetchone()
            if feed is None:
                return {"status": "SKIPPED", "reason": "Feed is no longer reviewed and active"}
            result = run_live_research_cycle(
                connection, feed_id, actor="planet-today-runtime-worker"
            )
            return {
                "status": "COLLECTED",
                "feed_id": feed_id,
                "parsed_items": result["parsed_items"],
                "inserted_sources": result["inserted_sources"],
                "brief_count": result["brief_count"],
                "human_review_required": True,
                "publication_status": "NOT_PUBLISHED",
            }
        finally:
            connection.close()

    def draft_selected_brief(payload: dict) -> dict:
        brief_id = str(payload.get("brief_id", "")).strip()
        decision_id = str(payload.get("decision_id", "")).strip()
        if not brief_id or not decision_id:
            raise ValueError("brief_id and decision_id are required")
        connection = connect_database(database_path)
        try:
            initialize_database(connection)
            brief_row = connection.execute(
                "SELECT payload_json,editorial_status FROM research_briefs WHERE brief_id=?",
                (brief_id,),
            ).fetchone()
            latest = connection.execute(
                """SELECT decision_id,decision FROM editorial_decisions
                   WHERE brief_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1""",
                (brief_id,),
            ).fetchone()
            if brief_row is None or brief_row["editorial_status"] != "APPROVED":
                return {"status": "SKIPPED", "reason": "Brief is no longer approved"}
            if latest is None or latest["decision"] != "SELECTED" or latest["decision_id"] != decision_id:
                return {"status": "SKIPPED", "reason": "Editorial selection is no longer current"}
            existing = connection.execute(
                "SELECT draft_id FROM ai_script_drafts WHERE brief_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1",
                (brief_id,),
            ).fetchone()
            if existing:
                return {"status": "ALREADY_EXISTS", "draft_id": existing["draft_id"]}
            brief = json.loads(brief_row["payload_json"])
            stories = brief.get("stories", [])
            if not stories or not all(
                story.get("story_id")
                and story_fact_check_status(connection, story["story_id"])["ready"]
                for story in stories
            ):
                return {"status": "SKIPPED", "reason": "Story fact-check evidence is not approved"}
            for story in stories:
                story["fact_check_status"] = story_fact_check_status(connection, story["story_id"])
            analysis = analyze_research_brief({"stories": stories}, call_configured_model)
            script = generate_bilingual_script(brief, analysis, call_configured_model)
            draft_id = save_ai_script_draft(
                connection, brief_id, "planet-today-ai-writer", analysis, script
            )
            return {
                "status": "DRAFT_REVIEW_REQUIRED",
                "draft_id": draft_id,
                "brief_id": brief_id,
                "human_review_required": True,
                "publication_status": "NOT_PUBLISHED",
            }
        finally:
            connection.close()


    def produce_approved_script(payload: dict) -> dict:
        draft_id = str(payload.get("draft_id", "")).strip()
        voice_mode = str(payload.get("voice_mode", "auto")).strip().lower()
        if not draft_id:
            raise ValueError("draft_id is required")
        if voice_mode not in {"auto", "gpu", "cpu"}:
            raise ValueError("voice_mode must be auto, gpu or cpu")
        connection = connect_database(database_path)
        try:
            initialize_database(connection)
            row = connection.execute(
                """SELECT draft_id,script_json,status FROM ai_script_drafts
                   WHERE draft_id=?""", (draft_id,)
            ).fetchone()
            if row is None or not _production_script_is_eligible(row):
                return {
                    "status": "SKIPPED",
                    "reason": "Script approval or bilingual parity review is no longer valid",
                    "publication_status": "NOT_PUBLISHED",
                }
            output_dir = Path(os.environ.get("PLANET_TODAY_OUTPUT_DIR", "outputs/production"))
            result = run_approved_newsroom_workflow(
                connection, draft_id, output_dir, voice_mode=voice_mode
            )
            result["publication_status"] = "NOT_PUBLISHED"
            result["owner_approval_required"] = True
            return result
        finally:
            connection.close()

    def generate_voice_auditions(payload: dict) -> dict:
        request_id = str(payload.get("request_id", "")).strip()
        try:
            normalized = uuid.UUID(request_id).hex
        except (ValueError, AttributeError, TypeError) as exc:
            raise ValueError("request_id must be 32 lowercase hexadecimal characters") from exc
        if normalized != request_id:
            raise ValueError("request_id must be 32 lowercase hexadecimal characters")
        output_root = Path(os.environ.get(
            "PLANET_TODAY_OUTPUT_DIR", "outputs/production"
        ))
        output_dir = output_root / "voice-auditions" / request_id
        from scripts.generate_maya_voice_auditions import generate_audition_set

        manifest = generate_audition_set(output_dir)
        return {
            "status": "VOICE_AUDITION_READY",
            "request_id": request_id,
            "candidate_count": manifest["candidate_count"],
            "archive_path": manifest["archive_path"],
            "manifest_path": manifest["manifest_path"],
            "outputs": manifest["outputs"],
            "review_status": manifest["review_status"],
            "accent_status": manifest["accent_status"],
            "publication_status": "NOT_PUBLISHED",
            "owner_voice_selection_required": True,
        }

    worker_mode = os.environ.get("PLANET_TODAY_WORKER_MODE", "all").strip().lower()
    if worker_mode not in {"all", "cpu", "gpu"}:
        raise ValueError("PLANET_TODAY_WORKER_MODE must be all, cpu or gpu")
    allowed_task_types = None
    if worker_mode == "cpu":
        allowed_task_types = {
            "collect_reviewed_feed", "draft_selected_brief",
            "produce_approved_script_cpu",
        }
    elif worker_mode == "gpu":
        allowed_task_types = {
            "produce_approved_script_gpu", "generate_voice_auditions",
        }
    worker = RuntimeWorker(
        store,
        worker_id or f"planet-today-{worker_mode}-{socket.gethostname()}",
        {
            "collect_reviewed_feed": collect_reviewed_feed,
            "draft_selected_brief": draft_selected_brief,
            "produce_approved_script": produce_approved_script,
            "produce_approved_script_cpu": produce_approved_script,
            "produce_approved_script_gpu": produce_approved_script,
            "generate_voice_auditions": generate_voice_auditions,
        },
        lease_seconds=600,
        retry_delay_seconds=60,
        allowed_task_types=allowed_task_types,
    )
    if extension_registry is not None:
        from planet_today.runtime_task_registry import (
            RuntimeTaskHandlerRegistry,
            runtime_task_registry_from_extensions,
        )
        if isinstance(extension_registry, RuntimeTaskHandlerRegistry):
            runtime_registry = extension_registry
        else:
            # Bridge the P1 contract/capability registry to real worker task types.
            runtime_registry = runtime_task_registry_from_extensions(extension_registry)
        # Built-ins are already installed; collisions fail closed and cannot
        # replace editorial, research, parity or production safety gates.
        runtime_registry.extend(worker.handlers)
    return worker


def run_forever(database_path: str | Path, *, poll_seconds: int = 5,
                collection_interval_seconds: int = 900,
                extension_registry=None) -> None:
    if poll_seconds < 1:
        raise ValueError("poll_seconds must be positive")
    if collection_interval_seconds < 60:
        raise ValueError("collection_interval_seconds must be at least 60")
    worker_mode = os.environ.get("PLANET_TODAY_WORKER_MODE", "all").strip().lower()
    if worker_mode not in {"all", "cpu", "gpu"}:
        raise ValueError("PLANET_TODAY_WORKER_MODE must be all, cpu or gpu")
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = connect_database(database_path)
    initialize_database(connection)
    store = RuntimeTaskStore(database_path)
    worker = build_worker(database_path, extension_registry=extension_registry)
    heartbeat_path = Path(os.environ.get(
        "PLANET_TODAY_WORKER_HEARTBEAT", "/tmp/runtime-worker-heartbeat.json"
    ))
    consecutive_errors = 0
    voice_runtime_required = os.environ.get(
        "PLANET_TODAY_REQUIRE_VOICE_RUNTIME", ""
    ).strip().lower() in {"1", "true", "yes"}
    voice_runtime_ready = None
    last_voice_runtime_check = 0.0

    def refresh_worker_heartbeat():
        nonlocal voice_runtime_ready, last_voice_runtime_check
        if voice_runtime_required:
            # Reuse the worker's existing CUDA context; do not spawn a second
            # CUDA context from the periodic Docker healthcheck process.
            voice_runtime_ready = check_voice_runtime(
                mode=os.environ.get("PLANET_TODAY_WORKER_MODE", "auto")
            )
            last_voice_runtime_check = time.monotonic()
        write_worker_heartbeat(
            heartbeat_path, now=time.time(),
            consecutive_errors=consecutive_errors, last_status=last_status,
            voice_runtime_ready=voice_runtime_ready,
        )

    worker.heartbeat_interval_seconds = 15.0
    worker.heartbeat_callback = refresh_worker_heartbeat
    try:
        voice_runtime_ready = ensure_voice_runtime_ready()
        last_voice_runtime_check = time.monotonic()
        last_status = "STARTING"
        while True:
            if voice_runtime_required and time.monotonic() - last_voice_runtime_check >= 15:
                voice_runtime_ready = check_voice_runtime(
                    mode=os.environ.get("PLANET_TODAY_WORKER_MODE", "auto")
                )
                last_voice_runtime_check = time.monotonic()
            if voice_runtime_required and voice_runtime_ready is not True:
                last_status = "VOICE_RUNTIME_NOT_READY"
                write_worker_heartbeat(
                    heartbeat_path, now=time.time(),
                    consecutive_errors=consecutive_errors, last_status=last_status,
                    voice_runtime_ready=False,
                )
                time.sleep(poll_seconds)
                continue
            now = time.time()
            last_status = "IDLE"
            try:
                if worker_mode != "gpu":
                    enqueue_reviewed_feed_tasks(
                        connection, store, now=now,
                        interval_seconds=collection_interval_seconds,
                    )
                    enqueue_selected_brief_draft_tasks(connection, store, now=now)
                    enqueue_approved_production_tasks(connection, store, now=now)
                outcome = worker.run_once(now=now)
                last_status = outcome["status"]
                consecutive_errors = 0
                if outcome["status"] != "IDLE":
                    print(json.dumps(outcome, ensure_ascii=False, default=str), flush=True)
            except Exception as exc:
                consecutive_errors += 1
                last_status = "WORKER_LOOP_ERROR"
                print(json.dumps({
                    "status": last_status,
                    "error": f"{type(exc).__name__}: {exc}",
                }), flush=True)
            write_worker_heartbeat(
                heartbeat_path, now=time.time(),
                consecutive_errors=consecutive_errors, last_status=last_status,
                voice_runtime_ready=voice_runtime_ready,
            )
            time.sleep(poll_seconds)
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", default=os.environ.get(
        "PLANET_TODAY_DB_PATH", "data/planet_today.sqlite3"))
    parser.add_argument("--poll-seconds", type=int, default=5)
    parser.add_argument("--collection-interval-seconds", type=int, default=900)
    args = parser.parse_args()
    run_forever(
        args.database,
        poll_seconds=args.poll_seconds,
        collection_interval_seconds=args.collection_interval_seconds,
    )


if __name__ == "__main__":
    main()
