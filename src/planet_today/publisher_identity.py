"""Human-evidenced publisher identity and ownership registry.

A verified identity is not automatically a verified editorially independent
publisher. Ownership-group comparisons are only as reliable as reviewed evidence.
"""
from __future__ import annotations
import json
import sqlite3
from hashlib import sha256
from urllib.parse import urlsplit


def _domain(value: str) -> str:
    raw = value.strip().lower()
    if "://" not in raw:
        raw = "https://" + raw
    parsed = urlsplit(raw)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Publisher domain must be an HTTPS hostname or URL")
    if parsed.port not in (None, 443):
        raise ValueError("Publisher domain must use standard HTTPS")
    return parsed.hostname.encode("idna").decode("ascii").lower()


def register_publisher(connection: sqlite3.Connection, canonical_name: str,
                       primary_domain: str) -> str:
    name = (canonical_name or "").strip()
    if not name:
        raise ValueError("Publisher canonical name is required")
    domain = _domain(primary_domain)
    pid = "publisher_" + sha256(domain.encode()).hexdigest()[:24]
    connection.execute(
        "INSERT OR IGNORE INTO publisher_identities(publisher_id,canonical_name,primary_domain) VALUES(?,?,?)",
        (pid, name, domain))
    connection.commit()
    return pid


def review_publisher_identity(connection: sqlite3.Connection, publisher_id: str,
                              decision: str, reviewer: str, evidence: list[str],
                              ownership_group: str | None = None, notes: str = "") -> None:
    if decision not in {"VERIFIED", "DISPUTED", "REJECTED"}:
        raise ValueError("Decision must be VERIFIED, DISPUTED, or REJECTED")
    reviewer = (reviewer or "").strip()
    evidence = [item.strip() for item in evidence if isinstance(item, str) and item.strip()]
    if not reviewer:
        raise ValueError("Named reviewer is required")
    if decision == "VERIFIED" and not evidence:
        raise ValueError("Verified identity requires at least one evidence reference")
    row = connection.execute("SELECT 1 FROM publisher_identities WHERE publisher_id=?",
                             (publisher_id,)).fetchone()
    if row is None:
        raise KeyError(f"Unknown publisher: {publisher_id}")
    connection.execute(
        """UPDATE publisher_identities SET identity_status=?,ownership_group=?,evidence_json=?,
           reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP,review_notes=? WHERE publisher_id=?""",
        (decision, (ownership_group or "").strip() or None,
         json.dumps(evidence, ensure_ascii=False), reviewer, notes.strip(), publisher_id))
    connection.execute(
        """INSERT INTO audit_events(actor,action,target_type,target_id,details)
           VALUES(?,'PUBLISHER_IDENTITY_REVIEWED','publisher',?,?)""",
        (reviewer, publisher_id,
         f"{decision}; ownership_group={ownership_group or 'UNKNOWN'}; evidence_count={len(evidence)}"))
    connection.commit()


def list_publisher_identities(connection: sqlite3.Connection) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM publisher_identities ORDER BY canonical_name,primary_domain").fetchall()
    return [{**dict(row), "evidence": json.loads(row["evidence_json"])} for row in rows]


def compare_publisher_independence(connection: sqlite3.Connection, publisher_ids: list[str]) -> dict:
    """Report ownership-group separation only for manually verified identities."""
    if len(set(publisher_ids)) != len(publisher_ids):
        raise ValueError("Publisher IDs must be distinct")
    if not publisher_ids:
        return {"status": "UNVERIFIED", "independent_groups": [], "unknown_publishers": []}
    placeholders = ",".join("?" for _ in publisher_ids)
    rows = connection.execute(
        f"SELECT publisher_id,canonical_name,identity_status,ownership_group "
        f"FROM publisher_identities WHERE publisher_id IN ({placeholders})", publisher_ids
    ).fetchall()
    by_id = {row["publisher_id"]: row for row in rows}
    unknown = [pid for pid in publisher_ids if pid not in by_id or by_id[pid]["identity_status"] != "VERIFIED"
               or not by_id[pid]["ownership_group"]]
    if unknown:
        return {"status": "UNVERIFIED", "independent_groups": [], "unknown_publishers": unknown,
                "note": "Identity or ownership group lacks human-reviewed evidence."}
    groups = sorted({by_id[pid]["ownership_group"] for pid in publisher_ids})
    return {"status": "OWNERSHIP_GROUPS_DISTINCT" if len(groups) == len(publisher_ids)
            else "SHARED_OWNERSHIP_DETECTED",
            "independent_groups": groups, "unknown_publishers": [],
            "note": "Distinct recorded ownership groups do not prove editorial independence or independent reporting."}
