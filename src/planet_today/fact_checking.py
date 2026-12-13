"""Evidence-threshold fact-check workflow.

This module summarizes prior human evidence assessments. It does not browse,
independently verify publishers, or autonomously determine truth.
"""
from __future__ import annotations

import sqlite3

VERDICTS = {"SUPPORTED", "DISPUTED", "INSUFFICIENT_EVIDENCE"}


def create_claim(connection: sqlite3.Connection, claim_id: str,
                 story_id: str, claim_text: str) -> None:
    claim_text = (claim_text or "").strip()
    if not claim_text:
        raise ValueError("Claim text is required")
    connection.execute(
        "INSERT INTO claims (claim_id, story_id, claim_text) VALUES (?, ?, ?)",
        (claim_id, story_id, claim_text),
    )
    connection.commit()


def evaluate_claim(connection: sqlite3.Connection, claim_id: str,
                   reviewer: str, minimum_independent_sources: int = 2) -> dict:
    """Summarize reviewed evidence using conservative, explicit thresholds.

    SUPPORTED requires at least two distinct supporting sources and no
    contradicting source. Any contradicting assessment yields DISPUTED.
    Otherwise the result remains INSUFFICIENT_EVIDENCE.
    """
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("Reviewer is required")
    if minimum_independent_sources < 2:
        raise ValueError("At least two independent sources are required")
    claim = connection.execute(
        "SELECT claim_id FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if claim is None:
        raise KeyError(f"Unknown claim: {claim_id}")

    rows = connection.execute(
        """SELECT source_id, assessment FROM claim_evidence
           WHERE claim_id = ? AND assessment != 'UNREVIEWED'""",
        (claim_id,),
    ).fetchall()
    support_sources = {row["source_id"] for row in rows if row["assessment"] == "SUPPORTS"}
    contradict_sources = {row["source_id"] for row in rows if row["assessment"] == "CONTRADICTS"}
    context_sources = {row["source_id"] for row in rows if row["assessment"] == "CONTEXT"}

    if contradict_sources:
        verdict = "DISPUTED"
    elif len(support_sources) >= minimum_independent_sources:
        verdict = "SUPPORTED"
    else:
        verdict = "INSUFFICIENT_EVIDENCE"

    # Keep the legacy claim status UNVERIFIED unless the evidence threshold
    # supports a cautious status. DISPUTED is explicitly not a truth verdict.
    stored_status = verdict if verdict in {"SUPPORTED", "DISPUTED"} else "UNVERIFIED"
    connection.execute(
        "UPDATE claims SET verification_status = ? WHERE claim_id = ?",
        (stored_status, claim_id),
    )
    connection.execute(
        """INSERT INTO audit_events (actor, action, target_type, target_id, details)
           VALUES (?, 'CLAIM_EVALUATED', 'claim', ?, ?)""",
        (reviewer, claim_id,
         f"verdict={verdict}; support_sources={len(support_sources)}; "
         f"contradict_sources={len(contradict_sources)}; context_sources={len(context_sources)}"),
    )
    connection.commit()
    return {
        "claim_id": claim_id,
        "verdict": verdict,
        "supporting_source_count": len(support_sources),
        "contradicting_source_count": len(contradict_sources),
        "context_source_count": len(context_sources),
        "minimum_independent_sources": minimum_independent_sources,
        "reviewer": reviewer,
        "automated_truth_determination": False,
    }
