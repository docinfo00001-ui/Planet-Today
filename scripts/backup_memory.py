"""CLI entry point for owner-scheduled memory snapshot backups and restores."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from planet_today.memory_store import MemoryStore, connect_memory_store


def verify_recent_memory_backup(
    backup_dir: str | Path, *, max_age_seconds: int = 108000,
    now: float | None = None,
) -> bool:
    """Verify the newest local snapshot is fresh and passes full restore validation."""
    if max_age_seconds < 0:
        raise ValueError("max_age_seconds cannot be negative")
    directory = Path(backup_dir)
    candidates = sorted(
        directory.glob("planet-today-memory-*.json"),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        return False
    latest = candidates[0]
    age = (time.time() if now is None else now) - latest.stat().st_mtime
    if age < 0 or age > max_age_seconds:
        return False

    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    try:
        MemoryStore(connection).restore_from(latest)
        return True
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error):
        return False
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        default=os.getenv("PLANET_TODAY_MEMORY_DATABASE_URL"),
        help="SQLite memory database path or PostgreSQL DSN (default: PLANET_TODAY_MEMORY_DATABASE_URL)",
    )
    parser.add_argument(
        "--output-dir",
        default=os.getenv("PLANET_TODAY_MEMORY_BACKUP_DIR", "backups/memory"),
        help="Directory for timestamped local snapshots",
    )
    parser.add_argument(
        "--restore",
        help="Restore from an existing snapshot file instead of creating a backup",
    )
    parser.add_argument(
        "--keep", type=int, default=14,
        help="Number of newest local snapshots to retain (default: 14)",
    )
    args = parser.parse_args(argv)
    if not args.database:
        parser.error("--database or PLANET_TODAY_MEMORY_DATABASE_URL is required")
    if args.keep < 1:
        parser.error("--keep must be at least 1")

    store = connect_memory_store(args.database)
    try:
        if args.restore:
            restored = store.restore_from(args.restore)
            print(json.dumps({
                "status": "RESTORED",
                "records_restored": restored,
                "snapshot_path": str(Path(args.restore)),
            }, ensure_ascii=False))
            return 0

        output_dir = Path(args.output_dir)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = output_dir / f"planet-today-memory-{timestamp}.json"
        store.backup_to(backup_path)
        if not verify_recent_memory_backup(output_dir, max_age_seconds=3600):
            raise RuntimeError("New memory backup failed verification; old snapshots were retained")
        snapshots = sorted(
            output_dir.glob("planet-today-memory-*.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for stale in snapshots[args.keep:]:
            stale.unlink(missing_ok=True)
        print(json.dumps({
            "status": "BACKED_UP",
            "backup_path": str(backup_path),
        }, ensure_ascii=False))
        return 0
    finally:
        store.connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
