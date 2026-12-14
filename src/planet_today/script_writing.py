"""Editorially gated, source-traceable news script drafts.

Drafts are assembled only from reviewed research material. This first
iteration is deterministic: it does not invent facts or call an LLM.
"""
from __future__ import annotations

import json
import sqlite3
from uuid import uuid4


def create_script_draft(
    connection: sqlite3.Connection, brief_id: str, writer: str
) -> str:
    """Create an append-only script draft for the latest SELECTED editorial brief."""
    writer = (writer or "").strip()
    if not writer:
        raise ValueError("writer is required")

    brief = connection.execute(
        "SELECT candidate_title, payload_json, editorial_status "
        "FROM research_briefs WHERE brief_id = ?",
        (brief_id,),
    ).fetchone()
    if brief is None:
        raise KeyError(f"Unknown research brief: {brief_id}")
    if brief["editorial_status"] != "APPROVED":
        raise ValueError("Script writing requires an approved research brief")

    decision = connection.execute(
        """SELECT decision_id, decision FROM editorial_decisions
           WHERE brief_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1""",
        (brief_id,),
    ).fetchone()
    if decision is None or decision["decision"] != "SELECTED":
        raise ValueError("Script writing requires the latest editorial decision to be SELECTED")

    payload = json.loads(brief["payload_json"])
    stories = payload.get("stories")
    if not isinstance(stories, list) or not stories:
        raise ValueError("Research brief must contain at least one story")

    source_records: list[dict[str, str]] = []
    story_lines: list[str] = []
    for story in stories:
        summary = str(story.get("summary") or "").strip()
        if not summary:
            raise ValueError("Every selected story must have a reviewed summary")
        sources = story.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError("Every script story must have traceable source records")
        story_lines.append(summary)
        for source in sources:
            source_id = str(source.get("source_id") or "").strip()
            publisher = str(source.get("publisher") or "").strip()
            url = str(source.get("url") or "").strip()
            if not source_id or not publisher or not url.startswith("https://"):
                raise ValueError("Each source requires an ID, publisher, and HTTPS URL")
            source_records.append({
                "source_id": source_id,
                "publisher": publisher,
                "url": url,
            })

    headline = str(brief["candidate_title"]).strip()
    if not headline:
        raise ValueError("Research brief headline is required")

    narration = (
        f"Here is the latest report from Planet Today. {headline}. "
        + " ".join(story_lines)
        + " We will continue to follow this story as more verified information becomes available."
    )
    script = {
        "headline": headline,
        "opening": "Here is the latest report from Planet Today.",
        "narration": narration,
        "closing": "We will continue to follow this story as more verified information becomes available.",
        "sources": source_records,
        "editorial_decision_id": decision["decision_id"],
        "human_review_required": True,
        "generated_by": "deterministic_source_grounded_template",
        "limitations": [
            "This is a structured first draft, not an independently verified report.",
            "A human editor must review every sentence and source before production or publication.",
        ],
    }
    draft_id = f"script_{uuid4().hex}"
    try:
        connection.execute(
            """INSERT INTO script_drafts
               (draft_id, brief_id, editorial_decision_id, writer, script_json, status)
               VALUES (?, ?, ?, ?, ?, 'DRAFT_REVIEW_REQUIRED')""",
            (draft_id, brief_id, decision["decision_id"], writer,
             json.dumps(script, ensure_ascii=False, sort_keys=True)),
        )
        connection.execute(
            """INSERT INTO audit_events (actor, action, target_type, target_id, details)
               VALUES (?, 'SCRIPT_DRAFT_CREATED', 'script_draft', ?, ?)""",
            (writer, draft_id, f"brief_id={brief_id}; editorial_decision_id={decision['decision_id']}"),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return draft_id


def list_script_drafts(
    connection: sqlite3.Connection, brief_id: str | None = None
) -> list[dict]:
    """List immutable script draft versions, newest first."""
    query = (
        "SELECT draft_id, brief_id, editorial_decision_id, writer, script_json, "
        "status, created_at FROM script_drafts"
    )
    params: tuple = ()
    if brief_id is not None:
        query += " WHERE brief_id = ?"
        params = (brief_id,)
    rows = connection.execute(
        query + " ORDER BY created_at DESC, rowid DESC", params
    ).fetchall()
    return [dict(row) for row in rows]
