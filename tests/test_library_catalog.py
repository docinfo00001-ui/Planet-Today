import sqlite3
import pytest

from planet_today.library_catalog import LibraryCatalog


def make_catalog():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    return LibraryCatalog(connection)


def test_skill_and_tool_libraries_are_separate_and_searchable():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="News verification",
        source_url="https://example.org/skills/news-verification",
        version="1.2.0", license_id="Apache-2.0",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/skills/news-verification/LICENSE",
        maintainer="Editorial Engineering",
        compatible_roles=["news_research", "quality_assurance"],
        prerequisites=["source evaluation"],
        dependencies=["claim-evidence schema"],
        last_reviewed="2026-12-21",
        security_status="REVIEWED",
    )
    tool_id = catalog.add_tool(
        name="FFmpeg",
        source_url="https://ffmpeg.org/",
        version="7.1",
        license_id="LGPL-2.1-or-later",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://ffmpeg.org/legal.html",
        maintainer="FFmpeg Project",
        compatible_roles=["video_editor", "quality_assurance"],
        prerequisites=["supported OS"],
        dependencies=["system codecs"],
        last_reviewed="2026-12-21",
        security_status="REVIEWED",
        platform_runtime=["Linux", "Windows", "macOS"],
        permission_scope=["read approved media", "write generated media"],
        network_behavior="No network required for local processing",
        data_behavior="Processes supplied media files locally",
        fallback="CPU software codec",
    )
    assert catalog.search(kind="SKILL", query="verification")[0]["entry_id"] == skill_id
    assert catalog.search(kind="TOOL", query="FFmpeg")[0]["entry_id"] == tool_id
    assert catalog.search(kind="SKILL", query="FFmpeg") == []


def test_unverified_or_source_available_entry_cannot_be_activated():
    catalog = make_catalog()
    entry_id = catalog.add_skill(
        name="Unreviewed skill",
        source_url="https://example.org/source",
        version="main", license_id="UNKNOWN",
        license_status="UNVERIFIED",
        license_evidence_url=None,
        maintainer="Unknown",
        compatible_roles=["scriptwriter"],
        prerequisites=[], dependencies=[],
        last_reviewed="2026-12-21",
        security_status="PENDING",
    )
    with pytest.raises(PermissionError):
        catalog.activate(entry_id, kind="SKILL")


def test_activation_requires_verified_license_security_and_tests():
    catalog = make_catalog()
    entry_id = catalog.add_tool(
        name="Reviewed tool",
        source_url="https://example.org/tool",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/tool/LICENSE",
        maintainer="Maintainer",
        compatible_roles=["chief_editor"],
        prerequisites=[], dependencies=[],
        last_reviewed="2026-12-21",
        security_status="REVIEWED",
        platform_runtime=["Linux"],
        permission_scope=["local read/write"],
        network_behavior="none",
        data_behavior="local files only",
        fallback="manual process",
        tests_status="PASSED",
    )
    catalog.activate(entry_id, kind="TOOL")
    assert catalog.get(entry_id, kind="TOOL")["activation_status"] == "ACTIVE"


def test_tool_requires_runtime_permissions_and_data_behavior():
    catalog = make_catalog()
    with pytest.raises(ValueError):
        catalog.add_tool(
            name="Incomplete tool", source_url="https://example.org",
            version="1", license_id="MIT",
            license_status="VERIFIED_OPEN_SOURCE",
            license_evidence_url="https://example.org/LICENSE",
            maintainer="Maintainer", compatible_roles=["chief_editor"],
            prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
            security_status="REVIEWED", platform_runtime=[],
            permission_scope=[], network_behavior="", data_behavior="",
            fallback="manual",
        )


