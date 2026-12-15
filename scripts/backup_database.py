"""Verified SQLite backup helper; backup files are not an off-site disaster-recovery copy."""
from __future__ import annotations
import argparse
import os
import sqlite3
import time
from pathlib import Path

def verify_database(path: str | Path) -> bool:
    with sqlite3.connect(str(path)) as db:
        return db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

def create_verified_backup(database: str | Path, backup_dir: str | Path, *, keep: int = 14, now: int | None = None) -> Path:
    source=Path(database)
    if not source.is_file():
        raise FileNotFoundError(f"Database not found: {source}")
    if keep < 1:
        raise ValueError("keep must be at least 1")
    if not verify_database(source):
        raise RuntimeError("Source database integrity check failed")
    target_dir=Path(backup_dir)
    target_dir.mkdir(parents=True,exist_ok=True)
    stamp=int(time.time() if now is None else now)
    target=target_dir/f"planet-today-{stamp}.sqlite3"
    temp=target.with_suffix(target.suffix+".tmp")
    try:
        with sqlite3.connect(str(source)) as src, sqlite3.connect(str(temp)) as dst:
            src.backup(dst)
        if not verify_database(temp):
            raise RuntimeError("Backup integrity check failed")
        os.replace(temp,target)
    finally:
        if temp.exists():
            temp.unlink()
    backups=sorted(target_dir.glob("planet-today-*.sqlite3"),key=lambda p:p.stat().st_mtime,reverse=True)
    for old in backups[keep:]:
        old.unlink()
    return target

def verify_recent_backup(backup_dir: str | Path, *, max_age_seconds: int = 108000,
                         now: float | None = None) -> bool:
    """Return true only when the newest retained backup is recent and SQLite-valid."""
    if max_age_seconds < 1:
        raise ValueError("max_age_seconds must be at least 1")
    directory = Path(backup_dir)
    try:
        backups = list(directory.glob("planet-today-*.sqlite3"))
        if not backups:
            return False
        latest = max(backups, key=lambda path: path.stat().st_mtime)
        current_time = time.time() if now is None else now
        age = current_time - latest.stat().st_mtime
        if age < 0 or age > max_age_seconds:
            return False
        return verify_database(latest)
    except (OSError, sqlite3.Error):
        return False


def restore_verified_backup(backup: str | Path, destination: str | Path) -> Path:
    source=Path(backup)
    if not verify_database(source):
        raise RuntimeError("Backup integrity check failed; restore refused")
    target=Path(destination)
    target.parent.mkdir(parents=True,exist_ok=True)
    temp=target.with_suffix(target.suffix+".restore.tmp")
    try:
        with sqlite3.connect(str(source)) as src, sqlite3.connect(str(temp)) as dst:
            src.backup(dst)
        if not verify_database(temp):
            raise RuntimeError("Restored database integrity check failed")
        os.replace(temp,target)
    finally:
        if temp.exists():
            temp.unlink()
    return target

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--database",required=True)
    parser.add_argument("--backup-dir",required=True)
    parser.add_argument("--keep",type=int,default=14)
    args=parser.parse_args()
    print(create_verified_backup(args.database,args.backup_dir,keep=args.keep))
