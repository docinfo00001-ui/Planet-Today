"""Separate, review-gated catalogues for reusable skills and software tools.

The catalogue records metadata only. It never downloads, installs, imports or
executes third-party content.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import date, datetime, timezone
from typing import Any

from planet_today.agent_catalog import AGENT_ROLES

KINDS = {"SKILL", "TOOL"}
LICENSE_STATES = {"UNVERIFIED", "VERIFIED_OPEN_SOURCE", "SOURCE_AVAILABLE", "PROPRIETARY"}
SECURITY_STATES = {"PENDING", "REVIEWED", "WARNING", "REJECTED"}
TEST_STATES = {"PENDING", "PASSED", "FAILED", "NOT_APPLICABLE"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def initialize_library_schema(connection: sqlite3.Connection) -> None:
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript("""
    CREATE TABLE IF NOT EXISTS library_entries (
        entry_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL CHECK(kind IN ('SKILL','TOOL')),
        name TEXT NOT NULL,
        source_url TEXT NOT NULL,
        version TEXT NOT NULL,
        license_id TEXT NOT NULL,
        license_status TEXT NOT NULL CHECK
          (license_status IN ('UNVERIFIED','VERIFIED_OPEN_SOURCE','SOURCE_AVAILABLE','PROPRIETARY')),
        license_evidence_url TEXT,
        maintainer TEXT NOT NULL,
        compatible_roles_json TEXT NOT NULL,
        prerequisites_json TEXT NOT NULL,
        dependencies_json TEXT NOT NULL,
        last_reviewed TEXT NOT NULL,
        security_status TEXT NOT NULL CHECK
          (security_status IN ('PENDING','REVIEWED','WARNING','REJECTED')),
        tests_status TEXT NOT NULL CHECK
          (tests_status IN ('PENDING','PASSED','FAILED','NOT_APPLICABLE')),
        platform_runtime_json TEXT NOT NULL,
        permission_scope_json TEXT NOT NULL,
        network_behavior TEXT NOT NULL,
        data_behavior TEXT NOT NULL,
        fallback TEXT NOT NULL,
        activation_status TEXT NOT NULL DEFAULT 'INACTIVE'
          CHECK (activation_status IN ('INACTIVE','ACTIVE','REVOKED')),
        created_at TEXT NOT NULL,
        supersedes_id TEXT,
        FOREIGN KEY(supersedes_id) REFERENCES library_entries(entry_id)
    );
    CREATE INDEX IF NOT EXISTS idx_library_kind_name
      ON library_entries(kind,name,version);
    CREATE INDEX IF NOT EXISTS idx_library_activation
      ON library_entries(kind,activation_status,security_status);
    CREATE TABLE IF NOT EXISTS personal_agent_kits (
        agent_id TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('SKILL','TOOL')),
        entry_id TEXT NOT NULL,
        pinned_version TEXT NOT NULL,
        assigned_by TEXT NOT NULL,
        assigned_at TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','REVOKED')),
        PRIMARY KEY(agent_id,kind,entry_id),
        FOREIGN KEY(entry_id) REFERENCES library_entries(entry_id)
    );
    CREATE INDEX IF NOT EXISTS idx_personal_agent_kits
      ON personal_agent_kits(agent_id,kind,status);
    CREATE TABLE IF NOT EXISTS personal_kit_requests (
        request_id TEXT PRIMARY KEY,
        agent_id TEXT NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('SKILL','TOOL')),
        query TEXT NOT NULL,
        rationale TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'REQUESTED'
          CHECK(status IN ('REQUESTED','FULFILLED','REJECTED')),
        entry_id TEXT,
        reviewed_by TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(entry_id) REFERENCES library_entries(entry_id)
    );
    CREATE INDEX IF NOT EXISTS idx_personal_kit_requests
      ON personal_kit_requests(status,created_at);
    """)
    connection.commit()


class LibraryCatalog:
    """Metadata-only catalogue; skills and tools remain separate namespaces."""

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        initialize_library_schema(connection)

    def _add(self, *, kind: str, name: str, source_url: str, version: str,
             license_id: str, license_status: str, license_evidence_url: str | None,
             maintainer: str, compatible_roles: list[str], prerequisites: list[str],
             dependencies: list[str], last_reviewed: str, security_status: str,
             tests_status: str = "PENDING", platform_runtime: list[str] | None = None,
             permission_scope: list[str] | None = None, network_behavior: str = "",
             data_behavior: str = "", fallback: str = "",
             supersedes_id: str | None = None) -> str:
        if kind not in KINDS:
            raise ValueError("kind must be SKILL or TOOL")
        required = (name, source_url, version, license_id, maintainer)
        if any(not isinstance(x, str) or not x.strip() for x in required):
            raise ValueError("name, source_url, version, license_id and maintainer are required")
        if not source_url.startswith("https://"):
            raise ValueError("source_url must use HTTPS")
        if license_status not in LICENSE_STATES or security_status not in SECURITY_STATES:
            raise ValueError("Invalid license or security status")
        if tests_status not in TEST_STATES:
            raise ValueError("Invalid tests_status")
        if license_status == "VERIFIED_OPEN_SOURCE" and not license_evidence_url:
            raise ValueError("Verified open-source license requires license evidence")
        if license_evidence_url and not license_evidence_url.startswith("https://"):
            raise ValueError("license evidence URL must use HTTPS")
        if not compatible_roles or any(not str(x).strip() for x in compatible_roles):
            raise ValueError("At least one compatible role is required")
        try:
            date.fromisoformat(last_reviewed)
        except (TypeError, ValueError) as exc:
            raise ValueError("last_reviewed must be an ISO date") from exc
        platform_runtime = platform_runtime or []
        permission_scope = permission_scope or []
        if kind == "TOOL":
            if not platform_runtime or not permission_scope:
                raise ValueError("Tool entries require platform_runtime and permission_scope")
            if not network_behavior.strip() or not data_behavior.strip() or not fallback.strip():
                raise ValueError("Tool entries require network, data behavior and fallback")
        entry_id = str(uuid.uuid4())
        self.connection.execute(
            """INSERT INTO library_entries (
              entry_id,kind,name,source_url,version,license_id,license_status,
              license_evidence_url,maintainer,compatible_roles_json,
              prerequisites_json,dependencies_json,last_reviewed,security_status,
              tests_status,platform_runtime_json,permission_scope_json,
              network_behavior,data_behavior,fallback,created_at,supersedes_id
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (entry_id,kind,name.strip(),source_url,version.strip(),license_id,
             license_status,license_evidence_url,maintainer.strip(),
             json.dumps(compatible_roles),json.dumps(prerequisites),
             json.dumps(dependencies),last_reviewed,security_status,tests_status,
             json.dumps(platform_runtime),json.dumps(permission_scope),
             network_behavior,data_behavior,fallback,_now(),supersedes_id),
        )
        self.connection.commit()
        return entry_id

    def add_skill(self, **kwargs: Any) -> str:
        return self._add(kind="SKILL", **kwargs)

    def add_tool(self, **kwargs: Any) -> str:
        return self._add(kind="TOOL", **kwargs)

    def get(self, entry_id: str, *, kind: str) -> dict[str, Any]:
        if kind not in KINDS:
            raise ValueError("kind must be SKILL or TOOL")
        row = self.connection.execute(
            "SELECT * FROM library_entries WHERE entry_id=? AND kind=?",
            (entry_id,kind),
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown {kind.lower()} entry: {entry_id}")
        item = dict(row)
        for field in ("compatible_roles","prerequisites","dependencies",
                      "platform_runtime","permission_scope"):
            item[field] = json.loads(item.pop(field + "_json"))
        return item

    def search(self, *, kind: str, query: str = "") -> list[dict[str, Any]]:
        if kind not in KINDS:
            raise ValueError("kind must be SKILL or TOOL")
        rows = self.connection.execute(
            """SELECT entry_id FROM library_entries WHERE kind=?
               AND (lower(name) LIKE ? OR lower(source_url) LIKE ?)
               ORDER BY name,version""",
            (kind,f"%{query.lower()}%",f"%{query.lower()}%"),
        ).fetchall()
        return [self.get(row["entry_id"],kind=kind) for row in rows]

    def request_kit_entry(self, *, agent_id: str, kind: str,
                          query: str, rationale: str) -> str:
        """Let an agent request a shared-library item without granting execution."""
        if kind not in KINDS:
            raise ValueError("kind must be SKILL or TOOL")
        known_agents = {role.agent_id for role in AGENT_ROLES}
        if not isinstance(agent_id, str) or agent_id not in known_agents:
            raise ValueError("agent_id must identify one of the ten canonical newsroom agents")
        values = (agent_id, query, rationale)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("agent_id, query and rationale are required")
        request_id = str(uuid.uuid4())
        now = _now()
        self.connection.execute(
            """INSERT INTO personal_kit_requests
               (request_id,agent_id,kind,query,rationale,status,created_at,updated_at)
               VALUES (?,?,?,?,?,'REQUESTED',?,?)""",
            (request_id,agent_id.strip(),kind,query.strip(),rationale.strip(),now,now),
        )
        self.connection.commit()
        return request_id

    def get_kit_request(self, request_id: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM personal_kit_requests WHERE request_id=?", (request_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown personal kit request: {request_id}")
        return dict(row)

    def list_kit_requests(self, *, status: str = "REQUESTED") -> list[dict[str, Any]]:
        if status not in {"REQUESTED", "FULFILLED", "REJECTED", "ALL"}:
            raise ValueError("Invalid request status")
        if status == "ALL":
            rows = self.connection.execute(
                "SELECT * FROM personal_kit_requests ORDER BY created_at,request_id"
            ).fetchall()
        else:
            rows = self.connection.execute(
                "SELECT * FROM personal_kit_requests WHERE status=? ORDER BY created_at,request_id",
                (status,),
            ).fetchall()
        return [dict(row) for row in rows]

    def fulfill_kit_request(self, request_id: str, *, entry_id: str,
                            reviewed_by: str = "owner") -> dict[str, Any]:
        """Owner approves a compatible active catalogue version into an agent kit."""
        if reviewed_by != "owner":
            raise PermissionError("Only the owner may fulfill personal kit requests")
        request = self.get_kit_request(request_id)
        if request["status"] != "REQUESTED":
            raise ValueError("Only REQUESTED kit requests can be fulfilled")
        item = self.get(entry_id, kind=request["kind"])
        if item["activation_status"] != "ACTIVE":
            raise PermissionError("Only active catalogue entries may fulfill a kit request")
        if request["agent_id"] not in item["compatible_roles"]:
            raise ValueError("Catalogue entry is not compatible with the requesting agent")
        now = _now()
        try:
            self.connection.execute("SAVEPOINT fulfill_kit_request")
            self.connection.execute(
                """INSERT INTO personal_agent_kits
                   (agent_id,kind,entry_id,pinned_version,assigned_by,assigned_at,status)
                   VALUES (?,?,?,?,?,?, 'ACTIVE')
                   ON CONFLICT(agent_id,kind,entry_id) DO UPDATE SET
                     pinned_version=excluded.pinned_version,
                     assigned_by=excluded.assigned_by,
                     assigned_at=excluded.assigned_at,status='ACTIVE'""",
                (request["agent_id"],request["kind"],entry_id,item["version"],reviewed_by,now),
            )
            cursor = self.connection.execute(
                """UPDATE personal_kit_requests SET status='FULFILLED',entry_id=?,
                   reviewed_by=?,updated_at=? WHERE request_id=? AND status='REQUESTED'""",
                (entry_id,reviewed_by,now,request_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Kit request state changed before fulfillment")
            self.connection.execute("RELEASE SAVEPOINT fulfill_kit_request")
            self.connection.commit()
        except Exception:
            self.connection.execute("ROLLBACK TO SAVEPOINT fulfill_kit_request")
            self.connection.execute("RELEASE SAVEPOINT fulfill_kit_request")
            self.connection.rollback()
            raise
        return self.get_kit_request(request_id)

    def reject_kit_request(self, request_id: str, *, reviewed_by: str = "owner") -> dict[str, Any]:
        """Owner rejects a request while preserving its rationale and history."""
        if reviewed_by != "owner":
            raise PermissionError("Only the owner may reject personal kit requests")
        request = self.get_kit_request(request_id)
        if request["status"] != "REQUESTED":
            raise ValueError("Only REQUESTED kit requests can be rejected")
        cursor = self.connection.execute(
            """UPDATE personal_kit_requests SET status='REJECTED',
               reviewed_by=?,updated_at=? WHERE request_id=? AND status='REQUESTED'""",
            (reviewed_by,_now(),request_id),
        )
        if cursor.rowcount != 1:
            self.connection.rollback()
            raise ValueError("Kit request state changed before rejection")
        self.connection.commit()
        return self.get_kit_request(request_id)

    def assign_personal_kit(self, *, agent_id: str, entry_id: str,
                            kind: str, assigned_by: str = "owner") -> None:
        """Pin a reviewed shared-library version into one agent's personal kit."""
        if assigned_by != "owner":
            raise PermissionError("Only the owner may assign personal kit entries")
        known_agents = {role.agent_id for role in AGENT_ROLES}
        if not isinstance(agent_id, str) or agent_id not in known_agents:
            raise ValueError("agent_id must identify one of the ten canonical newsroom agents")
        item = self.get(entry_id, kind=kind)
        if item["activation_status"] != "ACTIVE":
            raise PermissionError("Only active, reviewed library entries may enter a personal kit")
        if agent_id not in item["compatible_roles"]:
            raise ValueError("Library entry is not compatible with the target agent role")
        self.connection.execute("""
            INSERT INTO personal_agent_kits
              (agent_id,kind,entry_id,pinned_version,assigned_by,assigned_at,status)
            VALUES (?,?,?,?,?,?, 'ACTIVE')
            ON CONFLICT(agent_id,kind,entry_id) DO UPDATE SET
              pinned_version=excluded.pinned_version,
              assigned_by=excluded.assigned_by, assigned_at=excluded.assigned_at,
              status='ACTIVE'
        """, (agent_id,kind,entry_id,item["version"],assigned_by,_now()))
        self.connection.commit()

    def list_personal_kit(self, *, agent_id: str, kind: str | None = None) -> list[dict[str, Any]]:
        """Return version-pinned personal entries; shared discovery remains separate."""
        known_agents = {role.agent_id for role in AGENT_ROLES}
        if not isinstance(agent_id, str) or agent_id not in known_agents:
            raise ValueError("agent_id must identify one of the ten canonical newsroom agents")
        if kind is not None and kind not in KINDS:
            raise ValueError("kind must be SKILL or TOOL")
        sql = """SELECT kind,entry_id,pinned_version,assigned_by,assigned_at
                 FROM personal_agent_kits
                 WHERE agent_id=? AND status='ACTIVE'"""
        params: list[Any] = [agent_id]
        if kind:
            sql += " AND kind=?"
            params.append(kind)
        sql += " ORDER BY kind,entry_id"
        rows = self.connection.execute(sql,params).fetchall()
        return [{**self.get(row["entry_id"],kind=row["kind"]),
                 "pinned_version":row["pinned_version"],
                 "assigned_by":row["assigned_by"],
                 "assigned_at":row["assigned_at"]} for row in rows]

    def personal_kit_coverage_report(self) -> list[dict[str, Any]]:
        """Report population coverage without implying kit quality or proficiency."""
        report = []
        for role in AGENT_ROLES:
            entries = self.list_personal_kit(agent_id=role.agent_id)
            skill_count = sum(item["kind"] == "SKILL" for item in entries)
            tool_count = sum(item["kind"] == "TOOL" for item in entries)
            missing = []
            if skill_count == 0:
                missing.append("SKILL")
            if tool_count == 0:
                missing.append("TOOL")
            report.append({
                "agent_id": role.agent_id,
                "agent_name": role.name,
                "skill_count": skill_count,
                "tool_count": tool_count,
                "missing_kinds": missing,
                "status": "POPULATED" if not missing else "INCOMPLETE",
            })
        return report

    def activate(self, entry_id: str, *, kind: str) -> None:
        item = self.get(entry_id,kind=kind)
        if item["license_status"] != "VERIFIED_OPEN_SOURCE":
            raise PermissionError("Only verified open-source entries may be activated")
        if not item["license_evidence_url"]:
            raise PermissionError("License evidence is required")
        if item["security_status"] != "REVIEWED":
            raise PermissionError("Security review must pass before activation")
        if item["tests_status"] != "PASSED":
            raise PermissionError("Reproducible tests must pass before activation")
        self.connection.execute(
            "UPDATE library_entries SET activation_status='ACTIVE' WHERE entry_id=?",
            (entry_id,),
        )
        self.connection.commit()
