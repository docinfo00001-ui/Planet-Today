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


def test_default_registry_resolves_a_concrete_adapter_for_every_agent_role():
    from planet_today.agent_workflow_adapters import build_workflow_adapter_registry

    services = build_default_workflow_services(object())
    registry = build_workflow_adapter_registry(services)
    role_tools = {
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
    for agent_id, tool_name in role_tools.items():
        handler, side_effect = registry.resolve_for_agent(agent_id, tool_name)
        assert callable(handler)
        assert side_effect in {"READ_ONLY", "INTERNAL_WRITE"}


def test_media_generation_services_require_their_approval_gates(tmp_path):
    services = build_default_workflow_services(object(), output_dir=tmp_path)
    with pytest.raises(PermissionError, match="Voice profile"):
        services["tts.generate"]({
            "approved_script": "A reviewed script.",
            "language": "en",
            "voice_profile": {"voice": "approved-voice", "owner_approved": False},
            "script_editorially_approved": True,
            "output_path": "voice.wav",
        })
    with pytest.raises(PermissionError, match="editorial approval"):
        services["ffmpeg.assemble"]({
            "image_path": "image.png", "audio_path": "audio.wav",
            "captions_path": "captions.srt", "output_path": "preview.mp4",
            "language": "en", "editorial_approved": False,
        })
    with pytest.raises(PermissionError, match="editorial approval"):
        services["graphics.render"]({
            "headline": "Headline", "language": "en", "story_id": "story-1",
            "source_ids": ["source-1"], "attribution": "Original graphic",
            "output_path": "graphic.svg", "editorial_approved": False,
        })
    with pytest.raises(PermissionError, match="editorial-approved script"):
        services["subtitle.generate"]({
            "approved_script": "Script", "duration_seconds": 10,
            "language": "en", "output_path": "captions.srt",
            "script_editorially_approved": False,
        })