def test_library_entries_are_append_only_versioned_records():
    catalog = make_catalog()
    first = catalog.add_skill(
        name="Fact check", source_url="https://example.org/fact-check",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/LICENSE",
        maintainer="Team", compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    second = catalog.add_skill(
        name="Fact check", source_url="https://example.org/fact-check",
        version="2.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/LICENSE",
        maintainer="Team", compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
        supersedes_id=first,
    )
    assert catalog.get(first, kind="SKILL")["version"] == "1.0.0"
    assert catalog.get(second, kind="SKILL")["supersedes_id"] == first


def test_personal_agent_kits_pin_reviewed_skill_and_tool_versions():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="Bilingual editorial parity",
        source_url="https://example.org/parity-skill",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/parity-skill/LICENSE",
        maintainer="Newsroom Engineering", compatible_roles=["language_editor"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    catalog.assign_personal_kit(agent_id="language_editor", entry_id=skill_id, kind="SKILL")
    kit = catalog.list_personal_kit(agent_id="language_editor", kind="SKILL")
    assert len(kit) == 1
    assert kit[0]["pinned_version"] == "1.0.0"
    assert kit[0]["entry_id"] == skill_id


def test_agents_cannot_assign_their_own_personal_kit_entries():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="Editorial skill", source_url="https://example.org/editorial",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/editorial/LICENSE",
        maintainer="Newsroom Engineering", compatible_roles=["scriptwriter"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    with pytest.raises(PermissionError):
        catalog.assign_personal_kit(
            agent_id="scriptwriter", entry_id=skill_id, kind="SKILL",
            assigned_by="scriptwriter",
        )


def test_agents_can_request_shared_skill_or_tool_and_owner_can_fulfill_request():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="Bangla-English parity",
        source_url="https://example.org/parity",
        version="2.1.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/parity/LICENSE",
        maintainer="Editorial Engineering", compatible_roles=["language_editor"],
        prerequisites=["approved source script"], dependencies=["language glossary"],
        last_reviewed="2026-12-21", security_status="REVIEWED",
        tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    request_id = catalog.request_kit_entry(
        agent_id="language_editor", kind="SKILL",
        query="bilingual semantic parity", rationale="Need parity checks for every paired script",
    )
    request = catalog.get_kit_request(request_id)
    assert request["status"] == "REQUESTED"
    assert request["agent_id"] == "language_editor"

    fulfilled = catalog.fulfill_kit_request(
        request_id, entry_id=skill_id, reviewed_by="owner"
    )
    assert fulfilled["status"] == "FULFILLED"
    kit = catalog.list_personal_kit(agent_id="language_editor", kind="SKILL")
    assert [(item["entry_id"], item["pinned_version"]) for item in kit] == [(skill_id, "2.1.0")]


def test_kit_request_rejects_non_owner_fulfillment_and_incompatible_entry():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="Audio mastering", source_url="https://example.org/audio",
        version="1.0", license_id="MIT", license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/audio/LICENSE",
        maintainer="Audio Team", compatible_roles=["voice_audio"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    request_id = catalog.request_kit_entry(
        agent_id="scriptwriter", kind="SKILL",
        query="audio mastering", rationale="Potential later use",
    )
    with pytest.raises(PermissionError, match="Only the owner"):
        catalog.fulfill_kit_request(request_id, entry_id=skill_id, reviewed_by="scriptwriter")
    with pytest.raises(ValueError, match="not compatible"):
        catalog.fulfill_kit_request(request_id, entry_id=skill_id, reviewed_by="owner")
    assert catalog.get_kit_request(request_id)["status"] == "REQUESTED"


def test_kit_request_cannot_be_fulfilled_twice_or_with_inactive_entry():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="Editorial style", source_url="https://example.org/style",
        version="1.0", license_id="MIT", license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/style/LICENSE",
        maintainer="Editorial Team", compatible_roles=["scriptwriter"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    request_id = catalog.request_kit_entry(
        agent_id="scriptwriter", kind="SKILL", query="style guide",
        rationale="Need consistent scripts",
    )
    with pytest.raises(PermissionError, match="active"):
        catalog.fulfill_kit_request(request_id, entry_id=skill_id, reviewed_by="owner")
    catalog.activate(skill_id, kind="SKILL")
    catalog.fulfill_kit_request(request_id, entry_id=skill_id, reviewed_by="owner")
    with pytest.raises(ValueError, match="REQUESTED"):
        catalog.fulfill_kit_request(request_id, entry_id=skill_id, reviewed_by="owner")


def test_owner_can_reject_request_and_request_history_is_retained():
    catalog = make_catalog()
    request_id = catalog.request_kit_entry(
        agent_id="news_research", kind="TOOL",
        query="source evidence reader", rationale="Need to capture attributable source evidence",
    )
    rejected = catalog.reject_kit_request(request_id, reviewed_by="owner")
    assert rejected["status"] == "REJECTED"
    assert rejected["reviewed_by"] == "owner"
    assert catalog.list_kit_requests(status="REQUESTED") == []
    assert catalog.list_kit_requests(status="REJECTED")[0]["request_id"] == request_id
    assert catalog.list_kit_requests(status="ALL")[0]["rationale"].startswith("Need to capture")


def test_kit_request_input_and_kind_are_validated():
    catalog = make_catalog()
    with pytest.raises(ValueError, match="kind"):
        catalog.request_kit_entry(
            agent_id="news_research", kind="PLUGIN",
            query="browser", rationale="Need source pages",
        )
    with pytest.raises(ValueError, match="required"):
        catalog.request_kit_entry(
            agent_id="news_research", kind="TOOL", query=" ",
            rationale="Need source pages",
        )


def test_kit_request_must_target_one_of_the_ten_canonical_agents():
    catalog = make_catalog()
    with pytest.raises(ValueError, match="ten canonical newsroom agents"):
        catalog.request_kit_entry(
            agent_id="unknown_agent", kind="SKILL",
            query="research", rationale="Unknown agent should not receive a kit request",
        )


def test_personal_kit_assignment_rejects_incompatible_agent_role():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="Bilingual editorial parity",
        source_url="https://example.org/parity",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/parity/LICENSE",
        maintainer="Newsroom Engineering",
        compatible_roles=["language_editor"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    with pytest.raises(ValueError, match="not compatible"):
        catalog.assign_personal_kit(
            agent_id="news_research", entry_id=skill_id, kind="SKILL",
        )
    assert catalog.list_personal_kit(agent_id="news_research") == []


def test_personal_kit_assignment_rejects_noncanonical_agent():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="General newsroom skill",
        source_url="https://example.org/general",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/general/LICENSE",
        maintainer="Newsroom Engineering",
        compatible_roles=["chief_editor"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    catalog.activate(skill_id, kind="SKILL")
    with pytest.raises(ValueError, match="canonical newsroom agent"):
        catalog.assign_personal_kit(
            agent_id="unknown_agent", entry_id=skill_id, kind="SKILL",
        )


def test_list_personal_kit_rejects_noncanonical_agent_ids():
    import pytest

    catalog = make_catalog()
    for agent_id in ("unknown_agent", ""):
        with pytest.raises(ValueError, match="ten canonical newsroom agents"):
            catalog.list_personal_kit(agent_id=agent_id)
    with pytest.raises(ValueError, match="ten canonical newsroom agents"):
        catalog.list_personal_kit(agent_id=None)


def test_list_personal_kit_returns_empty_for_known_agent_without_assignments():
    catalog = make_catalog()
    assert catalog.list_personal_kit(agent_id="news_research") == []



def test_personal_kit_coverage_report_tracks_both_kits_for_all_ten_agents():
    from planet_today.agent_catalog import AGENT_ROLES

    catalog = make_catalog()
    report = catalog.personal_kit_coverage_report()

    assert len(report) == 10
    assert {item["agent_id"] for item in report} == {
        role.agent_id for role in AGENT_ROLES
    }
    assert all(item["skill_count"] == 0 for item in report)
    assert all(item["tool_count"] == 0 for item in report)
    assert all(item["missing_kinds"] == ["SKILL", "TOOL"] for item in report)
    assert all(item["status"] == "INCOMPLETE" for item in report)


def test_personal_kit_coverage_report_updates_after_role_compatible_assignments():
    catalog = make_catalog()
    skill_id = catalog.add_skill(
        name="News research evidence mapping",
        source_url="https://example.org/research-skill",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/research-skill/LICENSE",
        maintainer="Editorial Engineering",
        compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
    )
    tool_id = catalog.add_tool(
        name="Research source parser",
        source_url="https://example.org/research-tool",
        version="1.0.0", license_id="MIT",
        license_status="VERIFIED_OPEN_SOURCE",
        license_evidence_url="https://example.org/research-tool/LICENSE",
        maintainer="Editorial Engineering",
        compatible_roles=["news_research"],
        prerequisites=[], dependencies=[], last_reviewed="2026-12-21",
        security_status="REVIEWED", tests_status="PASSED",
        platform_runtime=["python>=3.11"],
        permission_scope=["read:approved_source_documents"],
        network_behavior="No network access during execution",
        data_behavior="Processes supplied source text only",
        fallback="Manual source review",
    )
    catalog.activate(skill_id, kind="SKILL")
    catalog.activate(tool_id, kind="TOOL")
    catalog.assign_personal_kit(agent_id="news_research", entry_id=skill_id, kind="SKILL")
    catalog.assign_personal_kit(agent_id="news_research", entry_id=tool_id, kind="TOOL")

    report = {item["agent_id"]: item for item in catalog.personal_kit_coverage_report()}
    assert report["news_research"]["skill_count"] == 1
    assert report["news_research"]["tool_count"] == 1
    assert report["news_research"]["missing_kinds"] == []
    assert report["news_research"]["status"] == "POPULATED"
    assert report["scriptwriter"]["status"] == "INCOMPLETE"
