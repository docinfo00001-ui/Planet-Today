"""CLI entry point for owner-scheduled memory snapshot backups and restores."""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from planet_today.memory_store import connect_memory_store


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
    args = parser.parse_args(argv)
    if not args.database:
        parser.error("--database or PLANET_TODAY_MEMORY_DATABASE_URL is required")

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
        print(json.dumps({
            "status": "BACKED_UP",
            "backup_path": str(backup_path),
        }, ensure_ascii=False))
        return 0
    finally:
        store.connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
