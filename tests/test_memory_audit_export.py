import json
import sqlite3

import pytest

from planet_today.memory_store import MemoryStore
from scripts.export_memory_audit import (
    build_signed_audit_bundle,
    verify_signed_audit_bundle,
)


def _audit_store():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    store = MemoryStore(connection)
    store.put(
        scope="TEAM",
        payload={"private_note": "must never be exported"},
        provenance={"source": "owner-decision"},
        created_by="owner",
        trust_status="OWNER_APPROVED",
    )
    store.grant_read(scope="TEAM", requester_role="scriptwriter", granted_by="owner")
    store.read_authorized(
        scope="TEAM",
        requester_agent_id="scriptwriter",
        requester_role="scriptwriter",
    )
    return connection


def test_signed_audit_export_contains_audit_metadata_but_no_memory_payload():
    connection = _audit_store()
    key = b"a" * 32

    bundle = build_signed_audit_bundle(connection, key)

    assert verify_signed_audit_bundle(bundle, key) is True
    encoded = json.dumps(bundle, sort_keys=True)
    assert "GRANT" in encoded
    assert "ALLOWED" in encoded
    assert "must never be exported" not in encoded
    assert "private_note" not in encoded
    connection.close()


def test_signed_audit_export_rejects_tampered_event():
    connection = _audit_store()
    key = b"b" * 32
    bundle = build_signed_audit_bundle(connection, key)
    bundle["events"]["memory_read_audit"][0]["outcome"] = "DENIED"

    assert verify_signed_audit_bundle(bundle, key) is False
    connection.close()


def test_signed_audit_export_rejects_wrong_signing_key():
    connection = _audit_store()
    bundle = build_signed_audit_bundle(connection, b"c" * 32)

    assert verify_signed_audit_bundle(bundle, b"d" * 32) is False
    connection.close()


@pytest.mark.parametrize("key", [b"short", b"", "not-bytes"])
def test_signed_audit_export_requires_at_least_32_byte_key(key):
    connection = _audit_store()
    with pytest.raises(ValueError, match="32 bytes"):
        build_signed_audit_bundle(connection, key)
    connection.close()
