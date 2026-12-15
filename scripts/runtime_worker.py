"""Supervised worker for scheduled collection from reviewed RSS feeds.

Only feeds explicitly reviewed and enabled by a human are scheduled. After a
human approves and selects a brief, this worker may create unapproved bilingual
script drafts. It never approves content, renders media, or publishes.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import time
from pathlib import Path

from planet_today.ai_research_analyst import analyze_research_brief
from planet_today.ai_script_drafts import generate_bilingual_script, save_ai_script_draft
from planet_today.database import connect_database, initialize_database
from planet_today.fact_checking import story_fact_check_status
from planet_today.llm_provider import call_configured_model
from planet_today.research_subsystem import run_live_research_cycle
from planet_today.runtime_queue import RuntimeTaskStore, RuntimeWorker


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


def build_worker(database_path: str | Path, worker_id: str | None = None) -> RuntimeWorker:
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

    return RuntimeWorker(
        store,
        worker_id or f"planet-today-{socket.gethostname()}",
        {
            "collect_reviewed_feed": collect_reviewed_feed,
            "draft_selected_brief": draft_selected_brief,
        },
        lease_seconds=600,
        retry_delay_seconds=60,
    )


def run_forever(database_path: str | Path, *, poll_seconds: int = 5,
                collection_interval_seconds: int = 900) -> None:
    if poll_seconds < 1:
        raise ValueError("poll_seconds must be positive")
    if collection_interval_seconds < 60:
        raise ValueError("collection_interval_seconds must be at least 60")
    database_path = Path(database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = connect_database(database_path)
    initialize_database(connection)
    store = RuntimeTaskStore(database_path)
    worker = build_worker(database_path)
    try:
        while True:
            now = time.time()
            try:
                enqueue_reviewed_feed_tasks(
                    connection, store, now=now,
                    interval_seconds=collection_interval_seconds,
                )
                enqueue_selected_brief_draft_tasks(connection, store, now=now)
                outcome = worker.run_once(now=now)
                if outcome["status"] != "IDLE":
                    print(json.dumps(outcome, ensure_ascii=False, default=str), flush=True)
            except Exception as exc:
                print(json.dumps({
                    "status": "WORKER_LOOP_ERROR",
                    "error": f"{type(exc).__name__}: {exc}",
                }), flush=True)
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
