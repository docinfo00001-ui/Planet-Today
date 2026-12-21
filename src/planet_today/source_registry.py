"""Manual feed registry and claim-evidence review workflow.

No source is assigned an automatic credibility score. Review decisions are
explicit human assessments and are recorded in the audit trail.
"""
from __future__ import annotations
from hashlib import sha256
import sqlite3
from urllib.parse import urlparse

FEED_STATUSES = {"UNREVIEWED", "REVIEWED", "RESTRICTED"}
EVIDENCE_ASSESSMENTS = {"UNREVIEWED", "SUPPORTS", "CONTRADICTS", "CONTEXT"}
CLAIM_DECISIONS = {"SUPPORTED", "DISPUTED", "REJECTED"}


def _id(prefix: str, value: str) -> str:
    return f"{prefix}_{sha256(value.encode('utf-8')).hexdigest()[:24]}"


def _http_url(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("URL is required")
    url = value.strip()
    parsed = urlparse(url)
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Feed URL contains an invalid port") from exc
    if (parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password
            or port not in (None, 443)):
        raise ValueError("Only standard-port HTTPS URLs without embedded credentials are accepted")
    return url


def register_feed(connection: sqlite3.Connection, publisher: str, feed_url: str) -> str:
    """Register an RSS feed for later manual review; new feeds are not trusted."""
    publisher = (publisher or "").strip()
    if not publisher:
        raise ValueError("Publisher is required")
    url = _http_url(feed_url)
    feed_id = _id("feed", url)
    connection.execute(
        "INSERT OR IGNORE INTO feed_registry (feed_id, publisher, feed_url) VALUES (?, ?, ?)",
        (feed_id, publisher, url),
    )
    connection.commit()
    return feed_id


def review_feed(connection: sqlite3.Connection, feed_id: str, status: str,
                reviewer: str, notes: str = "", active: bool = True) -> None:
    """Record a human source review; restricted feeds are deactivated."""
    if status not in {"REVIEWED", "RESTRICTED"}:
        raise ValueError("Feed review status must be REVIEWED or RESTRICTED")
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("Reviewer is required")
    if connection.execute("SELECT 1 FROM feed_registry WHERE feed_id = ?", (feed_id,)).fetchone() is None:
        raise KeyError(f"Unknown feed: {feed_id}")
    effective_active = int(bool(active) and status != "RESTRICTED")
    connection.execute(
        """UPDATE feed_registry SET status=?, active=?, review_notes=?,
           reviewed_by=?, reviewed_at=CURRENT_TIMESTAMP WHERE feed_id=?""",
        (status, effective_active, notes.strip(), reviewer, feed_id),
    )
    connection.execute(
        """INSERT INTO audit_events (actor, action, target_type, target_id, details)
           VALUES (?, 'FEED_REVIEWED', 'feed', ?, ?)""",
        (reviewer, feed_id, f"{status}; active={effective_active}; {notes.strip()}"),
    )
    connection.commit()


def list_feeds(connection: sqlite3.Connection, include_inactive: bool = True) -> list[sqlite3.Row]:
    """List registered feeds, newest first."""
    query = "SELECT * FROM feed_registry"
    if not include_inactive:
        query += " WHERE active = 1"
    return connection.execute(query + " ORDER BY created_at DESC, feed_id").fetchall()


def add_claim_evidence(connection: sqlite3.Connection, claim_id: str,
                       source_id: str, excerpt: str,
                       reviewer: str = "newsroom-editor") -> str:
    """Attach and audit a traceable excerpt from a collected source to a claim."""
    excerpt = (excerpt or "").strip()
    reviewer = (reviewer or "").strip()
    if not excerpt:
        raise ValueError("Evidence excerpt is required")
    if not reviewer:
        raise ValueError("Evidence collector is required")
    matching_source = connection.execute(
        """SELECT 1 FROM claims c JOIN sources s ON s.story_id=c.story_id
           WHERE c.claim_id=? AND s.source_id=?""",
        (claim_id, source_id),
    ).fetchone()
    if matching_source is None:
        raise ValueError("Evidence source must belong to the same story as the claim")
    evidence_id = _id("evidence", f"{claim_id}|{source_id}|{excerpt}")
    cursor = connection.execute(
        """INSERT OR IGNORE INTO claim_evidence
           (evidence_id, claim_id, source_id, excerpt) VALUES (?, ?, ?, ?)""",
        (evidence_id, claim_id, source_id, excerpt),
    )
    if cursor.rowcount:
        connection.execute(
            """INSERT INTO audit_events (actor, action, target_type, target_id, details)
               VALUES (?, 'CLAIM_EVIDENCE_ATTACHED', 'claim_evidence', ?, ?)""",
            (reviewer, evidence_id, f"claim_id={claim_id}; source_id={source_id}; excerpt={excerpt}"),
        )
    connection.commit()
    return evidence_id


def review_claim_evidence(connection: sqlite3.Connection, evidence_id: str,
                          assessment: str, reviewer: str) -> None:
    """Record a human assessment of one evidence excerpt."""
    if assessment not in {"SUPPORTS", "CONTRADICTS", "CONTEXT"}:
        raise ValueError("Invalid evidence assessment")
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("Reviewer is required")
    cursor = connection.execute(
        """UPDATE claim_evidence SET assessment=?, reviewer=?,
           reviewed_at=CURRENT_TIMESTAMP WHERE evidence_id=?""",
        (assessment, reviewer, evidence_id),
    )
    if cursor.rowcount != 1:
        connection.rollback()
        raise KeyError(f"Unknown evidence: {evidence_id}")
    connection.execute(
        """INSERT INTO audit_events (actor, action, target_type, target_id, details)
           VALUES (?, 'EVIDENCE_REVIEWED', 'claim_evidence', ?, ?)""",
        (reviewer, evidence_id, assessment),
    )
    connection.commit()


def decide_claim(connection: sqlite3.Connection, claim_id: str,
                 decision: str, reviewer: str) -> None:
    """Record a human claim decision after at least one evidence review."""
    if decision not in CLAIM_DECISIONS:
        raise ValueError("Invalid claim decision")
    reviewer = (reviewer or "").strip()
    if not reviewer:
        raise ValueError("Reviewer is required")
    if connection.execute("SELECT 1 FROM claims WHERE claim_id=?", (claim_id,)).fetchone() is None:
        raise KeyError(f"Unknown claim: {claim_id}")
    reviewed = connection.execute(
        """SELECT COUNT(*) FROM claim_evidence
           WHERE claim_id=? AND assessment != 'UNREVIEWED'""", (claim_id,)
    ).fetchone()[0]
    if reviewed == 0:
        raise ValueError("Claim cannot be decided before at least one evidence review")
    connection.execute(
        "UPDATE claims SET verification_status=? WHERE claim_id=?",
        (decision, claim_id),
    )
    connection.execute(
        """INSERT INTO audit_events (actor, action, target_type, target_id, details)
           VALUES (?, 'CLAIM_DECIDED', 'claim', ?, ?)""",
        (reviewer, claim_id, decision),
    )
    connection.commit()
