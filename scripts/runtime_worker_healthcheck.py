"""Read-only runtime worker health probe."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from pathlib import Path


def check_worker_health(
    database_path: str,
    heartbeat_path: str,
    *,
    now: float | None = None,
    max_age_seconds: int = 45,
    max_consecutive_errors: int = 2,
) -> bool:
    now = time.time() if now is None else now
    try:
        database = Path(database_path)
        if not database.is_file():
            return False
        heartbeat = json.loads(Path(heartbeat_path).read_text(encoding="utf-8"))
        heartbeat_at = float(heartbeat["heartbeat_at"])
        consecutive_errors = int(heartbeat["consecutive_errors"])
        if heartbeat_at > now or now - heartbeat_at > max_age_seconds:
            return False
        if consecutive_errors > max_consecutive_errors:
            return False

        # A health probe must never create/migrate queue tables or mutate the
        # live database merely by checking it. Open SQLite explicitly read-only.
        database_uri = database.resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(database_uri, uri=True, timeout=5) as connection:
            integrity = connection.execute("PRAGMA quick_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                return False
            table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='runtime_tasks'"
            ).fetchone()
            if table is None:
                return False
            counts = dict(connection.execute(
                "SELECT status, COUNT(*) FROM runtime_tasks GROUP BY status"
            ).fetchall())
            failed_count = counts.get("FAILED", 0)
            expired_lease_count = connection.execute(
                """SELECT COUNT(*) FROM runtime_tasks
                   WHERE status='RUNNING' AND lease_until <= ?""",
                (now,),
            ).fetchone()[0]
            return failed_count == 0 and expired_lease_count == 0
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError,
            sqlite3.Error):
        return False


if __name__ == "__main__":
    database = os.environ.get("PLANET_TODAY_DB_PATH", "/data/planet_today.sqlite3")
    heartbeat = os.environ.get(
        "PLANET_TODAY_WORKER_HEARTBEAT", "/tmp/runtime-worker-heartbeat.json"
    )
    if not check_worker_health(database, heartbeat):
        print("UNHEALTHY: worker heartbeat is stale or runtime queue is degraded",
              file=sys.stderr)
        raise SystemExit(1)
    print("HEALTHY: worker heartbeat is fresh and runtime queue is healthy")
