"""Human-controlled editorial selection for approved research briefs."""
from __future__ import annotations

import sqlite3
from uuid import uuid4

EDITORIAL_DECISIONS = {"SHORTLISTED", "SELECTED", "DEFERRED", "REJECTED"}


def record_editorial_decision(
    connection: sqlite3.Connection,
    brief_id: str,
    decision: str,
    reviewer: str,
    priority: int,
    rationale: str,
) -> str:
    """Append an auditable editorial decision; never schedules or publishes."""
    if decision not in EDITORIAL_DECISIONS:
        raise ValueError("Invalid editorial decision")
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("Reviewer is required")
    rationale = (rationale or "").strip()
    if not rationale:
        raise ValueError("Editorial rationale is required")
    if isinstance(priority, bool) or not isinstance(priority, int) or not 1 <= priority <= 5:
        raise ValueError("Editorial priority must be an integer from 1 to 5")

    brief = connection.execute(
        "SELECT editorial_status FROM research_briefs WHERE brief_id = ?", (brief_id,)
    ).fetchone()
    if brief is None:
        raise KeyError(f"Unknown research brief: {brief_id}")
    if brief["editorial_status"] != "APPROVED":
        raise ValueError("Editorial selection requires an approved research brief")

    decision_id = f"editorial_{uuid4().hex}"
    try:
        connection.execute(
            """INSERT INTO editorial_decisions
               (decision_id, brief_id, decision, priority, rationale, reviewer)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (decision_id, brief_id, decision, priority, rationale, reviewer),
        )
        connection.execute(
            """INSERT INTO audit_events (actor, action, target_type, target_id, details)
               VALUES (?, 'EDITORIAL_DECISION_RECORDED', 'editorial_decision', ?, ?)""",
            (reviewer, decision_id,
             f"brief_id={brief_id}; decision={decision}; priority={priority}; rationale={rationale}"),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return decision_id


def list_editorial_decisions(
    connection: sqlite3.Connection, brief_id: str | None = None
) -> list[dict]:
    """Return immutable decision history, newest first."""
    query = (
        "SELECT decision_id, brief_id, decision, priority, rationale, reviewer, created_at "
        "FROM editorial_decisions"
    )
    params: tuple = ()
    if brief_id is not None:
        query += " WHERE brief_id = ?"
        params = (brief_id,)
    rows = connection.execute(
        query + " ORDER BY created_at DESC, decision_id DESC", params
    ).fetchall()
    return [dict(row) for row in rows]
