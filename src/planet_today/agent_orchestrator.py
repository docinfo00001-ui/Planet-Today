"""Bounded, checkpointed multi-agent pipeline orchestration."""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from planet_today.task_manager import Task


class AgentOrchestrator:
    """Run an explicit agent sequence and stop at mandatory human review.

    Checkpoints are committed before and after every agent step. A process restart
    resumes only at a clean step boundary. An in-flight step is never replayed
    automatically because its side effects may be uncertain.
    """

    def __init__(self, supervisor, executor):
        self.supervisor = supervisor
        self.executor = executor
        self.connection = supervisor.connection
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS agent_pipeline_checkpoints (
                task_id TEXT PRIMARY KEY,
                pipeline_json TEXT NOT NULL,
                pipeline_sha256 TEXT NOT NULL,
                next_step_index INTEGER NOT NULL DEFAULT 0,
                completed_steps_json TEXT NOT NULL DEFAULT '[]',
                in_progress_index INTEGER,
                status TEXT NOT NULL CHECK(status IN
                    ('RUNNING','PAUSED','REVIEW_REQUIRED','FAILED')),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(task_id) REFERENCES tasks(task_id)
            )
        """)
        self.connection.commit()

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
            agent_id, payload = step["agent_id"], step["input"]
            if not isinstance(agent_id, str) or not agent_id.strip() or not isinstance(payload, dict):
                raise ValueError("Each pipeline step requires agent_id and input")
            mapping = step.get("input_from_previous", {})
            if not isinstance(mapping, dict):
                raise ValueError("input_from_previous must map target input fields to previous output fields")
            if index == 0 and mapping:
                raise ValueError("The first pipeline step cannot map input from a previous agent")
            if any(not isinstance(k, str) or not k.strip() or not isinstance(v, str) or not v.strip()
                   for k, v in mapping.items()):
                raise ValueError("input_from_previous keys and values must be non-empty field names")
            if set(payload) & set(mapping):
                raise ValueError("Static input cannot overwrite a field mapped from the previous agent")
            normalized.append({"agent_id": agent_id, "input": payload,
                               "input_from_previous": mapping})
        # Ensure the persisted manifest is JSON-safe before any task is created.
        json.dumps(normalized, ensure_ascii=False, sort_keys=True)
        return normalized

    @staticmethod
    def _pipeline_digest(pipeline: list[dict[str, Any]]) -> tuple[str, str]:
        serialized = json.dumps(pipeline, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return serialized, hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def _save_checkpoint(self, task_id: str, *, pipeline_json: str, digest: str,
                         next_index: int, completed: list[dict[str, Any]],
                         in_progress: int | None, status: str) -> None:
        self.connection.execute(
            """UPDATE agent_pipeline_checkpoints
               SET pipeline_json=?,pipeline_sha256=?,next_step_index=?,
                   completed_steps_json=?,in_progress_index=?,status=?,
                   updated_at=CURRENT_TIMESTAMP WHERE task_id=?""",
            (pipeline_json, digest, next_index,
             json.dumps(completed, ensure_ascii=False, sort_keys=True),
             in_progress, status, task_id),
        )
        self.connection.commit()

    def run_pipeline(self, *, title: str, steps: list[dict[str, Any]],
                     task_id: str | None = None, task_type: str = "NEWSROOM",
                     max_steps: int | None = None) -> dict[str, Any]:
        """Create and execute a pipeline; max_steps enables bounded worker batches."""
        pipeline = self._validate_steps(steps)
        if max_steps is not None and (not isinstance(max_steps, int) or max_steps < 0):
            raise ValueError("max_steps must be a non-negative integer or None")
        task_id = task_id or str(uuid.uuid4())
        serialized, digest = self._pipeline_digest(pipeline)
        for step in pipeline:
            if not self.supervisor.registry.get(step["agent_id"]).enabled:
                raise PermissionError(f"Pipeline agent is disabled: {step['agent_id']}")
        if self.connection.execute(
            "SELECT 1 FROM agent_pipeline_checkpoints WHERE task_id=?", (task_id,)
        ).fetchone():
            raise ValueError(f"Pipeline already exists for task: {task_id}")
        task = Task(task_id, title)
        self.supervisor.create_task(task, task_type=task_type,
                                    assigned_agent_id=pipeline[0]["agent_id"])
        for state in ("PLANNED", "READY", "RUNNING"):
            self.supervisor.transition_task(task, state)
        self.connection.execute(
            """INSERT INTO agent_pipeline_checkpoints
               (task_id,pipeline_json,pipeline_sha256,next_step_index,
                completed_steps_json,in_progress_index,status)
               VALUES (?,?,?,0,'[]',NULL,'RUNNING')""",
            (task_id, serialized, digest),
        )
        self.connection.commit()
        return self._execute_from_checkpoint(task_id, task, pipeline, serialized, digest,
                                             [], 0, max_steps)

    def resume_pipeline(self, task_id: str, *,
                        steps: list[dict[str, Any]] | None = None,
                        max_steps: int | None = None) -> dict[str, Any]:
        """Resume a paused/running pipeline at its last committed step boundary."""
        row = self.connection.execute(
            "SELECT * FROM agent_pipeline_checkpoints WHERE task_id=?", (task_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"No pipeline checkpoint for task: {task_id}")
        pipeline = self._validate_steps(json.loads(row["pipeline_json"]))
        serialized, digest = self._pipeline_digest(pipeline)
        if steps is not None:
            _, requested_digest = self._pipeline_digest(self._validate_steps(steps))
            if requested_digest != row["pipeline_sha256"]:
                raise ValueError("Cannot resume with a changed persisted pipeline definition")
        if row["pipeline_sha256"] != digest:
            raise RuntimeError("Persisted pipeline checkpoint checksum mismatch")
        if row["in_progress_index"] is not None:
            raise RuntimeError(
                "Pipeline has an uncertain in-flight step; automatic replay is blocked for safety"
            )
        if row["status"] not in {"RUNNING", "PAUSED"}:
            raise ValueError(f"Pipeline cannot be resumed from status {row['status']}")
        if max_steps is not None and (not isinstance(max_steps, int) or max_steps < 0):
            raise ValueError("max_steps must be a non-negative integer or None")
        task_row = self.connection.execute(
            "SELECT title,status FROM tasks WHERE task_id=?", (task_id,)
        ).fetchone()
        if task_row is None or task_row["status"] != "RUNNING":
            raise ValueError("Only a RUNNING task with a recoverable checkpoint can resume")
        task = Task(task_id, task_row["title"], status="RUNNING")
        completed = json.loads(row["completed_steps_json"])
        return self._execute_from_checkpoint(
            task_id, task, pipeline, serialized, digest, completed,
            int(row["next_step_index"]), max_steps
        )

    def _execute_from_checkpoint(self, task_id: str, task: Task,
                                 pipeline: list[dict[str, Any]], serialized: str,
                                 digest: str, completed_steps: list[dict[str, Any]],
                                 start_index: int, max_steps: int | None) -> dict[str, Any]:
        handoff_ids = []
        active_handoff_id = None
        active_agent_id = None
        executed_this_call = 0
        previous_agent_id = completed_steps[-1]["agent_id"] if completed_steps else None
        previous_run_id = completed_steps[-1]["run_id"] if completed_steps else None
        try:
            for index in range(start_index, len(pipeline)):
                if max_steps is not None and executed_this_call >= max_steps:
                    self._save_checkpoint(task_id, pipeline_json=serialized, digest=digest,
                                          next_index=index, completed=completed_steps,
                                          in_progress=None, status="PAUSED")
                    all_handoffs = [r["handoff_id"] for r in self.connection.execute(
                        "SELECT handoff_id FROM agent_handoffs WHERE task_id=? ORDER BY created_at, handoff_id",
                        (task_id,),
                    ).fetchall()]
                    return {"task_id": task_id, "status": "PAUSED",
                            "steps": completed_steps, "handoff_ids": all_handoffs,
                            "completed_step_count": len(completed_steps),
                            "next_step_index": index, "owner_review_required": True,
                            "publication_permitted": False}
                step = pipeline[index]
                agent_id = step["agent_id"]
                step_input = dict(step["input"])
                # Write-ahead marker covers handoff acceptance and agent execution:
                # if the process dies anywhere in this step, automatic replay is unsafe.
                self._save_checkpoint(task_id, pipeline_json=serialized, digest=digest,
                                      next_index=index, completed=completed_steps,
                                      in_progress=index, status="RUNNING")
                if index:
                    previous = completed_steps[-1]
                    for target, source in step["input_from_previous"].items():
                        if source not in previous["output"]:
                            raise ValueError(f"Previous agent output is missing mapped field: {source}")
                        step_input[target] = previous["output"][source]
                    handoff = self.supervisor.create_handoff(
                        task_id=task_id, from_agent_id=previous_agent_id,
                        to_agent_id=agent_id,
                        idempotency_key=f"{task_id}:{index}:{previous_run_id}",
                        payload={
                            "from_run_id": previous_run_id,
                            "from_output_sha256": previous["output_sha256"],
                            "to_agent_id": agent_id,
                            "input_sha256": hashlib.sha256(
                                json.dumps(step_input, sort_keys=True, ensure_ascii=False).encode("utf-8")
                            ).hexdigest(),
                        },
                    )
                    active_handoff_id = handoff["handoff_id"]
                    handoff_ids.append(active_handoff_id)
                    self.supervisor.accept_handoff(active_handoff_id, agent_id=agent_id)
                    active_agent_id = agent_id

                execution = self.executor.execute(agent_id, step_input)
                output = execution["output"]
                output_hash = hashlib.sha256(
                    json.dumps(output, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                if active_handoff_id is not None:
                    self.supervisor.complete_handoff(
                        active_handoff_id, agent_id=agent_id,
                        result={"run_id": execution["run_id"],
                                "output_sha256": output_hash,
                                "status": "AGENT_STEP_COMPLETED"},
                    )
                    active_handoff_id = None
                    active_agent_id = None
                input_hash = hashlib.sha256(
                    json.dumps(step_input, sort_keys=True, ensure_ascii=False).encode("utf-8")
                ).hexdigest()
                completed_steps.append({
                    "agent_id": agent_id, "input_sha256": input_hash,
                    "run_id": execution["run_id"], "status": execution["status"],
                    "output": output, "output_sha256": output_hash,
                })
                previous_agent_id, previous_run_id = agent_id, execution["run_id"]
                executed_this_call += 1
                self._save_checkpoint(task_id, pipeline_json=serialized, digest=digest,
                                      next_index=index + 1, completed=completed_steps,
                                      in_progress=None, status="RUNNING")

            self.supervisor.transition_task(task, "REVIEW_REQUIRED")
            self._save_checkpoint(task_id, pipeline_json=serialized, digest=digest,
                                  next_index=len(pipeline), completed=completed_steps,
                                  in_progress=None, status="REVIEW_REQUIRED")
            all_handoffs = [r["handoff_id"] for r in self.connection.execute(
                "SELECT handoff_id FROM agent_handoffs WHERE task_id=? ORDER BY created_at, handoff_id",
                (task_id,),
            ).fetchall()]
            return {"task_id": task_id, "status": "REVIEW_REQUIRED",
                    "steps": completed_steps, "handoff_ids": all_handoffs,
                    "owner_review_required": True, "publication_permitted": False}
        except Exception as exc:
            if active_handoff_id is not None and active_agent_id is not None:
                handoff = self.supervisor.get_handoff(active_handoff_id)
                if handoff["status"] == "ACCEPTED":
                    self.supervisor.fail_handoff(
                        active_handoff_id, agent_id=active_agent_id,
                        reason=type(exc).__name__,
                    )
            else:
                current_status = self.supervisor.get_task_status(task_id)
                if current_status == "RUNNING":
                    self.supervisor.transition_task(task, "FAILED")
            self.connection.execute(
                "UPDATE agent_pipeline_checkpoints SET status='FAILED',updated_at=CURRENT_TIMESTAMP WHERE task_id=?",
                (task_id,),
            )
            self.connection.commit()
            raise
