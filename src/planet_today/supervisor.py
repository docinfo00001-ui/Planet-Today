"""Supervisor service integrating the registry, task model, and SQLite store."""

from planet_today.agent_registry import AgentDefinition, AgentRegistry
from planet_today.database import initialize_database
from planet_today.task_manager import Task


class Supervisor:
    """Coordinates agent registration and auditable task state changes."""

    def __init__(self, connection):
        self.connection = connection
        initialize_database(connection)
        self.registry = AgentRegistry()
        # Rehydrate durable agent definitions before accepting new assignments.
        # Otherwise a process restart leaves the SQLite rows intact but makes
        # previously registered agents appear unknown to this Supervisor.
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
        # Validate before touching persistent or in-memory state.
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
