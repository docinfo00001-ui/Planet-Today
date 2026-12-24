"""Export payload-free memory audit events as an externally verifiable signed bundle.

The signing key must be supplied independently of the database and kept out of
source control, memory records, and exported bundles.
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_FORMAT = "planet-today-memory-audit-v1"


def _canonical_json(value: dict[str, Any]) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def _validate_key(key: bytes) -> None:
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError("Audit signing key must contain at least 32 bytes")


_AUDIT_QUERIES = {
    "access": "SELECT * FROM memory_access_audit ORDER BY occurred_at,event_id",
    "read": "SELECT * FROM memory_read_audit ORDER BY occurred_at,event_id",
}


def _rows(connection: Any, query_name: str) -> list[dict[str, Any]]:
    query = _AUDIT_QUERIES.get(query_name)
    if query is None:
        raise ValueError("Unsupported audit query")
    cursor = connection.execute(query)
    return [dict(row) for row in cursor.fetchall()]


def build_signed_audit_bundle(connection: Any, key: bytes) -> dict[str, Any]:
    """Build a deterministic HMAC-signed export containing audit metadata only."""
    _validate_key(key)
    body = {
        "format": _FORMAT,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "events": {
            "memory_access_audit": _rows(connection, "access"),
            "memory_read_audit": _rows(connection, "read"),
        },
    }
    digest = hmac.new(key, _canonical_json(body), hashlib.sha256).hexdigest()
    return {**body, "signature": {"algorithm": "HMAC-SHA256", "digest": digest}}


def verify_signed_audit_bundle(bundle: dict[str, Any], key: bytes) -> bool:
    """Verify a bundle's signature without connecting to its source database."""
    _validate_key(key)
    if not isinstance(bundle, dict):
        return False
    signature = bundle.get("signature")
    if not isinstance(signature, dict) or signature.get("algorithm") != "HMAC-SHA256":
        return False
    body = {name: value for name, value in bundle.items() if name != "signature"}
    expected = hmac.new(key, _canonical_json(body), hashlib.sha256).hexdigest()
    supplied = signature.get("digest")
    return isinstance(supplied, str) and hmac.compare_digest(expected, supplied)


def _load_key() -> bytes:
    encoded = os.environ.get("PLANET_TODAY_AUDIT_SIGNING_KEY_HEX", "").strip()
    if not encoded:
        raise ValueError("PLANET_TODAY_AUDIT_SIGNING_KEY_HEX is required")
    try:
        key = bytes.fromhex(encoded)
    except ValueError as exc:
        raise ValueError("Audit signing key must be valid hexadecimal") from exc
    _validate_key(key)
    return key


def _write_private(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    temporary = Path(temporary_name)
    try:
        if os.name != "nt":
            os.chmod(temporary, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        if os.name != "nt":
            os.chmod(path, 0o600)
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        finally:
            raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", help="SQLite path or PostgreSQL DSN")
    parser.add_argument("--output", help="Destination for a signed audit bundle")
    parser.add_argument("--verify", help="Verify an existing signed bundle")
    args = parser.parse_args(argv)
    try:
        key = _load_key()
        if args.verify:
            bundle = json.loads(Path(args.verify).read_text(encoding="utf-8"))
            if not verify_signed_audit_bundle(bundle, key):
                print("INVALID: audit bundle signature verification failed")
                return 1
            print("VALID: audit bundle signature verified")
            return 0
        if not args.database or not args.output:
            parser.error("--database and --output are required for export")
        from planet_today.memory_store import connect_memory_store

        store = connect_memory_store(args.database)
        try:
            bundle = build_signed_audit_bundle(store.connection, key)
        finally:
            store.connection.close()
        _write_private(Path(args.output), _canonical_json(bundle) + b"\n")
        print("Signed payload-free memory audit bundle exported")
        return 0
    except Exception as exc:
        # Driver errors can embed a DSN; never echo raw exception text to stdout.
        print(f"Audit export failed ({type(exc).__name__})")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
