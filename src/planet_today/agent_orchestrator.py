"""Bounded multi-agent pipeline orchestration with durable Supervisor handoffs.

The orchestrator coordinates already-defined agent contracts. It does not grant
new tool permissions, approve editorial work, or perform external side effects.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from planet_today.task_manager import Task


class AgentOrchestrator:
    """Run an explicit sequence of agents and stop at human review."""

    def __init__(self, supervisor, executor):
        self.supervisor = supervisor
        self.executor = executor

    @staticmethod
    def _validate_steps(steps: Any) -> list[dict[str, Any]]:
        if not isinstance(steps, list) or not steps:
            raise ValueError("A pipeline requires at least one agent step")
        normalized = []
        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                raise ValueError(f"Pipeline step {index} must be an object")
            allowed_keys = {"agent_id", "input", "input_from_previous"}
            if not {"agent_id", "input"}.issubset(step) or set(step) - allowed_keys:
                raise ValueError("Each pipeline step requires agent_id and input; input_from_previous is optional")
            agent_id = step["agent_id"]
            payload = step["input"]
            if not isinstance(agent_id, str) or not agent_id.strip():
                raise ValueError("Each pipeline step requires agent_id and input")
            if not isinstance(payload, dict):
                raise ValueError("Each pipeline step requires agent_id and input")
            input_from_previous = step.get("input_from_previous", {})
            if not isinstance(input_from_previous, dict):
                raise ValueError("input_from_previous must map target input fields to previous output fields")
            if index == 0 and input_from_previous:
                raise ValueError("The first pipeline step cannot map input from a previous agent")
            if any(
                not isinstance(target, str) or not target.strip()
                or not isinstance(source, str) or not source.strip()
                for target, source in input_from_previous.items()
            ):
                raise ValueError("input_from_previous keys and values must be non-empty field names")
            if set(payload) & set(input_from_previous):
                raise ValueError("Static input cannot overwrite a field mapped from the previous agent")
            normalized.append({
                "agent_id": agent_id,
                "input": payload,
                "input_from_previous": input_from_previous,
            })
        return normalized

    def run_pipeline(
        self,
        *,
        title: str,
        steps: list[dict[str, Any]],
        task_id: str | None = None,
        task_type: str = "NEWSROOM",
    ) -> dict[str, Any]:
        """Execute the supplied agent sequence; successful runs require review.

        Inputs for each stage are explicit. Optional input_from_previous mappings
        copy selected fields from the prior agent's validated output into the next
        agent's input. Handoffs contain hashes and run references, not unbounded
        copies of prompts, outputs, or media.
        """
        pipeline = self._validate_steps(steps)
        task_id = task_id or str(uuid.uuid4())
        task = Task(task_id, title)
        # Fail before creating a task if any requested agent is unknown/disabled.
        for step in pipeline:
            agent = self.supervisor.registry.get(step["agent_id"])
            if not agent.enabled:
                raise PermissionError(f"Pipeline agent is disabled: {step['agent_id']}")

        self.supervisor.create_task(
            task, task_type=task_type, assigned_agent_id=pipeline[0]["agent_id"]
        )
        for state in ("PLANNED", "READY", "RUNNING"):
            self.supervisor.transition_task(task, state)

        completed_steps: list[dict[str, Any]] = []
        handoff_ids: list[str] = []
        active_handoff_id: str | None = None
        active_handoff_accepted = False
        active_agent_id: str | None = None
        previous_agent_id: str | None = None
        previous_run_id: str | None = None

        try:
            for index, step in enumerate(pipeline):
                agent_id = step["agent_id"]
                step_input = dict(step["input"])
                if index:
                    previous = completed_steps[-1]
                    for target_field, source_field in step["input_from_previous"].items():
                        if source_field not in previous["output"]:
                            raise ValueError(
                                f"Previous agent output is missing mapped field: {source_field}"
                            )
                        step_input[target_field] = previous["output"][source_field]
                    handoff = self.supervisor.create_handoff(
                        task_id=task_id,
                        from_agent_id=previous_agent_id,
                        to_agent_id=agent_id,
                        idempotency_key=f"{task_id}:{index}:{previous_run_id}",
                        payload={
                            "from_run_id": previous_run_id,
                            "from_output_sha256": previous["output_sha256"],
                            "to_agent_id": agent_id,
                            "input_sha256": hashlib.sha256(
                                json.dumps(
                                    step_input, sort_keys=True, ensure_ascii=False
                                ).encode("utf-8")
                            ).hexdigest(),
                        },
                    )
                    active_handoff_id = handoff["handoff_id"]
                    handoff_ids.append(active_handoff_id)
                    self.supervisor.accept_handoff(
                        active_handoff_id, agent_id=agent_id
                    )
                    active_handoff_accepted = True
                    active_agent_id = agent_id

                execution = self.executor.execute(agent_id, step_input)
                output = execution["output"]
                output_hash = hashlib.sha256(
                    json.dumps(
                        output, sort_keys=True, ensure_ascii=False
                    ).encode("utf-8")
                ).hexdigest()

                if active_handoff_id is not None:
                    self.supervisor.complete_handoff(
                        active_handoff_id,
                        agent_id=agent_id,
                        result={
                            "run_id": execution["run_id"],
                            "output_sha256": output_hash,
                            "status": "AGENT_STEP_COMPLETED",
                        },
                    )
                    active_handoff_id = None
                    active_handoff_accepted = False
                    active_agent_id = None

                input_hash = hashlib.sha256(
                    json.dumps(step_input, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                completed_steps.append({
                    "agent_id": agent_id,
                    "input_sha256": input_hash,
                    "run_id": execution["run_id"],
                    "status": execution["status"],
                    "output": output,
                    "output_sha256": output_hash,
                })
                previous_agent_id = agent_id
                previous_run_id = execution["run_id"]

            self.supervisor.transition_task(task, "REVIEW_REQUIRED")
            return {
                "task_id": task_id,
                "status": "REVIEW_REQUIRED",
                "steps": completed_steps,
                "handoff_ids": handoff_ids,
                "owner_review_required": True,
                "publication_permitted": False,
            }
        except Exception as exc:
            if active_handoff_id is not None and active_handoff_accepted:
                self.supervisor.fail_handoff(
                    active_handoff_id,
                    agent_id=active_agent_id,
                    reason=type(exc).__name__,
                )
            else:
                current_status = self.supervisor.get_task_status(task_id)
                if current_status == "RUNNING":
                    self.supervisor.transition_task(task, "FAILED")
            raise
