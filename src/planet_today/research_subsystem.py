"""Database-backed research subsystem for Planet Today.

Accepts caller-supplied RSS XML from manually reviewed feeds, persists source
records, builds traceable candidate briefs, and records editorial review.
It performs no network access or autonomous truth determination.
"""
from __future__ import annotations
import json
import sqlite3
from typing import Any
from planet_today.news_collection import ingest_feed_items, parse_rss_feed
from planet_today.research_intelligence import build_research_briefs_from_database
from planet_today.live_feed_connector import fetch_reviewed_feed


def build_and_store_research_briefs(connection: sqlite3.Connection, threshold: float = 0.45,
                                    actor: str = "research_subsystem") -> list[dict[str, Any]]:
    briefs = build_research_briefs_from_database(connection, threshold=threshold)
    try:
        for brief in briefs:
            payload = json.dumps(brief, ensure_ascii=False, sort_keys=True)
            connection.execute(
                """INSERT INTO research_briefs (brief_id,candidate_title,payload_json,editorial_status)
                   VALUES (?,?,?,'REVIEW_REQUIRED')
                   ON CONFLICT(brief_id) DO UPDATE SET candidate_title=excluded.candidate_title,
                   payload_json=excluded.payload_json,
                   editorial_status=CASE WHEN research_briefs.editorial_status='REVIEW_REQUIRED'
                   THEN 'REVIEW_REQUIRED' ELSE research_briefs.editorial_status END""",
                (brief["cluster_id"], brief["candidate_title"], payload))
            connection.execute(
                """INSERT INTO audit_events (actor,action,target_type,target_id,details)
                   VALUES (?,'RESEARCH_BRIEF_GENERATED','research_brief',?,?)""",
                (actor, brief["cluster_id"],
                 f"stories={brief['story_count']}; sources={brief['source_count']}; "
                 f"publishers={brief['publisher_count']}; status=REVIEW_REQUIRED"))
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return briefs


def run_research_cycle(connection: sqlite3.Connection, feed_id: str, rss_xml: str,
                       threshold: float = 0.45,
                       actor: str = "research_subsystem") -> dict[str, Any]:
    """Ingest caller-supplied RSS from a reviewed feed, then persist briefs."""
    items = parse_rss_feed(rss_xml)
    inserted = ingest_feed_items(connection, items, feed_id)
    briefs = build_and_store_research_briefs(connection, threshold, actor)
    return {"feed_id": feed_id, "parsed_items": len(items), "inserted_sources": inserted,
            "brief_count": len(briefs), "briefs": briefs,
            "network_fetch_performed": False, "human_review_required": True}


def list_research_briefs(connection: sqlite3.Connection,
                         status: str | None = "REVIEW_REQUIRED") -> list[dict[str, Any]]:
    if status is not None and status not in {"REVIEW_REQUIRED", "APPROVED", "REJECTED"}:
        raise ValueError("Invalid research brief status")
    query = ("SELECT payload_json,editorial_status,generated_at,reviewed_by,reviewed_at,review_notes "
             "FROM research_briefs")
    params: tuple = ()
    if status is not None:
        query += " WHERE editorial_status=?"
        params = (status,)
    rows = connection.execute(query + " ORDER BY generated_at DESC,brief_id", params).fetchall()
    results = []
    for row in rows:
        item = json.loads(row["payload_json"])
        item.update({"editorial_status": row["editorial_status"], "generated_at": row["generated_at"],
                     "reviewed_by": row["reviewed_by"], "reviewed_at": row["reviewed_at"],
                     "review_notes": row["review_notes"]})
        results.append(item)
    return results


def review_research_brief(connection: sqlite3.Connection, brief_id: str, decision: str,
                          reviewer: str, notes: str = "") -> None:
    """Human review records a decision; approval never publishes."""
    if decision not in {"APPROVED", "REJECTED"}:
        raise ValueError("Decision must be APPROVED or REJECTED")
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("Reviewer is required")
    cursor = connection.execute(
        """UPDATE research_briefs SET editorial_status=?,reviewed_by=?,
           reviewed_at=CURRENT_TIMESTAMP,review_notes=? WHERE brief_id=?""",
        (decision, reviewer, notes.strip(), brief_id))
    if cursor.rowcount != 1:
        connection.rollback()
        raise KeyError(f"Unknown research brief: {brief_id}")
    connection.execute(
        """INSERT INTO audit_events (actor,action,target_type,target_id,details)
           VALUES (?,'RESEARCH_BRIEF_REVIEWED','research_brief',?,?)""",
        (reviewer, brief_id, f"{decision}; {notes.strip()}"))
    connection.commit()



def run_live_research_cycle(connection: sqlite3.Connection, feed_id: str,
                            threshold: float = 0.45,
                            actor: str = "research_subsystem") -> dict[str, Any]:
    """Fetch one reviewed HTTPS feed with bounded controls, then ingest and analyze."""
    rss_xml = fetch_reviewed_feed(connection, feed_id)
    result = run_research_cycle(connection, feed_id, rss_xml, threshold, actor)
    result["network_fetch_performed"] = True
    result["fetch_mode"] = "HTTPS_PINNED_IP_NO_REDIRECT"
    return result
