"""Durable, scoped newsroom memory with SQLite and PostgreSQL backends.

SQLite supports local single-node use. PostgreSQL provides shared visibility
across worker connections; production DSN provisioning and operations remain
deployment responsibilities.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
import sqlite3
import shlex
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlsplit

MEMORY_SCOPES = {"AGENT", "WORKFLOW", "TEAM", "TIMELINE"}
TRUST_STATUSES = {"OWNER_APPROVED", "VALIDATED", "UNVERIFIED", "SYSTEM"}
_SECRET_KEY = re.compile(
    r"(api[_-]?key|access[_-]?token|refresh[_-]?token|auth[_-]?token|token|"
    r"password|passwd|secret|credential|private[_-]?key|authorization|bearer)", re.I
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


class PostgresConnectionAdapter:
    """Small DB-API adapter so MemoryStore can retain qmark SQL across drivers."""

    dialect = "postgresql"

    def __init__(self, dsn: str):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError(
                "PostgreSQL memory requires psycopg; install the project's runtime dependencies"
            ) from exc
        self._connection = psycopg.connect(dsn, row_factory=dict_row)

    def execute(self, sql: str, parameters: tuple[Any, ...] = ()):
        return self._connection.execute(sql.replace("?", "%s"), parameters)

    def executescript(self, script: str) -> None:
        for statement in script.split(";"):
            if statement.strip():
                self._connection.execute(statement)

    def commit(self) -> None:
        self._connection.commit()

    def rollback(self) -> None:
        self._connection.rollback()

    def close(self) -> None:
        self._connection.close()


def _is_local_postgres_host(host: str) -> bool:
    value = host.strip().strip("[]").lower()
    if value == "localhost" or value.startswith("/"):
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def _validate_postgres_tls(database_url: str) -> None:
    """Require hostname-verifying TLS for PostgreSQL hosts outside the local runtime."""
    if "://" in database_url:
        parsed = urlsplit(database_url)
        options = dict(parse_qsl(parsed.query, keep_blank_values=True))
        host = parsed.hostname or ""
        hostaddr = options.get("hostaddr", "")
        sslmode = options.get("sslmode", "").lower()
    else:
        options = {}
        for token in shlex.split(database_url):
            if "=" in token:
                key, value = token.split("=", 1)
                options[key.lower()] = value
        host = options.get("host", "")
        hostaddr = options.get("hostaddr", "")
        sslmode = options.get("sslmode", "").lower()

    hosts = [part for value in (host, hostaddr) for part in value.split(",") if part]
    is_remote = any(not _is_local_postgres_host(value) for value in hosts)
    if is_remote and sslmode != "verify-full":
        raise ValueError(
            "Remote PostgreSQL memory DSNs must set sslmode=verify-full "
            "and trust the server certificate before connecting"
        )


def _is_ephemeral_sqlite_url(database_url: str) -> bool:
    value = database_url.strip().lower()
    return (
        value.startswith(":memory:")
        or value.startswith("file::memory:")
        or (value.startswith("file:") and "mode=memory" in value)
        or value.startswith("sqlite:///:memory:")
        or value.startswith("sqlite://:memory:")
    )


def connect_memory_store(database_url: str) -> "MemoryStore":
    """Create a memory store using PostgreSQL URLs or a local SQLite path."""
    if not isinstance(database_url, str) or not database_url.strip():
        raise ValueError("A database URL or SQLite path is required")
    database_url = database_url.strip()
    if _is_ephemeral_sqlite_url(database_url):
        raise ValueError("Memory storage must use a durable database, not an ephemeral in-memory SQLite database")
    if database_url.lower().startswith(("postgres://", "postgresql://")):
        _validate_postgres_tls(database_url)
        connection = PostgresConnectionAdapter(database_url)
    else:
        connection = sqlite3.connect(database_url, check_same_thread=False)
        connection.row_factory = sqlite3.Row
    return MemoryStore(connection)


def initialize_memory_schema(connection: Any) -> None:
    """Create versioned memory storage and indexes without altering newsroom tables."""
    dialect = getattr(connection, "dialect", "sqlite")
    if dialect == "sqlite":
        connection.execute("PRAGMA foreign_keys = ON")
    schema_sql = """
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
    """
    connection.execute("""
        CREATE TABLE IF NOT EXISTS memory_schema_migrations (
            component TEXT NOT NULL,
            version INTEGER NOT NULL CHECK(version > 0),
            migration_name TEXT NOT NULL,
            checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL,
            PRIMARY KEY(component, version)
        )
    """)
    if dialect == "postgresql":
        # Serialize first-time initialization so parallel workers cannot race the ledger.
        connection.execute("SELECT pg_advisory_xact_lock(?)", (731904221,))
    audit_sql = """
    CREATE TABLE IF NOT EXISTS memory_access_audit (
        event_id TEXT PRIMARY KEY,
        action TEXT NOT NULL CHECK (action IN ('GRANT','REVOKE')),
        actor TEXT NOT NULL,
        scope TEXT NOT NULL CHECK (scope IN ('WORKFLOW','TEAM','TIMELINE')),
        namespace TEXT NOT NULL,
        requester_role TEXT NOT NULL,
        occurred_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_memory_access_audit_scope_time
      ON memory_access_audit(scope, namespace, occurred_at);
    """
    read_audit_sql = """
    CREATE TABLE IF NOT EXISTS memory_read_audit (
        event_id TEXT PRIMARY KEY,
        scope TEXT NOT NULL CHECK (scope IN ('AGENT','WORKFLOW','TEAM','TIMELINE')),
        namespace TEXT NOT NULL,
        requester_agent_id TEXT NOT NULL,
        requester_role TEXT NOT NULL,
        outcome TEXT NOT NULL CHECK (outcome IN ('ALLOWED','DENIED','ERROR')),
        reason TEXT NOT NULL CHECK (reason IN (
          'PRIVATE_OWNER','PRIVATE_NAMESPACE_MISMATCH','OWNER_GRANT',
          'NO_OWNER_GRANT','MISSING_IDENTITY','ADMIN_OWNER',
          'ADMIN_MEMORY_SERVICE','ADMIN_SCOPE_FORBIDDEN','STORAGE_ERROR'
        )),
        record_count INTEGER NOT NULL CHECK (record_count >= 0),
        occurred_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_memory_read_audit_scope_time
      ON memory_read_audit(scope, namespace, occurred_at);
    CREATE INDEX IF NOT EXISTS idx_memory_read_audit_requester_time
      ON memory_read_audit(requester_agent_id, requester_role, occurred_at);
    """
    migrations = (
        (1, "four_scope_memory_baseline", schema_sql),
        (2, "shared_memory_access_audit", audit_sql),
        (3, "memory_read_attempt_audit", read_audit_sql),
    )
    for version, name, migration_sql in migrations:
        checksum = hashlib.sha256(migration_sql.encode("utf-8")).hexdigest()
        existing = connection.execute(
            "SELECT checksum FROM memory_schema_migrations "
            "WHERE component='planet_today_memory' AND version=?",
            (version,),
        ).fetchone()
        if existing and existing["checksum"] != checksum:
            raise RuntimeError(
                f"Memory migration checksum mismatch: planet_today_memory v{version}"
            )
        connection.executescript(migration_sql)
        if existing is None:
            connection.execute(
                """INSERT INTO memory_schema_migrations
                   (component,version,migration_name,checksum,applied_at)
                   VALUES ('planet_today_memory',?,?,?,?)""",
                (version, name, checksum, _utc_now()),
            )
        connection.commit()


class MemoryStore:
    """Append-oriented four-scope memory with namespace isolation."""

    def __init__(self, connection: Any):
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

    def put_agent_memory(
        self, *, agent_id: str, created_by: str,
        payload: dict[str, Any], provenance: dict[str, Any],
        trust_status: str = "UNVERIFIED", schema_version: int = 1,
    ) -> str:
        """Agent-facing write API: identity is bound to its own private namespace."""
        if not agent_id or created_by != agent_id:
            raise PermissionError("An agent may write only to its own private memory")
        return self.put(
            scope="AGENT", owner_id=agent_id, payload=payload,
            provenance=provenance, created_by=created_by,
            trust_status=trust_status, schema_version=schema_version,
        )

    def get_agent_memory(self, *, agent_id: str, requester_agent_id: str) -> list[dict[str, Any]]:
        """Guard and audit private reads; caller IDs must come from the trusted agent registry."""
        if not isinstance(agent_id, str) or not agent_id.strip():
            self._record_read_attempt(
                scope="AGENT", namespace="agent:<missing>",
                requester_agent_id="<missing>", requester_role="<missing>",
                outcome="DENIED", reason="MISSING_IDENTITY", record_count=0,
            )
            raise PermissionError("Agent identity is required")
        if not isinstance(requester_agent_id, str) or not requester_agent_id.strip():
            self._record_read_attempt(
                scope="AGENT", namespace=f"agent:{agent_id}",
                requester_agent_id="<missing>", requester_role="<missing>",
                outcome="DENIED", reason="MISSING_IDENTITY", record_count=0,
            )
            raise PermissionError("Agent identity is required")
        return self.read_authorized(
            scope="AGENT", owner_id=agent_id,
            requester_agent_id=requester_agent_id,
            requester_role=requester_agent_id,
        )

    def _record_read_attempt(
        self, *, scope: str, namespace: str, requester_agent_id: str,
        requester_role: str, outcome: str, reason: str, record_count: int,
    ) -> None:
        self.connection.execute(
            """INSERT INTO memory_read_audit
               (event_id,scope,namespace,requester_agent_id,requester_role,
                outcome,reason,record_count,occurred_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()), scope, namespace,
             requester_agent_id[:128], requester_role[:128],
             outcome, reason, max(0, int(record_count)), _utc_now()),
        )
        self.connection.commit()

    def list_scope(self, *, scope: str, owner_id: str | None = None,
                   actor: str | None = None) -> list[dict[str, Any]]:
        """Privileged administrative retrieval; agent callers must use read_authorized."""
        namespace = self.namespace_for(scope, owner_id)
        if actor not in {"owner", "memory-service"}:
            self._record_read_attempt(
                scope=scope, namespace=namespace,
                requester_agent_id=actor if isinstance(actor, str) else "<missing>",
                requester_role=actor if isinstance(actor, str) else "<missing>",
                outcome="DENIED", reason="ADMIN_SCOPE_FORBIDDEN", record_count=0,
            )
            raise PermissionError("Administrative memory listing requires owner/service identity")
        try:
            records = self._list(scope, namespace)
        except Exception:
            self._record_read_attempt(
                scope=scope, namespace=namespace,
                requester_agent_id=actor, requester_role=actor,
                outcome="ERROR", reason="STORAGE_ERROR", record_count=0,
            )
            raise
        self._record_read_attempt(
            scope=scope, namespace=namespace, requester_agent_id=actor,
            requester_role=actor, outcome="ALLOWED",
            reason="ADMIN_OWNER" if actor == "owner" else "ADMIN_MEMORY_SERVICE",
            record_count=len(records),
        )
        return records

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
        self.connection.execute(
            """INSERT INTO memory_access_audit
               (event_id,action,actor,scope,namespace,requester_role,occurred_at)
               VALUES (?,?,?,?,?,?,?)""",
            (str(uuid.uuid4()), "GRANT", "owner", scope, namespace,
             requester_role, _utc_now()),
        )
        self.connection.commit()

    def revoke_read(
        self, *, scope: str, requester_role: str, revoked_by: str,
        owner_id: str | None = None,
    ) -> bool:
        """Revoke a shared-scope role grant; return False when no grant existed."""
        if scope == "AGENT":
            raise PermissionError("Private agent memory cannot be revoked through shared grants")
        if scope not in {"WORKFLOW", "TEAM", "TIMELINE"}:
            raise ValueError(f"Unsupported shared scope: {scope}")
        if revoked_by != "owner":
            raise PermissionError("Only the newsroom owner may revoke shared memory access")
        if not isinstance(requester_role, str) or not requester_role.strip():
            raise ValueError("requester_role is required")
        namespace = self.namespace_for(scope, owner_id)
        cursor = self.connection.execute(
            """DELETE FROM memory_read_grants
               WHERE scope=? AND namespace=? AND requester_role=?""",
            (scope, namespace, requester_role),
        )
        if cursor.rowcount > 0:
            self.connection.execute(
                """INSERT INTO memory_access_audit
                   (event_id,action,actor,scope,namespace,requester_role,occurred_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (str(uuid.uuid4()), "REVOKE", "owner", scope, namespace,
                 requester_role, _utc_now()),
            )
        self.connection.commit()
        return cursor.rowcount > 0

    def read_authorized(
        self, *, scope: str, requester_agent_id: str,
        requester_role: str, owner_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Audit every authorized/denied read without recording memory payloads."""
        namespace = self.namespace_for(scope, owner_id)
        valid_identity = (
            isinstance(requester_agent_id, str) and bool(requester_agent_id.strip())
            and isinstance(requester_role, str) and bool(requester_role.strip())
        )
        audit_agent = requester_agent_id if isinstance(requester_agent_id, str) else "<invalid>"
        audit_role = requester_role if isinstance(requester_role, str) else "<invalid>"
        if not valid_identity:
            self._record_read_attempt(
                scope=scope, namespace=namespace,
                requester_agent_id=audit_agent, requester_role=audit_role,
                outcome="DENIED", reason="MISSING_IDENTITY", record_count=0,
            )
            raise PermissionError("Authenticated agent identity and role are required")
        if scope == "AGENT":
            if owner_id != requester_agent_id:
                self._record_read_attempt(
                    scope=scope, namespace=namespace,
                    requester_agent_id=audit_agent, requester_role=audit_role,
                    outcome="DENIED", reason="PRIVATE_NAMESPACE_MISMATCH", record_count=0,
                )
                raise PermissionError("Agents cannot read another agent's private memory")
            try:
                records = self._list(scope, namespace)
            except Exception:
                self._record_read_attempt(
                    scope=scope, namespace=namespace,
                    requester_agent_id=audit_agent, requester_role=audit_role,
                    outcome="ERROR", reason="STORAGE_ERROR", record_count=0,
                )
                raise
            self._record_read_attempt(
                scope=scope, namespace=namespace,
                requester_agent_id=audit_agent, requester_role=audit_role,
                outcome="ALLOWED", reason="PRIVATE_OWNER",
                record_count=len(records),
            )
            return records
        try:
            grant = self.connection.execute(
                """SELECT 1 FROM memory_read_grants
                   WHERE scope=? AND namespace=? AND requester_role=?""",
                (scope, namespace, requester_role),
            ).fetchone()
        except Exception:
            self._record_read_attempt(
                scope=scope, namespace=namespace,
                requester_agent_id=audit_agent, requester_role=audit_role,
                outcome="ERROR", reason="STORAGE_ERROR", record_count=0,
            )
            raise
        if grant is None:
            self._record_read_attempt(
                scope=scope, namespace=namespace,
                requester_agent_id=audit_agent, requester_role=audit_role,
                outcome="DENIED", reason="NO_OWNER_GRANT", record_count=0,
            )
            raise PermissionError("No owner-approved memory read grant for this role")
        try:
            records = self._list(scope, namespace)
        except Exception:
            self._record_read_attempt(
                scope=scope, namespace=namespace,
                requester_agent_id=audit_agent, requester_role=audit_role,
                outcome="ERROR", reason="STORAGE_ERROR", record_count=0,
            )
            raise
        self._record_read_attempt(
            scope=scope, namespace=namespace,
            requester_agent_id=audit_agent, requester_role=audit_role,
            outcome="ALLOWED", reason="OWNER_GRANT",
            record_count=len(records),
        )
        return records

    def _list(self, scope: str, namespace: str) -> list[dict[str, Any]]:
        # Keep both dialect-specific orderings static; all data values remain bound.
        if getattr(self.connection, "dialect", "sqlite") == "postgresql":
            rows = self.connection.execute(
                """SELECT * FROM memory_records WHERE scope=? AND namespace=?
                   ORDER BY created_at, record_id""", (scope, namespace)
            ).fetchall()
        else:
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

    def export_snapshot(self) -> str:
        """Export a transactionally consistent memory snapshot with a corruption checksum."""
        # MemoryStore operations commit their own writes. End any read-only transaction
        # left by a caller, then pin one snapshot across records, grants and audit rows.
        self.connection.commit()
        if getattr(self.connection, "dialect", "sqlite") == "postgresql":
            self.connection.execute("BEGIN ISOLATION LEVEL REPEATABLE READ")
        else:
            self.connection.execute("BEGIN")
        try:
            records = [dict(row) for row in self.connection.execute(
                "SELECT * FROM memory_records ORDER BY record_id"
            ).fetchall()]
            grants = [dict(row) for row in self.connection.execute(
                "SELECT * FROM memory_read_grants ORDER BY scope,namespace,requester_role"
            ).fetchall()]
            audit = [dict(row) for row in self.connection.execute(
                "SELECT * FROM memory_access_audit ORDER BY event_id"
            ).fetchall()]
            read_audit = [dict(row) for row in self.connection.execute(
                "SELECT * FROM memory_read_audit ORDER BY event_id"
            ).fetchall()]
            payload = {
                "format_version": 3, "records": records, "grants": grants,
                "audit": audit, "read_audit": read_audit,
            }
            canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
            payload["checksum"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            snapshot = json.dumps(payload, ensure_ascii=False, sort_keys=True)
            self.connection.commit()
            return snapshot
        except Exception:
            self.connection.rollback()
            raise

    def backup_to(self, path: str | Path) -> str:
        """Atomically write a checksummed memory snapshot with owner-only POSIX permissions."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=target.parent,
                prefix=f".{target.name}.", suffix=".tmp", delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                handle.write(self.export_snapshot())
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_path, target)
            if os.name == "posix":
                os.chmod(target, 0o600)
            return str(target)
        except Exception:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise

    def restore_from(self, path: str | Path) -> int:
        """Restore a snapshot file using the same checksum and metadata validation."""
        snapshot = Path(path).read_text(encoding="utf-8")
        return self.restore_snapshot(snapshot)

    def restore_snapshot(self, snapshot: str) -> int:
        """Validate and idempotently restore a snapshot; checksum is not a signature."""
        try:
            document = json.loads(snapshot)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid memory snapshot JSON") from exc
        if not isinstance(document, dict) or document.get("format_version") not in {1, 2, 3}:
            raise ValueError("Unsupported memory snapshot format")
        checksum = document.get("checksum")
        payload = {key: value for key, value in document.items() if key != "checksum"}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if not isinstance(checksum, str) or checksum != expected:
            raise ValueError("Memory snapshot checksum mismatch")
        records, grants = payload.get("records"), payload.get("grants")
        audit = payload.get("audit", [])
        read_audit = payload.get("read_audit", [])
        if (
            not isinstance(records, list) or not isinstance(grants, list)
            or not isinstance(audit, list) or not isinstance(read_audit, list)
        ):
            raise ValueError("Snapshot records, grants and audit collections must be lists")
        restored = 0
        self.connection.execute("BEGIN")
        try:
            for item in records:
                if not isinstance(item, dict):
                    raise ValueError("Invalid memory record in snapshot")
                if item.get("scope") not in MEMORY_SCOPES:
                    raise ValueError("Invalid memory scope in snapshot")
                if item.get("namespace") != self.namespace_for_snapshot(
                    item["scope"], item.get("namespace")
                ):
                    raise ValueError("Invalid memory namespace in snapshot")
                required_fields = (
                    "record_id", "payload_json", "provenance_json", "trust_status",
                    "schema_version", "created_at", "created_by",
                )
                if any(field not in item for field in required_fields):
                    raise ValueError("Memory record is missing required metadata")
                if not isinstance(item["record_id"], str) or not item["record_id"].strip():
                    raise ValueError("Memory record id is required")
                if item["trust_status"] not in TRUST_STATUSES:
                    raise ValueError("Invalid memory record trust status")
                if not isinstance(item["schema_version"], int) or item["schema_version"] < 1:
                    raise ValueError("Invalid memory record schema version")
                if not isinstance(item["created_at"], str) or not item["created_at"].strip():
                    raise ValueError("Memory record created_at is required")
                if not isinstance(item["created_by"], str) or not item["created_by"].strip():
                    raise ValueError("Memory record created_by is required")
                record_payload = json.loads(item["payload_json"])
                provenance = json.loads(item["provenance_json"])
                if not isinstance(record_payload, dict) or not isinstance(provenance, dict):
                    raise ValueError("Memory record payload and provenance must be objects")
                _reject_secrets(record_payload)
                _reject_secrets(provenance, "provenance")
                if not provenance:
                    raise ValueError("Memory record provenance is required")
                existing = self.connection.execute(
                    """SELECT scope,namespace,payload_json,provenance_json,trust_status,
                              schema_version,created_at,created_by,supersedes_id
                       FROM memory_records WHERE record_id=?""",
                    (item["record_id"],),
                ).fetchone()
                if existing:
                    immutable_fields = (
                        "scope", "namespace", "payload_json", "provenance_json",
                        "trust_status", "schema_version", "created_at", "created_by",
                    )
                    if any(existing[field] != item[field] for field in immutable_fields):
                        raise ValueError("Snapshot conflicts with an existing memory record")
                    if existing["supersedes_id"] != item.get("supersedes_id"):
                        raise ValueError("Snapshot conflicts with an existing memory record")
                    continue
                self.connection.execute(
                    """INSERT INTO memory_records
                    (record_id,scope,namespace,payload_json,provenance_json,trust_status,
                     schema_version,created_at,created_by,supersedes_id)
                    VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (item["record_id"],item["scope"],item["namespace"],
                     item["payload_json"],item["provenance_json"],item["trust_status"],
                     item["schema_version"],item["created_at"],item["created_by"],
                     None),
                )
                restored += 1
            # Link superseding records only after every referenced record exists.
            for item in records:
                if item.get("supersedes_id"):
                    self.connection.execute(
                        "UPDATE memory_records SET supersedes_id=? WHERE record_id=?",
                        (item["supersedes_id"], item["record_id"]),
                    )
            for grant in grants:
                if grant.get("scope") not in {"WORKFLOW","TEAM","TIMELINE"}:
                    raise ValueError("Invalid shared-memory grant scope")
                if grant.get("granted_by") != "owner":
                    raise ValueError("Snapshot contains a non-owner memory grant")
                expected_namespace = self.namespace_for_snapshot(
                    grant["scope"], grant.get("namespace")
                )
                if grant.get("namespace") != expected_namespace:
                    raise ValueError("Invalid memory grant namespace")
                if not isinstance(grant.get("requester_role"), str) or not grant["requester_role"].strip():
                    raise ValueError("Memory grant requester_role is required")
                if not isinstance(grant.get("granted_at"), str) or not grant["granted_at"].strip():
                    raise ValueError("Memory grant granted_at is required")
                self.connection.execute(
                    """INSERT INTO memory_read_grants
                    (scope,namespace,requester_role,granted_by,granted_at)
                    VALUES (?,?,?,?,?)
                    ON CONFLICT(scope,namespace,requester_role) DO NOTHING""",
                    (grant["scope"],grant["namespace"],grant["requester_role"],
                     grant["granted_by"],grant["granted_at"]),
                )
            for event in audit:
                if not isinstance(event, dict):
                    raise ValueError("Invalid memory access audit event in snapshot")
                if event.get("action") not in {"GRANT", "REVOKE"}:
                    raise ValueError("Invalid memory access audit action")
                if event.get("scope") not in {"WORKFLOW", "TEAM", "TIMELINE"}:
                    raise ValueError("Invalid memory access audit scope")
                if event.get("actor") != "owner":
                    raise ValueError("Memory access audit actor must be owner")
                expected_namespace = self.namespace_for_snapshot(
                    event["scope"], event.get("namespace")
                )
                if event.get("namespace") != expected_namespace:
                    raise ValueError("Invalid memory access audit namespace")
                for field in ("event_id", "requester_role", "occurred_at"):
                    if not isinstance(event.get(field), str) or not event[field].strip():
                        raise ValueError(f"Memory access audit {field} is required")
                self.connection.execute(
                    """INSERT INTO memory_access_audit
                       (event_id,action,actor,scope,namespace,requester_role,occurred_at)
                       VALUES (?,?,?,?,?,?,?)
                       ON CONFLICT(event_id) DO NOTHING""",
                    (event["event_id"], event["action"], event["actor"],
                     event["scope"], event["namespace"], event["requester_role"],
                     event["occurred_at"]),
                )
            for event in read_audit:
                if not isinstance(event, dict):
                    raise ValueError("Invalid memory read audit event in snapshot")
                if event.get("scope") not in MEMORY_SCOPES:
                    raise ValueError("Invalid memory read audit scope")
                expected_namespace = self.namespace_for_snapshot(
                    event["scope"], event.get("namespace")
                )
                if event.get("namespace") != expected_namespace:
                    raise ValueError("Invalid memory read audit namespace")
                if event.get("outcome") not in {"ALLOWED", "DENIED", "ERROR"}:
                    raise ValueError("Invalid memory read audit outcome")
                if event.get("reason") not in {
                    "PRIVATE_OWNER", "PRIVATE_NAMESPACE_MISMATCH", "OWNER_GRANT",
                    "NO_OWNER_GRANT", "MISSING_IDENTITY", "ADMIN_OWNER",
                    "ADMIN_MEMORY_SERVICE", "ADMIN_SCOPE_FORBIDDEN", "STORAGE_ERROR",
                }:
                    raise ValueError("Invalid memory read audit reason")
                for field in (
                    "event_id", "requester_agent_id", "requester_role", "occurred_at",
                ):
                    if not isinstance(event.get(field), str) or not event[field].strip():
                        raise ValueError(f"Memory read audit {field} is required")
                if not isinstance(event.get("record_count"), int) or event["record_count"] < 0:
                    raise ValueError("Memory read audit record_count must be non-negative")
                self.connection.execute(
                    """INSERT INTO memory_read_audit
                       (event_id,scope,namespace,requester_agent_id,requester_role,
                        outcome,reason,record_count,occurred_at)
                       VALUES (?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(event_id) DO NOTHING""",
                    (event["event_id"], event["scope"], event["namespace"],
                     event["requester_agent_id"], event["requester_role"],
                     event["outcome"], event["reason"], event["record_count"],
                     event["occurred_at"]),
                )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        return restored

    @staticmethod
    def namespace_for_snapshot(scope: str, namespace: str) -> str:
        """Validate canonical namespace shape encoded in a backup record."""
        prefixes = {"AGENT": "agent:", "WORKFLOW": "workflow:",
                    "TEAM": "team:newsroom", "TIMELINE": "timeline:global"}
        if scope in {"TEAM", "TIMELINE"}:
            return prefixes[scope]
        prefix = prefixes[scope]
        if not isinstance(namespace, str) or not namespace.startswith(prefix):
            raise ValueError("Invalid scoped namespace")
        if not namespace[len(prefix):].strip():
            raise ValueError("Empty scoped namespace")
        return namespace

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
        if not isinstance(payload, dict) or not isinstance(provenance, dict):
            raise TypeError("payload and provenance must be objects")
        if not provenance or not isinstance(created_by, str) or not created_by.strip():
            raise ValueError("provenance and created_by are required")
        if row["scope"] == "AGENT" and created_by != row["namespace"][6:]:
            raise PermissionError("Agents cannot correct another agent's private memory")
        if row["scope"] == "TEAM" and created_by != "owner":
            raise PermissionError("Only the owner may correct shared team memory")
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
