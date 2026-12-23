"""Input parsing helpers for the Streamlit Supervisor console."""
from __future__ import annotations

import json
from typing import Any

from planet_today.agent_orchestrator import AgentOrchestrator


def parse_pipeline_json(raw: str) -> list[dict[str, Any]]:
    """Parse and validate a user-authored explicit agent pipeline."""
    if not isinstance(raw, str):
        raise ValueError("Pipeline must be supplied as JSON text")
    try:
        steps = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Pipeline must be valid JSON") from exc
    return AgentOrchestrator._validate_steps(steps)
