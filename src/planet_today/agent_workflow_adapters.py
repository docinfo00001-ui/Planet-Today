"""Validated, evidence-producing adapters for trusted newsroom workflow services.

Adapters are deliberately dependency-injected: this module never invents a
provider, fetches arbitrary URLs, or silently substitutes a no-op implementation.
The worker supplies concrete local workflow functions before an agent can execute.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Callable

from planet_today.agent_catalog import ROLE_CONTRACTS
from planet_today.memory_store import _reject_secrets


_SIDE_EFFECTS = {
    "workflow.plan": "INTERNAL_WRITE",
    "agent.assign": "INTERNAL_WRITE",
    "audit.append": "INTERNAL_WRITE",
    "claim.map": "INTERNAL_WRITE",
    "script.generate": "INTERNAL_WRITE",
    "translation.draft": "INTERNAL_WRITE",
    "parity.compare": "READ_ONLY",
    "audio.analyze": "READ_ONLY",
    "ffmpeg.probe": "READ_ONLY",
    "media.probe": "READ_ONLY",
    "svg.validate": "READ_ONLY",
    "subtitle.validate": "READ_ONLY",
    "qc.run": "READ_ONLY",
    "checksum.verify": "READ_ONLY",
    "audit.read": "READ_ONLY",
    "task.read": "READ_ONLY",
    "rss.read": "READ_ONLY",
    "web.search": "READ_ONLY",
    "browser.read": "READ_ONLY",
    "styleguide.read": "READ_ONLY",
    "glossary.read": "READ_ONLY",
    "asset.read": "READ_ONLY",
    "youtube.metadata.validate": "READ_ONLY",
    "youtube.analytics.read": "READ_ONLY",
    "tts.generate": "INTERNAL_WRITE",
    "ffmpeg.assemble": "INTERNAL_WRITE",
    "graphics.render": "INTERNAL_WRITE",
    "subtitle.generate": "INTERNAL_WRITE",
}

_FORBIDDEN_SIDE_EFFECTS = {"EXTERNAL_WRITE", "PUBLICATION"}


def _safe_json_object(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TypeError(f"{label} must be a JSON object")
    _reject_secrets(value, label)
    try:
        json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise TypeError(f"{label} must contain finite JSON-compatible values") from exc
    return value


class WorkflowAdapterRegistry:
    """Maps a canonical agent/tool pair to one trusted, audited local handler."""

    def __init__(self, evidence_sink: Callable[[dict[str, Any]], None] | None = None):
        self._handlers: dict[tuple[str, str], tuple[Callable, str]] = {}
        self._evidence_sink = evidence_sink

    def register(self, tool_name: str, agent_id: str, handler: Callable,
                 *, side_effect: str | None = None) -> None:
        if agent_id not in ROLE_CONTRACTS:
            raise KeyError(f"Unknown canonical agent: {agent_id}")
        if tool_name not in ROLE_CONTRACTS[agent_id]["allowed_tools"]:
            raise PermissionError(f"{tool_name} is not allowed for {agent_id}")
        if not callable(handler):
            raise TypeError("Workflow adapter must be callable")
        classified = side_effect or _SIDE_EFFECTS.get(tool_name)
        if classified is None:
            raise ValueError(f"No explicit side-effect classification for tool: {tool_name}")
        if classified in _FORBIDDEN_SIDE_EFFECTS:
            raise PermissionError("External writes and publication are never internal adapters")
        if classified not in {"READ_ONLY", "INTERNAL_WRITE"}:
            raise ValueError("Unsupported workflow adapter side-effect classification")
        key = (agent_id, tool_name)
        if key in self._handlers:
            raise ValueError(f"Duplicate workflow adapter: {agent_id}/{tool_name}")

        def invoke(payload: dict[str, Any]) -> dict[str, Any]:
            _safe_json_object(payload, "tool_arguments")
            started = datetime.now(timezone.utc).isoformat()
            try:
                result = handler(payload)
                _safe_json_object(result, "tool_result")
            except Exception as exc:
                self._record({
                    "agent_id": agent_id, "tool": tool_name, "status": "FAILED",
                    "error_type": type(exc).__name__, "started_at": started,
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                })
                raise
            self._record({
                "agent_id": agent_id, "tool": tool_name, "status": "COMPLETED",
                "started_at": started,
                "finished_at": datetime.now(timezone.utc).isoformat(),
            })
            return result

        self._handlers[key] = (invoke, classified)

    def _record(self, event: dict[str, Any]) -> None:
        if self._evidence_sink is not None:
            self._evidence_sink(event)

    def resolve_for_agent(self, agent_id: str, tool_name: str):
        if agent_id not in ROLE_CONTRACTS:
            raise KeyError(f"Unknown canonical agent: {agent_id}")
        if tool_name not in ROLE_CONTRACTS[agent_id]["allowed_tools"]:
            raise PermissionError(f"Tool is not allowed for {agent_id}: {tool_name}")
        try:
            return self._handlers[(agent_id, tool_name)]
        except KeyError as exc:
            raise KeyError(f"No production workflow adapter: {agent_id}/{tool_name}") from exc


def build_workflow_adapter_registry(
    services: dict[str, Callable],
    *,
    evidence_sink: Callable[[dict[str, Any]], None] | None = None,
) -> WorkflowAdapterRegistry:
    """Bind concrete service functions to every canonical agent tool.

    A missing service is intentionally not replaced with a mock or placeholder.
    Callers must provide a concrete implementation for each tool they enable.
    """
    if not isinstance(services, dict):
        raise TypeError("services must be a mapping of tool names to callables")
    registry = WorkflowAdapterRegistry(evidence_sink=evidence_sink)
    for agent_id, contract in ROLE_CONTRACTS.items():
        for tool_name in contract["allowed_tools"]:
            handler = services.get(tool_name)
            if handler is not None:
                registry.register(tool_name, agent_id, handler)
    return registry
