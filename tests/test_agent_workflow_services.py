import pytest

from planet_today.agent_catalog import ROLE_CONTRACTS
from planet_today.agent_workflow_services import build_default_workflow_services


def test_default_workflow_services_provide_a_real_handler_for_each_canonical_role():
    services = build_default_workflow_services(object())
    required_role_tools = {
        "chief_editor": "workflow.plan",
        "news_research": "rss.read",
        "scriptwriter": "script.generate",
        "language_editor": "parity.compare",
        "voice_audio": "tts.generate",
        "video_editor": "ffmpeg.assemble",
        "graphics_design": "graphics.render",
        "subtitle_accessibility": "subtitle.generate",
        "quality_assurance": "qc.run",
        "publishing_analytics": "youtube.metadata.validate",
    }
    assert set(required_role_tools) == set(ROLE_CONTRACTS)
    for agent_id, tool_name in required_role_tools.items():
        assert tool_name in ROLE_CONTRACTS[agent_id]["allowed_tools"]
        assert callable(services[tool_name])


def test_default_workflow_services_reject_path_traversal_for_generated_assets():
    services = build_default_workflow_services(object(), output_dir="outputs/agent-workflows")
    with pytest.raises(PermissionError, match="inside the configured"):
        services["graphics.render"]({
            "editorial_approved": True,
            "headline": "A reviewed headline",
            "language": "en",
            "story_id": "story-1",
            "source_ids": ["source-1"],
            "attribution": "Original Planet Today graphic",
            "output_path": "../../outside.svg",
        })


def test_default_metadata_validation_never_claims_publication():
    services = build_default_workflow_services(object())
    result = services["youtube.metadata.validate"]({
        "owner_approved_artifact_hash": "sha256:abc",
        "metadata_package": {"title": "Review draft", "description": "Draft only", "tags": ["news"]},
    })
    assert result["valid"] is True
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["owner_approval_required"] is True
