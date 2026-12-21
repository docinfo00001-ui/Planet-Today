"""Durable, scoped newsroom memory backed by SQLite.

This module is a first local-runtime implementation. SQLite is suitable for a
single-node deployment; multi-worker/cloud operation still requires a shared
PostgreSQL-backed repository and synchronization service.
"""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

MEMORY_SCOPES = {"AGENT", "WORKFLOW", "TEAM", "TIMELINE"}
TRUST_STATUSES = {"OWNER_APPROVED", "VALIDATED", "UNVERIFIED", "SYSTEM"}
_SECRET_KEY = re.compile(
    r"(api[_-]?key|access[_-]?token|refresh[_-]?token|password|passwd|"
    r"client[_-]?secret|private[_-]?key|authorization|bearer)", re.I
)
_SECRET_VALUE = re.compile(
    r"(?i)(?:bearer\s+[a-z0-9._~+/=-]{12,}|"
    r"(?:sk-[a-z0-9]{16,}|gh[pousr]_[a-z0-9]{16,})|"
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)"
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _reject_secrets(value: Any, path: str = "payload") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if _SECRET_KEY.search(str(key)):
                raise ValueError(f"Secret-like field is not allowed in memory: {path}.{key}")
            _reject_secrets(child, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            _reject_secrets(child, f"{path}[{index}]")
    elif isinstance(value, str) and _SECRET_VALUE.search(value):
        raise ValueError(f"Secret-like value is not allowed in memory: {path}")


def initialize_memory_schema(connection: sqlite3.Connection) -> None:
    """Create versioned memory storage and indexes without altering newsroom tables."""
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript("""
    CREATE TABLE IF NOT EXISTS memory_records (
        record_id TEXT PRIMARY KEY,
        scope TEXT NOT NULL CHECK (scope IN ('AGENT','WORKFLOW','TEAM','TIMELINE')),
        namespace TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        provenance_json TEXT NOT NULL,
        trust_status TEXT NOT NULL CHECK
          (trust_status IN ('OWNER_APPROVED','VALIDATED','UNVERIFIED','SYSTEM')),
        schema_version INTEGER NOT NULL CHECK (schema_version > 0),
        created_at TEXT NOT NULL,
        created_by TEXT NOT NULL,
        supersedes_id TEXT,
        FOREIGN KEY (supersedes_id) REFERENCES memory_records(record_id)
    );
    CREATE INDEX IF NOT EXISTS idx_memory_scope_namespace_time
      ON memory_records(scope, namespace, created_at);
    CREATE INDEX IF NOT EXISTS idx_memory_supersedes
      ON memory_records(supersedes_id);
    CREATE TABLE IF NOT EXISTS memory_read_grants (
        scope TEXT NOT NULL CHECK (scope IN ('WORKFLOW','TEAM','TIMELINE')),
        namespace TEXT NOT NULL,
        requester_role TEXT NOT NULL,
        granted_by TEXT NOT NULL,
        granted_at TEXT NOT NULL,
        PRIMARY KEY(scope, namespace, requester_role)
    );
    """)
    connection.commit()


class MemoryStore:
    """Append-oriented four-scope memory with namespace isolation."""

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        initialize_memory_schema(connection)

    @staticmethod
    def namespace_for(scope: str, owner_id: str | None = None) -> str:
        if scope not in MEMORY_SCOPES:
            raise ValueError(f"Unsupported memory scope: {scope}")
        if scope == "AGENT":
            if not owner_id or not owner_id.strip():
                raise ValueError("AGENT memory requires agent_id")
            return f"agent:{owner_id}"
        if scope == "WORKFLOW":
            if not owner_id or not owner_id.strip():
                raise ValueError("WORKFLOW memory requires workflow_id")
            return f"workflow:{owner_id}"
        if owner_id:
            raise ValueError(f"{scope} memory uses its shared namespace")
        return "team:newsroom" if scope == "TEAM" else "timeline:global"

    def put(
        self, *, scope: str, payload: dict[str, Any], provenance: dict[str, Any],
        created_by: str, owner_id: str | None = None,
        trust_status: str = "UNVERIFIED", schema_version: int = 1,
    ) -> str:
        if trust_status not in TRUST_STATUSES:
            raise ValueError(f"Unsupported trust status: {trust_status}")
        if not created_by.strip():
            raise ValueError("created_by is required")
        if not isinstance(payload, dict) or not isinstance(provenance, dict):
            raise TypeError("payload and provenance must be objects")
        if not provenance:
            raise ValueError("provenance is required")
        if schema_version < 1:
            raise ValueError("schema_version must be positive")
        _reject_secrets(payload)
        _reject_secrets(provenance, "provenance")
        namespace = self.namespace_for(scope, owner_id)
        record_id = str(uuid.uuid4())
        self.connection.execute(
            """INSERT INTO memory_records
            (record_id,scope,namespace,payload_json,provenance_json,trust_status,
             schema_version,created_at,created_by)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (record_id, scope, namespace,
             json.dumps(payload, ensure_ascii=False, sort_keys=True),
             json.dumps(provenance, ensure_ascii=False, sort_keys=True),
             trust_status, schema_version, _utc_now(), created_by),
        )
        self.connection.commit()
        return record_id

    def get_agent_memory(self, *, agent_id: str, requester_agent_id: str) -> list[dict[str, Any]]:
        """An agent can read only its own private namespace via this API."""
        if agent_id != requester_agent_id:
            raise PermissionError("Agents cannot read another agent's private memory")
        return self._list("AGENT", f"agent:{agent_id}")

    def list_scope(self, *, scope: str, owner_id: str | None = None) -> list[dict[str, Any]]:
        """Owner/service-level retrieval; callers must enforce application authorization."""
        namespace = self.namespace_for(scope, owner_id)
        return self._list(scope, namespace)

    def grant_read(
        self, *, scope: str, requester_role: str, granted_by: str,
        owner_id: str | None = None,
    ) -> None:
        """Owner-authorized role grant for shared scopes; never grants private agent memory."""
        if scope == "AGENT":
            raise PermissionError("Private agent memory cannot be shared through role grants")
        if scope not in {"WORKFLOW", "TEAM", "TIMELINE"}:
            raise ValueError(f"Unsupported shared scope: {scope}")
        if granted_by != "owner":
            raise PermissionError("Only the newsroom owner may grant shared memory access")
        if not requester_role or not requester_role.strip():
            raise ValueError("requester_role is required")
        namespace = self.namespace_for(scope, owner_id)
        self.connection.execute(
            """INSERT INTO memory_read_grants
               (scope,namespace,requester_role,granted_by,granted_at)
               VALUES (?,?,?,?,?)
               ON CONFLICT(scope,namespace,requester_role) DO UPDATE SET
                 granted_by=excluded.granted_by, granted_at=excluded.granted_at""",
            (scope, namespace, requester_role, granted_by, _utc_now()),
        )
        self.connection.commit()

    def read_authorized(
        self, *, scope: str, requester_agent_id: str,
        requester_role: str, owner_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Apply namespace isolation and explicit role grants before retrieval."""
        if not requester_agent_id or not requester_role:
            raise PermissionError("Authenticated agent identity and role are required")
        namespace = self.namespace_for(scope, owner_id)
        if scope == "AGENT":
            if owner_id != requester_agent_id:
                raise PermissionError("Agents cannot read another agent's private memory")
            return self._list(scope, namespace)
        grant = self.connection.execute(
            """SELECT 1 FROM memory_read_grants
               WHERE scope=? AND namespace=? AND requester_role=?""",
            (scope, namespace, requester_role),
        ).fetchone()
        if grant is None:
            raise PermissionError("No owner-approved memory read grant for this role")
        return self._list(scope, namespace)

    def _list(self, scope: str, namespace: str) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """SELECT * FROM memory_records WHERE scope=? AND namespace=?
               ORDER BY created_at, rowid""", (scope, namespace)
        ).fetchall()
        return [{
            "record_id": row["record_id"], "scope": row["scope"],
            "namespace": row["namespace"],
            "payload": json.loads(row["payload_json"]),
            "provenance": json.loads(row["provenance_json"]),
            "trust_status": row["trust_status"],
            "schema_version": row["schema_version"],
            "created_at": row["created_at"], "created_by": row["created_by"],
            "supersedes_id": row["supersedes_id"],
        } for row in rows]

    def supersede(
        self, *, record_id: str, payload: dict[str, Any], provenance: dict[str, Any],
        created_by: str, trust_status: str = "UNVERIFIED",
    ) -> str:
        """Append a correction that points to the prior record; never edits history."""
        row = self.connection.execute(
            "SELECT scope, namespace FROM memory_records WHERE record_id=?", (record_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown memory record: {record_id}")
        _reject_secrets(payload)
        _reject_secrets(provenance, "provenance")
        if not provenance or not created_by.strip():
            raise ValueError("provenance and created_by are required")
        if trust_status not in TRUST_STATUSES:
            raise ValueError(f"Unsupported trust status: {trust_status}")
        new_id = str(uuid.uuid4())
        self.connection.execute(
            """INSERT INTO memory_records
            (record_id,scope,namespace,payload_json,provenance_json,trust_status,
             schema_version,created_at,created_by,supersedes_id)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (new_id, row["scope"], row["namespace"],
             json.dumps(payload, ensure_ascii=False, sort_keys=True),
             json.dumps(provenance, ensure_ascii=False, sort_keys=True),
             trust_status, 1, _utc_now(), created_by, record_id),
        )
        self.connection.commit()
        return new_id
