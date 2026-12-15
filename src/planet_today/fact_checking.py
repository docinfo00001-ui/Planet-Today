"""Evidence-threshold fact-check workflow.

This module summarizes prior human evidence assessments. It does not browse,
independently verify publishers, or autonomously determine truth.
"""
from __future__ import annotations

import sqlite3

VERDICTS = {"SUPPORTED", "DISPUTED", "INSUFFICIENT_EVIDENCE"}


def create_claim(connection: sqlite3.Connection, claim_id: str,
                 story_id: str, claim_text: str,
                 reviewer: str = "newsroom-editor") -> None:
    claim_text = (claim_text or "").strip()
    reviewer = (reviewer or "").strip()
    if not claim_text:
        raise ValueError("Claim text is required")
    if not reviewer:
        raise ValueError("Claim reviewer is required")
    connection.execute(
        "INSERT INTO claims (claim_id, story_id, claim_text) VALUES (?, ?, ?)",
        (claim_id, story_id, claim_text),
    )
    connection.execute(
        """INSERT INTO audit_events (actor, action, target_type, target_id, details)
           VALUES (?, 'CLAIM_CREATED', 'claim', ?, ?)""",
        (reviewer, claim_id, f"story_id={story_id}; claim_text={claim_text}"),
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
        "SELECT claim_id,verification_status FROM claims WHERE claim_id = ?", (claim_id,)
    ).fetchone()
    if claim is None:
        raise KeyError(f"Unknown claim: {claim_id}")
    if claim["verification_status"] == "REJECTED":
        raise ValueError("Withdrawn claims cannot be evaluated");

    rows = connection.execute(
        """SELECT ce.source_id, ce.assessment, s.publisher
           FROM claim_evidence ce
           JOIN sources s ON s.source_id=ce.source_id
             AND s.story_id=(SELECT story_id FROM claims WHERE claim_id=ce.claim_id)
           WHERE ce.claim_id = ? AND ce.assessment != 'UNREVIEWED'""",
        (claim_id,),
    ).fetchall()
    support_sources = {row["source_id"] for row in rows if row["assessment"] == "SUPPORTS"}
    support_publishers = {
        (row["publisher"] or "").strip().casefold()
        for row in rows if row["assessment"] == "SUPPORTS" and (row["publisher"] or "").strip()
    }
    contradict_sources = {row["source_id"] for row in rows if row["assessment"] == "CONTRADICTS"}
    context_sources = {row["source_id"] for row in rows if row["assessment"] == "CONTEXT"}

    if contradict_sources:
        verdict = "DISPUTED"
    elif (len(support_sources) >= minimum_independent_sources
          and len(support_publishers) >= minimum_independent_sources):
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
        "supporting_publisher_count": len(support_publishers),
        "contradicting_source_count": len(contradict_sources),
        "context_source_count": len(context_sources),
        "minimum_independent_sources": minimum_independent_sources,
        "reviewer": reviewer,
        "automated_truth_determination": False,
    }


def withdraw_claim(connection: sqlite3.Connection, claim_id: str,
                   reviewer: str, reason: str) -> None:
    """Audibly exclude a non-material/invalid claim without deleting its history."""
    reviewer = (reviewer or "").strip()
    reason = (reason or "").strip()
    if not reviewer or not reason:
        raise ValueError("Reviewer and withdrawal reason are required")
    claim = connection.execute(
        "SELECT claim_text,verification_status FROM claims WHERE claim_id=?", (claim_id,)
    ).fetchone()
    if claim is None:
        raise KeyError(f"Unknown claim: {claim_id}")
    if claim["verification_status"] == "REJECTED":
        return
    connection.execute(
        "UPDATE claims SET verification_status='REJECTED' WHERE claim_id=?", (claim_id,)
    )
    connection.execute(
        """INSERT INTO audit_events (actor, action, target_type, target_id, details)
           VALUES (?, 'CLAIM_WITHDRAWN', 'claim', ?, ?)""",
        (reviewer, claim_id, f"reason={reason}; claim_text={claim['claim_text']}"),
    )
    connection.commit()


def story_fact_check_status(connection: sqlite3.Connection, story_id: str,
                            minimum_independent_sources: int = 2) -> dict:
    """Read-only readiness summary; all active claims must be supported."""
    claims = connection.execute(
        """SELECT claim_id, claim_text, verification_status FROM claims
           WHERE story_id=? ORDER BY claim_id""",
        (story_id,),
    ).fetchall()
    withdrawn_claims = [
        {"claim_id": claim["claim_id"], "claim_text": claim["claim_text"]}
        for claim in claims if claim["verification_status"] == "REJECTED"
    ]
    withdrawn_count = len(withdrawn_claims)
    claims = [claim for claim in claims if claim["verification_status"] != "REJECTED"]
    results = []
    for claim in claims:
        rows = connection.execute(
            """SELECT ce.source_id, ce.assessment, s.publisher
               FROM claim_evidence ce JOIN sources s ON s.source_id=ce.source_id
                 AND s.story_id=(SELECT story_id FROM claims WHERE claim_id=ce.claim_id)
               WHERE ce.claim_id=? AND ce.assessment != 'UNREVIEWED'""",
            (claim["claim_id"],),
        ).fetchall()
        supporting_sources = {r["source_id"] for r in rows if r["assessment"] == "SUPPORTS"}
        supporting_publishers = {
            (r["publisher"] or "").strip().casefold()
            for r in rows if r["assessment"] == "SUPPORTS" and (r["publisher"] or "").strip()
        }
        contradicting_sources = {r["source_id"] for r in rows if r["assessment"] == "CONTRADICTS"}
        verdict = claim["verification_status"]
        ready = (
            verdict == "SUPPORTED"
            and len(supporting_sources) >= minimum_independent_sources
            and len(supporting_publishers) >= minimum_independent_sources
            and not contradicting_sources
        )
        results.append({
            "claim_id": claim["claim_id"], "claim_text": claim["claim_text"],
            "verdict": verdict, "supporting_source_count": len(supporting_sources),
            "supporting_publisher_count": len(supporting_publishers),
            "contradicting_source_count": len(contradicting_sources),
            "ready": ready,
        })
    return {
        "story_id": story_id,
        "ready": bool(results) and all(item["ready"] for item in results),
        "claim_count": len(results),
        "withdrawn_claim_count": withdrawn_count,
        "withdrawn_claims": withdrawn_claims,
        "claims": results,
        "minimum_independent_publishers": minimum_independent_sources,
        "automated_truth_determination": False,
    }
