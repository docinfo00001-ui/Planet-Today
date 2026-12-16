"""Runtime worker health probe: heartbeat freshness plus durable queue health."""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from planet_today.runtime_queue import RuntimeTaskStore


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
        if not Path(database_path).is_file():
            return False
        heartbeat = json.loads(Path(heartbeat_path).read_text(encoding="utf-8"))
        heartbeat_at = float(heartbeat["heartbeat_at"])
        consecutive_errors = int(heartbeat["consecutive_errors"])
        if heartbeat_at > now or now - heartbeat_at > max_age_seconds:
            return False
        if consecutive_errors > max_consecutive_errors:
            return False
        queue_health = RuntimeTaskStore(database_path).health(now=now)
        return queue_health["status"] == "HEALTHY"
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError, RuntimeError):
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
