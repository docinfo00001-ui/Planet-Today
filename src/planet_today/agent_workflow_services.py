"""Concrete, local workflow services for each canonical newsroom role.

This module intentionally exposes only internal, review-gated operations. It
never publishes, schedules publication, or performs arbitrary outbound writes.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from planet_today.ai_research_analyst import analyze_research_brief
from planet_today.ai_script_drafts import generate_bilingual_script
from planet_today.captions import generate_srt_captions
from planet_today.fact_checking import story_fact_check_status
from planet_today.llm_provider import call_configured_model
from planet_today.maya_tts import generate_maya_preview
from planet_today.production_pipeline import _opening_and_closing
from planet_today.quality_control import inspect_media_package
from planet_today.research_subsystem import run_live_research_cycle
from planet_today.script_acceptance import validate_bilingual_script_package
from planet_today.video_assembly import assemble_video
from planet_today.visual_assets import create_story_title_card


def _required_string(payload: dict[str, Any], key: str) -> str:
    value = payload.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return value.strip()


def _contained_path(root: Path, value: str, field: str) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved_root = root.resolve()
    resolved = candidate.resolve()
    if resolved != resolved_root and resolved_root not in resolved.parents:
        raise PermissionError(f"{field} must remain inside the configured production output directory")
    return resolved


def build_default_workflow_services(connection, *, output_dir: str | Path = "outputs/agent-workflows",
                                    tts_engine=None) -> dict[str, Any]:
    """Build concrete handlers for the ten canonical roles using existing app services."""
    root = Path(output_dir).resolve()

    def chief_editor_plan(args):
        task = args.get("approved_research_brief_or_task")
        if not isinstance(task, (dict, str)) or not task:
            raise ValueError("approved_research_brief_or_task must be a non-empty object or string")
        return {
            "assignment_plan": [
                {"agent_id": "news_research", "objective": "verify attributable source evidence"},
                {"agent_id": "scriptwriter", "objective": "draft from approved research only"},
                {"agent_id": "language_editor", "objective": "validate Bangla-English parity"},
                {"agent_id": "voice_audio", "objective": "prepare review-only narration"},
                {"agent_id": "video_editor", "objective": "assemble review-only media"},
                {"agent_id": "graphics_design", "objective": "render source-attributed graphics"},
                {"agent_id": "subtitle_accessibility", "objective": "generate and validate captions"},
                {"agent_id": "quality_assurance", "objective": "run independent package checks"},
                {"agent_id": "publishing_analytics", "objective": "validate metadata only"},
            ],
            "handoff_ids": [],
            "escalations": ["Human editor approval is required before production and publication."],
        }

    def research_rss_read(args):
        feed_id = _required_string(args, "feed_id")
        feed = connection.execute(
            "SELECT feed_id FROM feed_registry WHERE feed_id=? AND status='REVIEWED' AND active=1",
            (feed_id,),
        ).fetchone()
        if feed is None:
            raise PermissionError("RSS source is not currently reviewed and active")
        result = run_live_research_cycle(connection, feed_id, actor="agent:news_research")
        return {
            "feed_id": feed_id,
            "parsed_items": result["parsed_items"],
            "inserted_sources": result["inserted_sources"],
            "brief_count": result["brief_count"],
            "human_review_required": True,
            "publication_status": "NOT_PUBLISHED",
        }

    def script_generate(args):
        brief_input = args.get("approved_research_brief")
        decision_input = args.get("editorial_decision")
        if not isinstance(brief_input, dict) or not isinstance(decision_input, dict):
            raise TypeError("approved_research_brief and editorial_decision must be objects")
        brief_id = _required_string(brief_input, "brief_id")
        decision_id = _required_string(decision_input, "decision_id")
        row = connection.execute(
            "SELECT payload_json,editorial_status FROM research_briefs WHERE brief_id=?",
            (brief_id,),
        ).fetchone()
        decision = connection.execute(
            "SELECT decision_id,decision FROM editorial_decisions WHERE brief_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1",
            (brief_id,),
        ).fetchone()
        if row is None or row["editorial_status"] != "APPROVED":
            raise PermissionError("Script generation requires an approved research brief")
        if decision is None or decision["decision"] != "SELECTED" or decision["decision_id"] != decision_id:
            raise PermissionError("Script generation requires the current editorial selection")
        brief = json.loads(row["payload_json"])
        stories = brief.get("stories", [])
        if not stories or not all(
            story.get("story_id") and story_fact_check_status(connection, story["story_id"])["ready"]
            for story in stories
        ):
            raise PermissionError("Every story must pass the evidence fact-check gate")
        for story in stories:
            story["fact_check_status"] = story_fact_check_status(connection, story["story_id"])
        analysis = analyze_research_brief({"stories": stories}, call_configured_model)
        script = generate_bilingual_script(brief, analysis, call_configured_model)
        return {
            "script": script,
            "attributions": sorted({source_id for lang in script["languages"].values()
                                    for source_id in lang["source_ids"]}),
            "source_references": sorted({source_id for lang in script["languages"].values()
                                         for source_id in lang["source_ids"]}),
        }

    def language_parity_compare(args):
        package = args.get("package")
        if not isinstance(package, dict):
            raise TypeError("package must be a JSON object")
        errors = validate_bilingual_script_package(package)
        return {"valid": not errors, "errors": errors, "human_semantic_review_required": True}

    def voice_tts_generate(args):
        text = _required_string(args, "approved_script")
        language = _required_string(args, "language")
        voice_profile = args.get("voice_profile")
        if not isinstance(voice_profile, dict):
            raise TypeError("voice_profile must be an object with voice and approval fields")
        voice = _required_string(voice_profile, "voice")
        if voice_profile.get("owner_approved") is not True:
            raise PermissionError("Voice profile must be owner-approved")
        if args.get("script_editorially_approved") is not True:
            raise PermissionError("TTS requires an editorial-approved script")
        output_path = _contained_path(root, _required_string(args, "output_path"), "output_path")
        return generate_maya_preview(
            text=text, language=language, voice=voice, output_path=output_path,
            script_editorially_approved=True, engine=tts_engine,
        )

    def video_assemble(args):
        if args.get("editorial_approved") is not True:
            raise PermissionError("Video assembly requires editorial approval")
        output_path = _contained_path(root, _required_string(args, "output_path"), "output_path")
        return assemble_video(
            image_path=_contained_path(root, _required_string(args, "image_path"), "image_path"),
            audio_path=_contained_path(root, _required_string(args, "audio_path"), "audio_path"),
            captions_path=_contained_path(root, _required_string(args, "captions_path"), "captions_path"),
            output_path=output_path,
            language=_required_string(args, "language"),
            editorial_approved=True,
            scene_images=[_contained_path(root, item, "scene_images")
                          for item in args.get("scene_images", [])] or None,
            scene_durations=args.get("scene_durations"),
        )

    def graphics_render(args):
        if args.get("editorial_approved") is not True:
            raise PermissionError("Graphics rendering requires editorial approval")
        output_path = _contained_path(root, _required_string(args, "output_path"), "output_path")
        return create_story_title_card(
            headline=_required_string(args, "headline"),
            language=_required_string(args, "language"),
            story_id=_required_string(args, "story_id"),
            source_ids=args.get("source_ids"),
            attribution=_required_string(args, "attribution"),
            output_path=output_path,
            approved=True,
        )

    def subtitle_generate(args):
        if args.get("script_editorially_approved") is not True:
            raise PermissionError("Subtitle generation requires an editorial-approved script")
        output_path = _contained_path(root, _required_string(args, "output_path"), "output_path")
        return generate_srt_captions(
            text=_required_string(args, "approved_script"),
            duration_seconds=args.get("duration_seconds"),
            language=_required_string(args, "language"),
            output_path=output_path,
        )

    def qa_run(args):
        return inspect_media_package(
            video_path=_contained_path(root, _required_string(args, "video_path"), "video_path"),
            language=_required_string(args, "language"),
            script_text=_required_string(args, "script_text"),
            source_ids=args.get("source_ids"),
            captions_language=_required_string(args, "captions_language"),
            captions_path=_contained_path(root, _required_string(args, "captions_path"), "captions_path"),
            owner_approved=False,
        )

    def metadata_validate(args):
        package = args.get("metadata_package")
        if not isinstance(package, dict):
            raise TypeError("metadata_package must be a JSON object")
        errors = []
        for field in ("title", "description"):
            if not isinstance(package.get(field), str) or not package[field].strip():
                errors.append(f"{field} is required")
        tags = package.get("tags", [])
        if not isinstance(tags, list) or any(not isinstance(tag, str) or not tag.strip() for tag in tags):
            errors.append("tags must be a list of non-empty strings")
        if ("owner_approved_artifact_hash" in args
                and not isinstance(args["owner_approved_artifact_hash"], str)):
            errors.append("owner_approved_artifact_hash must be a string")
        return {
            "valid": not errors, "errors": errors,
            "upload_readiness": "READY_FOR_OWNER_REVIEW" if not errors else "BLOCKED",
            "publication_status": "NOT_PUBLISHED",
            "owner_approval_required": True,
        }

    return {
        "workflow.plan": chief_editor_plan,
        "rss.read": research_rss_read,
        "script.generate": script_generate,
        "parity.compare": language_parity_compare,
        "tts.generate": voice_tts_generate,
        "ffmpeg.assemble": video_assemble,
        "graphics.render": graphics_render,
        "subtitle.generate": subtitle_generate,
        "qc.run": qa_run,
        "youtube.metadata.validate": metadata_validate,
    }
