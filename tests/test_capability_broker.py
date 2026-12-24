import sqlite3
import pytest

from planet_today.agent_runtime import ToolRegistry
from planet_today.capability_broker import CapabilityBroker
from planet_today.library_catalog import LibraryCatalog


def setup_broker():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    catalog = LibraryCatalog(connection)
    tool_id = catalog.add_tool(
        name="Universal research fetcher",
        source_url="https://example.org/research-fetcher",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/research-fetcher/LICENSE",
        maintainer="Newsroom Engineering",
        compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
        platform_runtime=["Linux", "Windows", "macOS"],
        permission_scope=["network:read"],
        network_behavior="HTTPS read-only requests to configured sources",
        data_behavior="Reads public source content; no credential access",
        fallback="RSS reader",
    )
    catalog.activate(tool_id, kind="TOOL")
    registry = ToolRegistry()
    registry.register("Universal research fetcher", lambda args: {"query": args["query"]})
    broker = CapabilityBroker(connection, catalog, registry)
    return connection, catalog, registry, broker, tool_id


def test_agents_can_discover_shared_tools_outside_personal_role_kit():
    _, _, _, broker, _ = setup_broker()
    results = broker.discover(agent_id="graphics_design", query="research")
    assert len(results) == 1
    assert results[0]["name"] == "Universal research fetcher"
    assert results[0]["role_compatible"] is False
    assert results[0]["discovery_scope"] == "SHARED_LIBRARY"


def test_execution_requires_an_explicit_scoped_capability_grant():
    _, _, _, broker, _ = setup_broker()
    with pytest.raises(PermissionError):
        broker.execute("graphics_design", "Universal research fetcher",
                       {"query": "public news"}, task_context={"task_id": "t-1"})
    broker.grant_capability(
        agent_id="graphics_design",
        tool_name="Universal research fetcher",
        permission_scopes=["network:read"],
        granted_by="owner",
    )
    result = broker.execute("graphics_design", "Universal research fetcher",
                            {"query": "public news"}, task_context={"task_id": "t-1"})
    assert result == {"query": "public news"}


def test_unreviewed_or_inactive_tools_cannot_be_executed_even_with_grant():
    _, catalog, _, broker, tool_id = setup_broker()
    broker.grant_capability(
        agent_id="news_research",
        tool_name="Universal research fetcher",
        permission_scopes=["network:read"],
        granted_by="owner",
    )
    catalog.connection.execute("UPDATE library_entries SET activation_status=? WHERE entry_id=?", ("REVOKED", tool_id))
    catalog.connection.commit()
    with pytest.raises(PermissionError):
        broker.execute("news_research", "Universal research fetcher",
                       {"query": "test"}, task_context={"task_id": "t-2"})


def test_agent_cannot_grant_itself_new_capabilities():
    _, _, _, broker, _ = setup_broker()
    with pytest.raises(PermissionError):
        broker.grant_capability(
            agent_id="news_research",
            tool_name="Universal research fetcher",
            permission_scopes=["network:read"],
            granted_by="news_research",
        )


def test_publication_side_effect_remains_blocked_without_exact_owner_approval():
    connection, catalog, registry, broker, _ = setup_broker()
    # A registered publication adapter is still denied by the central policy.
    registry.register("publisher.write", lambda args: {"published": True},
                      side_effect="PUBLICATION")
    pub_id = catalog.add_tool(
        name="publisher.write", source_url="https://example.org/publisher",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/publisher/LICENSE",
        maintainer="Newsroom Engineering", compatible_roles=["publishing_analytics"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
        platform_runtime=["Linux"], permission_scope=["youtube:publish"],
        network_behavior="Writes to YouTube API",
        data_behavior="Uploads media and metadata",
        fallback="manual owner-controlled upload",
    )
    catalog.activate(pub_id, kind="TOOL")
    broker.grant_capability(
        agent_id="publishing_analytics", tool_name="publisher.write",
        permission_scopes=["youtube:publish"], granted_by="owner",
    )
    with pytest.raises(PermissionError):
        broker.execute("publishing_analytics", "publisher.write",
                       {"artifact_hash": "sha256:abc"},
                       task_context={"task_id": "t-3"})


def test_all_agents_can_discover_shared_skills_outside_their_personal_role_kit():
    connection, catalog, _, broker, _ = setup_broker()
    skill_id = catalog.add_skill(
        name="Broadcast script structure",
        source_url="https://example.org/skills/broadcast-structure",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/skills/broadcast-structure/LICENSE",
        maintainer="Editorial Engineering",
        compatible_roles=["scriptwriter"],
        prerequisites=["approved research brief"], dependencies=["newsroom style guide"],
        last_reviewed="2026-12-21", security_status="REVIEWED",
        tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    results = broker.discover(agent_id="graphics_design", query="broadcast", kind="SKILL")
    assert len(results) == 1
    assert results[0]["entry_id"] == skill_id
    assert results[0]["role_compatible"] is False
    assert results[0]["discovery_scope"] == "SHARED_LIBRARY"
    assert results[0]["kind"] == "SKILL"


def test_skill_discovery_does_not_require_a_tool_execution_adapter():
    connection, catalog, _, broker, _ = setup_broker()
    skill_id = catalog.add_skill(
        name="Editorial attribution",
        source_url="https://example.org/skills/attribution",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/skills/attribution/LICENSE",
        maintainer="Editorial Engineering",
        compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    results = broker.discover(agent_id="news_research", query="attribution", kind="SKILL")
    assert [item["entry_id"] for item in results] == [skill_id]
