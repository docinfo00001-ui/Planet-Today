"""Non-destructive preview of stale, unverified memory records.

No records or audit events are deleted by this tool. Retention windows remain an
owner decision; this report exposes only aggregate counts and never payloads.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sqlite3

from planet_today.memory_store import connect_memory_store


ALLOWED_SCOPES = ("AGENT", "WORKFLOW", "TEAM", "TIMELINE")


def inspect_retention_candidates(
    connection: object, *, cutoff: str, scopes: list[str] | None = None,
) -> list[dict[str, object]]:
    """Count old UNVERIFIED leaf records; preserve validated and superseded history."""
    selected = list(scopes or ALLOWED_SCOPES)
    if not selected or any(scope not in ALLOWED_SCOPES for scope in selected):
        raise ValueError("At least one valid memory scope is required")
    placeholders = ",".join("?" for _ in selected)
    rows = connection.execute(
        f"""SELECT record.scope, record.trust_status, COUNT(*) AS candidate_count
            FROM memory_records AS record
            WHERE record.created_at < ?
              AND record.trust_status = 'UNVERIFIED'
              AND record.scope IN ({placeholders})
              AND NOT EXISTS (
                  SELECT 1 FROM memory_records AS successor
                  WHERE successor.supersedes_id = record.record_id
              )
            GROUP BY record.scope, record.trust_status
            ORDER BY record.scope, record.trust_status""",
        (cutoff, *selected),
    ).fetchall()
    return [
        {
            "scope": row["scope"],
            "trust_status": row["trust_status"],
            "candidate_count": int(row["candidate_count"]),
        }
        for row in rows
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        default=os.environ.get("PLANET_TODAY_MEMORY_DATABASE_URL", ""),
        help="Memory SQLite path or private PostgreSQL DSN",
    )
    parser.add_argument("--older-than-days", type=int, required=True)
    parser.add_argument(
        "--scope", action="append", choices=ALLOWED_SCOPES,
        help="Scope to inspect; may be repeated. Defaults to all scopes.",
    )
    args = parser.parse_args(argv)
    if not args.database:
        parser.error("--database or PLANET_TODAY_MEMORY_DATABASE_URL is required")
    if args.older_than_days < 1:
        parser.error("--older-than-days must be at least 1")

    from datetime import datetime, timedelta, timezone

    cutoff = (datetime.now(timezone.utc) - timedelta(days=args.older_than_days)).isoformat()
    store = connect_memory_store(args.database)
    try:
        report = inspect_retention_candidates(
            store.connection, cutoff=cutoff, scopes=args.scope
        )
        print(json.dumps({
            "mode": "DRY_RUN_ONLY",
            "cutoff_utc": cutoff,
            "scopes": args.scope or list(ALLOWED_SCOPES),
            "candidates": report,
            "total_candidates": sum(int(item["candidate_count"]) for item in report),
            "deleted_records": 0,
            "audit_events_deleted": 0,
            "note": "No data was changed. Owner policy approval and a separately reviewed deletion workflow are required before any purge.",
        }, ensure_ascii=False, sort_keys=True))
        return 0
    finally:
        store.connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
