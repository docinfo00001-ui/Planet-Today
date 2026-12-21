"""Central policy broker for shared newsroom skill and tool discovery.

Discovery is universal; tool execution is separately authorized, audited and
fail-closed. Skill records are guidance metadata and are never executed here.
Third-party code is never loaded by this module. Only trusted registered adapters run.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from planet_today.memory_store import _reject_secrets


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class CapabilityBroker:
    """Discover both shared libraries and enforce scoped tool execution."""

    def __init__(self, connection: sqlite3.Connection, catalog, registry):
        self.connection = connection
        self.catalog = catalog
        self.registry = registry
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS agent_capability_grants (
              agent_id TEXT NOT NULL, tool_name TEXT NOT NULL,
              permission_scopes_json TEXT NOT NULL, granted_by TEXT NOT NULL,
              granted_at TEXT NOT NULL, revoked_at TEXT,
              PRIMARY KEY(agent_id, tool_name))
        """)
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS capability_audit_events (
              event_id INTEGER PRIMARY KEY AUTOINCREMENT,
              agent_id TEXT NOT NULL, tool_name TEXT NOT NULL,
              task_id TEXT NOT NULL, decision TEXT NOT NULL,
              reason TEXT NOT NULL, created_at TEXT NOT NULL)
        """)
        self.connection.commit()

    def discover(self, *, agent_id: str, query: str = "",
                 kind: str = "TOOL") -> list[dict[str, Any]]:
        """Search either shared library; compatibility is descriptive, not a filter.

        SKILL records are descriptive workflow guidance and need no tool adapter.
        TOOL records are discoverable only when a trusted adapter is registered.
        """
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise ValueError("agent_id is required")
        if kind not in {"SKILL", "TOOL"}:
            raise ValueError("kind must be SKILL or TOOL")
        results = []
        for item in self.catalog.search(kind=kind, query=query):
            if item["activation_status"] != "ACTIVE":
                continue
            if kind == "TOOL":
                try:
                    self.registry.resolve(item["name"])
                except KeyError:
                    continue
            results.append({
                "entry_id": item["entry_id"], "kind": kind,
                "name": item["name"], "version": item["version"],
                "permission_scope": item["permission_scope"],
                "role_compatible": agent_id in item["compatible_roles"],
                "discovery_scope": "SHARED_LIBRARY",
            })
        return results

    def grant_capability(self, *, agent_id: str, tool_name: str,
                         permission_scopes: list[str], granted_by: str) -> None:
        """Only the owner can grant; an agent cannot self-elevate."""
        if granted_by != "owner":
            raise PermissionError("Only the owner may grant agent capabilities")
        if not agent_id.strip() or not tool_name.strip():
            raise ValueError("agent_id and tool_name are required")
        if not isinstance(permission_scopes, list) or not permission_scopes:
            raise ValueError("At least one permission scope is required")
        matches = [x for x in self.catalog.search(kind="TOOL")
                   if x["name"] == tool_name and x["activation_status"] == "ACTIVE"]
        if len(matches) != 1:
            raise PermissionError("Capability must identify exactly one active shared tool")
        required, granted = set(matches[0]["permission_scope"]), set(permission_scopes)
        if not required.issubset(granted):
            raise PermissionError("Grant does not cover the tool's declared permission scope")
        self.connection.execute("""
            INSERT INTO agent_capability_grants
              (agent_id,tool_name,permission_scopes_json,granted_by,granted_at,revoked_at)
            VALUES (?,?,?,?,?,NULL)
            ON CONFLICT(agent_id,tool_name) DO UPDATE SET
              permission_scopes_json=excluded.permission_scopes_json,
              granted_by=excluded.granted_by, granted_at=excluded.granted_at,
              revoked_at=NULL
        """, (agent_id, tool_name, json.dumps(sorted(granted)), granted_by, _now()))
        self.connection.commit()

    def _audit(self, agent_id: str, tool_name: str, task_id: str,
               decision: str, reason: str) -> None:
        self.connection.execute("""
            INSERT INTO capability_audit_events
              (agent_id,tool_name,task_id,decision,reason,created_at)
            VALUES (?,?,?,?,?,?)
        """, (agent_id, tool_name, task_id, decision, reason, _now()))
        self.connection.commit()

    def execute(self, agent_id: str, tool_name: str, arguments: dict[str, Any],
                *, task_context: dict[str, Any]) -> Any:
        if not isinstance(arguments, dict) or not isinstance(task_context, dict):
            raise TypeError("Tool arguments and task_context must be objects")
        task_id = task_context.get("task_id")
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("A task_id is required for capability execution")
        _reject_secrets(arguments, "capability_arguments")
        matches = [x for x in self.catalog.search(kind="TOOL") if x["name"] == tool_name]
        if len(matches) != 1 or matches[0]["activation_status"] != "ACTIVE":
            self._audit(agent_id, tool_name, task_id, "DENIED", "tool_not_active_or_ambiguous")
            raise PermissionError("Tool is not an active, uniquely registered shared capability")
        item = matches[0]
        try:
            handler, side_effect = self.registry.resolve(tool_name)
        except KeyError as exc:
            self._audit(agent_id, tool_name, task_id, "DENIED", "adapter_not_registered")
            raise PermissionError("No trusted adapter is registered for this tool") from exc
        if side_effect in {"EXTERNAL_WRITE", "PUBLICATION"}:
            self._audit(agent_id, tool_name, task_id, "DENIED", "owner_approval_gate_required")
            raise PermissionError("External writes and publication require a separate exact owner approval gate")
        grant = self.connection.execute("""
            SELECT permission_scopes_json FROM agent_capability_grants
            WHERE agent_id=? AND tool_name=? AND revoked_at IS NULL
        """, (agent_id, tool_name)).fetchone()
        if grant is None:
            self._audit(agent_id, tool_name, task_id, "DENIED", "no_active_owner_grant")
            raise PermissionError("Agent has no active owner-granted capability")
        granted, required = set(json.loads(grant["permission_scopes_json"])), set(item["permission_scope"])
        if not required.issubset(granted):
            self._audit(agent_id, tool_name, task_id, "DENIED", "scope_mismatch")
            raise PermissionError("Capability grant does not cover required scopes")
        result = handler(arguments)
        _reject_secrets(result, "capability_result")
        json.dumps(result, ensure_ascii=False)
        self._audit(agent_id, tool_name, task_id, "ALLOWED", "scoped_grant_validated")
        return result
