"""Editorially gated, source-traceable bilingual news script drafts.

The writer never machine-translates or invents localized copy. Each requested
language must be present in reviewed research material; a human editor remains
responsible for language and factual review.
"""
from __future__ import annotations

import json
import sqlite3
from uuid import uuid4

SUPPORTED_LANGUAGES = {"en", "bn"}


def _language_version(
    language: str, headline: str, story_lines: list[str],
    source_records: list[dict[str, str]], decision_id: str,
) -> dict:
    if language == "bn":
        opening = "Planet Today-এর সর্বশেষ সংবাদ প্রতিবেদন।"
        closing = "নতুন যাচাইকৃত তথ্য পাওয়া গেলে আমরা এই বিষয়ে আরও জানাব।"
    else:
        opening = "Here is the latest report from Planet Today."
        closing = "We will continue to follow this story as more verified information becomes available."
    narration = f"{opening} {headline}. " + " ".join(story_lines) + f" {closing}"
    return {
        "language": language,
        "headline": headline,
        "opening": opening,
        "narration": narration,
        "closing": closing,
        "sources": source_records,
        "editorial_decision_id": decision_id,
        "human_review_required": True,
    }


def create_script_draft(
    connection: sqlite3.Connection, brief_id: str, writer: str,
    languages: list[str] | tuple[str, ...] | None = None,
) -> str:
    """Create append-only draft versions for requested reviewed languages.

    English remains the backwards-compatible default. Bangla is generated only
    from an explicitly supplied, reviewed Bangla localization in the brief.
    """
    writer = (writer or "").strip()
    if not writer:
        raise ValueError("writer is required")
    requested = ["en"] if languages is None else list(languages)
    if not requested or len(set(requested)) != len(requested):
        raise ValueError("languages must be a non-empty list without duplicates")
    unsupported = set(requested) - SUPPORTED_LANGUAGES
    if unsupported:
        raise ValueError(f"Unsupported language: {sorted(unsupported)[0]}")

    brief = connection.execute(
        "SELECT candidate_title, payload_json, editorial_status "
        "FROM research_briefs WHERE brief_id = ?",
        (brief_id,),
    ).fetchone()
    if brief is None:
        raise KeyError(f"Unknown research brief: {brief_id}")
    decision = connection.execute(
        """SELECT decision_id, decision FROM editorial_decisions
           WHERE brief_id = ? ORDER BY created_at DESC, rowid DESC LIMIT 1""",
        (brief_id,),
    ).fetchone()
    if decision is None or decision["decision"] != "SELECTED":
        raise ValueError("Script writing requires a selected editorial decision")
    if brief["editorial_status"] != "APPROVED":
        raise ValueError("Script writing requires an approved research brief")

    payload = json.loads(brief["payload_json"])
    stories = payload.get("stories")
    if not isinstance(stories, list) or not stories:
        raise ValueError("Research brief must contain at least one story")

    source_records: list[dict[str, str]] = []
    localized_lines: dict[str, list[str]] = {lang: [] for lang in requested}
    localized_headlines: dict[str, str] = {}
    for language in requested:
        localized_headlines[language] = ""

    for story in stories:
        summary = str(story.get("summary") or "").strip()
        if not summary:
            raise ValueError("Every selected story must have a reviewed summary")
        localized = story.get("localized_content") or {}
        for language in requested:
            content = localized.get(language) or {}
            headline = str(content.get("headline") or "").strip()
            localized_summary = str(content.get("summary") or "").strip()
            if language == "en":
                headline = headline or str(brief["candidate_title"]).strip()
                localized_summary = localized_summary or summary
            if not headline or not localized_summary:
                raise ValueError(
                    f"Missing reviewed {language} localized headline or summary; refusing to guess"
                )
            if not localized_headlines[language]:
                localized_headlines[language] = headline
            localized_lines[language].append(localized_summary)

        sources = story.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError("Every script story must have traceable source records")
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

    if not str(brief["candidate_title"]).strip():
        raise ValueError("Research brief headline is required")

    language_versions = {
        language: _language_version(
            language, localized_headlines[language], localized_lines[language],
            source_records, decision["decision_id"],
        )
        for language in requested
    }
    default_language = "en" if "en" in language_versions else requested[0]
    default_version = language_versions[default_language]
    script = {
        "headline": default_version["headline"],
        "opening": default_version["opening"],
        "narration": default_version["narration"],
        "closing": default_version["closing"],
        "sources": source_records,
        "editorial_decision_id": decision["decision_id"],
        "human_review_required": True,
        "generated_by": "deterministic_reviewed_localization_template",
        "requested_languages": requested,
        "language_versions": language_versions,
        "limitations": [
            "Localized text must be supplied in the reviewed research brief; no automatic translation is performed.",
            "A human editor must review every language version, sentence, and source before production or publication.",
            "This is a deterministic template, not an independently verified or live LLM-generated report.",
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
            (writer, draft_id, f"brief_id={brief_id}; editorial_decision_id={decision['decision_id']}; languages={','.join(requested)}"),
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
