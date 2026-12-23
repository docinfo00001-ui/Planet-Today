"""Prepare verified encrypted copies of local backups for an owner-selected off-device folder.

This utility never uploads data. Point --destination at a separately synced folder,
mounted network share, or removable drive after confirming its ownership and policy.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
import time
from pathlib import Path

from scripts.encrypt_backup import _load_key, decrypt_backup, encrypt_backup


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verified_copy(source: Path, encrypted: Path, key: bytes, staging: Path) -> bool:
    encrypt_backup(source, encrypted, key)
    plaintext = staging / f"{encrypted.name}.verify"
    try:
        decrypt_backup(encrypted, plaintext, key)
        return _sha256(source) == _sha256(plaintext)
    finally:
        plaintext.unlink(missing_ok=True)


def prepare_offsite_backups(
    source_directories: list[str | Path],
    destination_directory: str | Path,
    *,
    keep: int = 14,
) -> dict[str, int]:
    """Encrypt and decrypt-verify snapshots; prune only verified encrypted copies."""
    if keep < 1:
        raise ValueError("keep must be at least 1")
    sources = [Path(item).resolve() for item in source_directories]
    destination = Path(destination_directory).resolve()
    if not sources:
        raise ValueError("At least one source directory is required")
    for source in sources:
        if not source.is_dir():
            raise ValueError(f"Backup source directory does not exist: {source}")
        if destination == source or source in destination.parents:
            raise ValueError("Encrypted destination must not be inside a source directory")

    source_files = [
        (source_dir, source)
        for source_dir in sources
        for source in sorted(source_dir.iterdir())
        if source.is_file() and not source.is_symlink()
    ]
    if not source_files:
        return {"encrypted": 0, "verified": 0, "retained": len(list(destination.glob("*.enc")))}

    targets = [
        f"{source_dir.name}--{source.name}.enc"
        for source_dir, source in source_files
    ]
    if len(targets) != len(set(targets)):
        raise ValueError("Backup source names collide in encrypted destination")

    key = _load_key()
    destination.mkdir(parents=True, exist_ok=True)
    encrypted_count = 0
    verified_count = 0

    with tempfile.TemporaryDirectory(prefix="pt-backup-verify-") as temp:
        staging = Path(temp)
        if os.name != "nt":
            os.chmod(staging, 0o700)
        for (source_dir, source), target_name in zip(source_files, targets):
            target = destination / target_name
            if not _verified_copy(source, target, key, staging):
                raise RuntimeError(f"Encrypted backup verification failed for {source.name}")
            encrypted_count += 1
            verified_count += 1

    retained_count = 0
    for prefix in sorted({f"{source_dir.name}--" for source_dir in sources}):
        retained = sorted(
            destination.glob(f"{prefix}*.enc"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        for stale in retained[keep:]:
            stale.unlink(missing_ok=True)
        retained_count += min(len(retained), keep)
    return {
        "encrypted": encrypted_count,
        "verified": verified_count,
        "retained": retained_count,
    }


def verify_offsite_backup_directory(
    destination_directory: str | Path,
    *,
    max_age_seconds: int = 108000,
    now: float | None = None,
    required_prefixes: list[str] | None = None,
) -> bool:
    """Verify freshness and AEAD authentication for every required backup category."""
    if max_age_seconds < 0:
        raise ValueError("max_age_seconds cannot be negative")
    destination = Path(destination_directory)
    prefixes = required_prefixes or [""]
    key = _load_key()
    with tempfile.TemporaryDirectory(prefix="pt-offsite-health-") as temp:
        staging = Path(temp)
        if os.name != "nt":
            os.chmod(staging, 0o700)
        for index, prefix in enumerate(prefixes):
            candidates = sorted(
                destination.glob(f"{prefix}*.enc"),
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            )
            if not candidates:
                return False
            latest = candidates[0]
            age = (time.time() if now is None else now) - latest.stat().st_mtime
            if age < 0 or age > max_age_seconds:
                return False
            plaintext = staging / f"healthcheck-{index}.tmp"
            try:
                decrypt_backup(latest, plaintext, key)
            except (OSError, ValueError):
                return False
            finally:
                plaintext.unlink(missing_ok=True)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", action="append")
    parser.add_argument("--destination", required=True)
    parser.add_argument("--keep", type=int, default=14)
    parser.add_argument("--verify-only", action="store_true")
    parser.add_argument("--max-age-seconds", type=int, default=108000)
    args = parser.parse_args(argv)
    try:
        if args.verify_only:
            valid = verify_offsite_backup_directory(
                args.destination, max_age_seconds=args.max_age_seconds
            )
            print("Encrypted offsite backup is fresh and authenticated" if valid else "Encrypted offsite backup is missing, stale, or invalid")
            return 0 if valid else 1
        if not args.source_dir:
            parser.error("--source-dir is required unless --verify-only is used")
        report = prepare_offsite_backups(args.source_dir, args.destination, keep=args.keep)
        print(
            "Encrypted and restore-verified backup copies: "
            f"{report['verified']}; retained encrypted copies: {report['retained']}"
        )
        return 0
    except Exception as exc:
        print(f"Offsite backup operation failed ({type(exc).__name__})")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
