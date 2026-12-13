import pytest

from planet_today.agent_registry import AgentDefinition, AgentRegistry


def test_register_and_list_agents():
    registry = AgentRegistry()
    registry.register(AgentDefinition("research", "Research Agent", "Research"))
    registry.register(AgentDefinition("draft", "Script Agent", "Writing", enabled=False))

    assert registry.get("research").name == "Research Agent"
    assert [a.agent_id for a in registry.list_agents(enabled_only=True)] == ["research"]


def test_duplicate_agent_id_is_rejected():
    registry = AgentRegistry()
    agent = AgentDefinition("research", "Research Agent", "Research")
    registry.register(agent)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(agent)


def test_empty_agent_id_is_rejected():
    registry = AgentRegistry()

    with pytest.raises(ValueError, match="must not be empty"):
        registry.register(AgentDefinition(" ", "Invalid", "Unknown"))
