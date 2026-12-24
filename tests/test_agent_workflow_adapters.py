"""Acceptance tests for the canonical agent workflow adapter boundary."""
import pytest

from planet_today.agent_catalog import ROLE_CONTRACTS
from planet_today.agent_workflow_adapters import (
    WorkflowAdapterRegistry,
    build_workflow_adapter_registry,
)


def test_every_canonical_agent_tool_has_a_registered_internal_adapter():
    registry = build_workflow_adapter_registry({
        tool: (lambda payload, _tool=tool: {"handled_by": _tool})
        for contract in ROLE_CONTRACTS.values()
        for tool in contract["allowed_tools"]
    })
    for agent_id, contract in ROLE_CONTRACTS.items():
        for tool_name in contract["allowed_tools"]:
            handler, side_effect = registry.resolve_for_agent(agent_id, tool_name)
            assert handler({"probe": True}) == {"handled_by": tool_name}
            assert side_effect in {"READ_ONLY", "INTERNAL_WRITE"}


def test_unknown_agent_tool_and_missing_service_fail_closed():
    with pytest.raises(KeyError):
        build_workflow_adapter_registry({}).resolve_for_agent("news_research", "web.search")
    registry = build_workflow_adapter_registry({"rss.read": lambda payload: {"ok": True}})
    with pytest.raises(PermissionError):
        registry.resolve_for_agent("chief_editor", "youtube.publish")


def test_adapter_validates_object_input_and_output_and_records_evidence():
    evidence = []
    registry = build_workflow_adapter_registry({
        "rss.read": lambda payload: {"items": [], "count": 0}
    }, evidence_sink=evidence.append)
    handler, _ = registry.resolve_for_agent("news_research", "rss.read")
    assert handler({"feed_id": "bbc-world"}) == {"items": [], "count": 0}
    assert evidence[0]["tool"] == "rss.read"
    assert evidence[0]["status"] == "COMPLETED"
    with pytest.raises(TypeError):
        handler([])
    bad = build_workflow_adapter_registry({"rss.read": lambda payload: object()})
    bad_handler, _ = bad.resolve_for_agent("news_research", "rss.read")
    with pytest.raises(TypeError):
        bad_handler({"feed_id": "bbc-world"})


def test_external_side_effect_tools_are_never_registered_as_internal_adapters():
    registry = WorkflowAdapterRegistry()
    with pytest.raises(PermissionError):
        registry.register("youtube.publish", "publishing_analytics",
                          lambda payload: {"published": True},
                          side_effect="PUBLICATION")


def test_invalid_tool_side_effect_classification_fails_closed():
    registry = WorkflowAdapterRegistry()
    with pytest.raises(ValueError, match="Unsupported workflow adapter side-effect classification"):
        registry.register("task.read", "chief_editor", lambda payload: {"ok": True},
                          side_effect="UNKNOWN")
