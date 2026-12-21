"""Supervisor service integrating the registry, task model, and SQLite store."""
from __future__ import annotations

import hashlib
import json
import uuid

from planet_today.agent_registry import AgentDefinition, AgentRegistry
from planet_today.database import initialize_database
from planet_today.task_manager import Task


class Supervisor:
    """Coordinates agent registration, durable tasks, and auditable handoffs."""

    def __init__(self, connection):
        self.connection = connection
        initialize_database(connection)
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS agent_handoffs (
                handoff_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                from_agent_id TEXT NOT NULL,
                to_agent_id TEXT NOT NULL,
                idempotency_key TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                result_json TEXT,
                status TEXT NOT NULL CHECK(status IN
                    ('REQUESTED','ACCEPTED','COMPLETED','FAILED')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(task_id, idempotency_key),
                FOREIGN KEY(task_id) REFERENCES tasks(task_id),
                FOREIGN KEY(from_agent_id) REFERENCES agents(agent_id),
                FOREIGN KEY(to_agent_id) REFERENCES agents(agent_id)
            )
        """)
        self.connection.commit()
        self.registry = AgentRegistry()
        # Rehydrate durable agent definitions before accepting new assignments.
        rows = connection.execute(
            "SELECT agent_id, name, role, enabled FROM agents ORDER BY agent_id"
        ).fetchall()
        for row in rows:
            self.registry.register(
                AgentDefinition(
                    agent_id=row["agent_id"],
                    name=row["name"],
                    role=row["role"],
                    enabled=bool(row["enabled"]),
                )
            )

    def register_agent(self, agent: AgentDefinition) -> None:
        try:
            self.registry.get(agent.agent_id)
        except KeyError:
            pass
        else:
            raise ValueError(f"Agent already registered: {agent.agent_id}")
        candidate = AgentRegistry()
        candidate.register(agent)

        try:
            self.connection.execute(
                "INSERT INTO agents (agent_id, name, role, enabled) VALUES (?, ?, ?, ?)",
                (agent.agent_id, agent.name, agent.role, int(agent.enabled)),
            )
            self.connection.execute(
                "INSERT INTO audit_events (actor, action, target_type, target_id, details) "
                "VALUES (?, ?, ?, ?, ?)",
                ("supervisor", "AGENT_REGISTERED", "agent", agent.agent_id, agent.role),
            )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise

        self.registry.register(agent)

    def create_task(self, task: Task, task_type: str = "GENERAL",
                    assigned_agent_id: str | None = None) -> None:
        if task.status != "REQUESTED":
            raise ValueError("New tasks must start in REQUESTED state")
        if assigned_agent_id is not None:
            agent = self.registry.get(assigned_agent_id)
            if not agent.enabled:
                raise ValueError(f"Cannot assign task to disabled agent: {assigned_agent_id}")
        self.connection.execute(
            "INSERT INTO tasks (task_id, title, task_type, status, assigned_agent_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (task.task_id, task.title, task_type, task.status, assigned_agent_id),
        )
        self.connection.execute(
            "INSERT INTO audit_events (actor, action, target_type, target_id, details) "
            "VALUES (?, ?, ?, ?, ?)",
            ("supervisor", "TASK_CREATED", "task", task.task_id, task.status),
        )
        self.connection.commit()

    def transition_task(self, task: Task, next_status: str) -> None:
        previous = task.status
        task.transition_to(next_status)
        try:
            cursor = self.connection.execute(
                "UPDATE tasks SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE task_id = ? AND status = ?",
                (task.status, task.task_id, previous),
            )
            if cursor.rowcount != 1:
                raise ValueError(f"Stored task state mismatch for {task.task_id}")
            self.connection.execute(
                "INSERT INTO audit_events (actor, action, target_type, target_id, details) "
                "VALUES (?, ?, ?, ?, ?)",
                ("supervisor", "TASK_STATUS_CHANGED", "task", task.task_id,
                 f"{previous} -> {task.status}"),
            )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            task.status = previous
            raise

    def get_task_status(self, task_id: str) -> str:
        row = self.connection.execute(
            "SELECT status FROM tasks WHERE task_id = ?", (task_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown task: {task_id}")
        return row["status"]

    def _handoff_record(self, row) -> dict:
        record = dict(row)
        record["payload"] = json.loads(record.pop("payload_json"))
        result_json = record.pop("result_json")
        record["result"] = json.loads(result_json) if result_json is not None else None
        if record["status"] == "FAILED" and isinstance(record["result"], dict):
            record["failure_reason"] = record["result"].get("failure_reason")
        return record

    def get_handoff(self, handoff_id: str) -> dict:
        row = self.connection.execute(
            "SELECT * FROM agent_handoffs WHERE handoff_id=?", (handoff_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown handoff: {handoff_id}")
        return self._handoff_record(row)

    def create_handoff(self, *, task_id: str, from_agent_id: str,
                       to_agent_id: str, idempotency_key: str,
                       payload: dict) -> dict:
        required = (task_id, from_agent_id, to_agent_id, idempotency_key)
        if any(not isinstance(value, str) or not value.strip() for value in required):
            raise ValueError("task, agent IDs and idempotency_key are required")
        if from_agent_id == to_agent_id:
            raise ValueError("Handoffs require two different agents")
        if not isinstance(payload, dict):
            raise TypeError("Handoff payload must be a JSON object")
        payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        payload_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()

        # An identical retry returns the original record, even after acceptance.
        existing = self.connection.execute(
            "SELECT * FROM agent_handoffs WHERE task_id=? AND idempotency_key=?",
            (task_id, idempotency_key),
        ).fetchone()
        if existing is not None:
            record = self._handoff_record(existing)
            if (record["from_agent_id"] != from_agent_id
                    or record["to_agent_id"] != to_agent_id
                    or record["payload_sha256"] != payload_hash):
                raise ValueError("Idempotency key was reused with a different handoff payload")
            return record

        source = self.registry.get(from_agent_id)
        target = self.registry.get(to_agent_id)
        if not source.enabled:
            raise ValueError(f"Source agent is disabled: {from_agent_id}")
        if not target.enabled:
            raise ValueError(f"Target agent is disabled: {to_agent_id}")
        task = self.connection.execute(
            "SELECT status, assigned_agent_id FROM tasks WHERE task_id=?", (task_id,)
        ).fetchone()
        if task is None:
            raise KeyError(f"Unknown task: {task_id}")
        if task["status"] != "RUNNING":
            raise ValueError("Handoffs can only be created while the task is RUNNING")
        if task["assigned_agent_id"] != from_agent_id:
            raise ValueError("Handoff source must be the task's currently assigned agent")

        handoff_id = str(uuid.uuid4())
        try:
            self.connection.execute(
                """INSERT INTO agent_handoffs
                   (handoff_id,task_id,from_agent_id,to_agent_id,idempotency_key,
                    payload_json,payload_sha256,status)
                   VALUES (?,?,?,?,?,?,?,'REQUESTED')""",
                (handoff_id,task_id,from_agent_id,to_agent_id,idempotency_key,
                 payload_json,payload_hash),
            )
            self.connection.execute(
                "INSERT INTO audit_events (actor, action, target_type, target_id, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (from_agent_id,"AGENT_HANDOFF_REQUESTED","handoff",handoff_id,
                 f"{task_id} -> {to_agent_id}"),
            )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        return self.get_handoff(handoff_id)

    def accept_handoff(self, handoff_id: str, *, agent_id: str) -> dict:
        handoff = self.get_handoff(handoff_id)
        if handoff["to_agent_id"] != agent_id:
            raise PermissionError("Only the assigned target agent may accept this handoff")
        if handoff["status"] != "REQUESTED":
            raise ValueError("Only REQUESTED handoffs can be accepted")
        try:
            cursor = self.connection.execute(
                """UPDATE tasks SET assigned_agent_id=?,updated_at=CURRENT_TIMESTAMP
                   WHERE task_id=? AND assigned_agent_id=? AND status='RUNNING'""",
                (agent_id,handoff["task_id"],handoff["from_agent_id"]),
            )
            if cursor.rowcount != 1:
                raise ValueError("Task assignment changed before handoff acceptance")
            cursor = self.connection.execute(
                """UPDATE agent_handoffs SET status='ACCEPTED',
                   updated_at=CURRENT_TIMESTAMP
                   WHERE handoff_id=? AND status='REQUESTED'""", (handoff_id,)
            )
            if cursor.rowcount != 1:
                raise ValueError("Handoff state changed before acceptance")
            self.connection.execute(
                "INSERT INTO audit_events (actor, action, target_type, target_id, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (agent_id,"AGENT_HANDOFF_ACCEPTED","handoff",handoff_id,handoff["task_id"]),
            )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        return self.get_handoff(handoff_id)

    def complete_handoff(self, handoff_id: str, *, agent_id: str,
                         result: dict) -> dict:
        if not isinstance(result, dict):
            raise TypeError("Handoff result must be a JSON object")
        result_json = json.dumps(result, ensure_ascii=False, sort_keys=True)
        handoff = self.get_handoff(handoff_id)
        if handoff["to_agent_id"] != agent_id:
            raise PermissionError("Only the assigned target agent may complete this handoff")
        if handoff["status"] != "ACCEPTED":
            raise ValueError("Only ACCEPTED handoffs can be completed")
        task = self.connection.execute(
            "SELECT assigned_agent_id FROM tasks WHERE task_id=?",
            (handoff["task_id"],),
        ).fetchone()
        if task is None or task["assigned_agent_id"] != agent_id:
            raise ValueError("Target agent must remain assigned to the task")
        try:
            cursor = self.connection.execute(
                """UPDATE agent_handoffs SET status='COMPLETED',result_json=?,
                   updated_at=CURRENT_TIMESTAMP
                   WHERE handoff_id=? AND status='ACCEPTED'""",
                (result_json,handoff_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Handoff state changed before completion")
            self.connection.execute(
                "INSERT INTO audit_events (actor, action, target_type, target_id, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (agent_id,"AGENT_HANDOFF_COMPLETED","handoff",handoff_id,handoff["task_id"]),
            )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        return self.get_handoff(handoff_id)


    def fail_handoff(self, handoff_id: str, *, agent_id: str,
                     reason: str) -> dict:
        """Record a target-agent failure and move the running task to FAILED."""
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("A non-empty handoff failure reason is required")
        handoff = self.get_handoff(handoff_id)
        if handoff["to_agent_id"] != agent_id:
            raise PermissionError("Only the assigned target agent may fail this handoff")
        if handoff["status"] != "ACCEPTED":
            raise ValueError("Only ACCEPTED handoffs can be failed")
        task = self.connection.execute(
            "SELECT assigned_agent_id,status FROM tasks WHERE task_id=?",
            (handoff["task_id"],),
        ).fetchone()
        if (task is None or task["assigned_agent_id"] != agent_id
                or task["status"] != "RUNNING"):
            raise ValueError("Target agent must own a running task to fail its handoff")
        failure = json.dumps({"failure_reason": reason.strip()},
                             ensure_ascii=False, sort_keys=True)
        try:
            cursor = self.connection.execute(
                """UPDATE tasks SET status='FAILED',updated_at=CURRENT_TIMESTAMP
                   WHERE task_id=? AND assigned_agent_id=? AND status='RUNNING'""",
                (handoff["task_id"],agent_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Task state changed before handoff failure")
            cursor = self.connection.execute(
                """UPDATE agent_handoffs SET status='FAILED',result_json=?,
                   updated_at=CURRENT_TIMESTAMP
                   WHERE handoff_id=? AND status='ACCEPTED'""",
                (failure,handoff_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("Handoff state changed before failure")
            self.connection.execute(
                "INSERT INTO audit_events (actor, action, target_type, target_id, details) "
                "VALUES (?, ?, ?, ?, ?)",
                (agent_id,"AGENT_HANDOFF_FAILED","handoff",handoff_id,
                 reason.strip()),
            )
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise
        return self.get_handoff(handoff_id)
