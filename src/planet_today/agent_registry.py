"""Small in-memory registry for Supervisor-managed agent definitions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentDefinition:
    agent_id: str
    name: str
    role: str
    enabled: bool = True


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: dict[str, AgentDefinition] = {}

    def register(self, agent: AgentDefinition) -> None:
        if not agent.agent_id.strip():
            raise ValueError("agent_id must not be empty")
        if not agent.name.strip() or not agent.role.strip():
            raise ValueError("agent name and role are required")
        if agent.agent_id in self._agents:
            raise ValueError(f"Agent already registered: {agent.agent_id}")
        self._agents[agent.agent_id] = agent

    def get(self, agent_id: str) -> AgentDefinition:
        try:
            return self._agents[agent_id]
        except KeyError as exc:
            raise KeyError(f"Unknown agent: {agent_id}") from exc

    def list_agents(self, *, enabled_only: bool = False) -> list[AgentDefinition]:
        agents = list(self._agents.values())
        if enabled_only:
            agents = [agent for agent in agents if agent.enabled]
        return sorted(agents, key=lambda agent: agent.agent_id)
