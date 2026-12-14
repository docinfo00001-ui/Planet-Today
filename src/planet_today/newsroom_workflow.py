"""Single Day 1–12 review-gated newsroom production workflow."""
from __future__ import annotations

from pathlib import Path

from planet_today.production_pipeline import prepare_production_preview
from planet_today.quality_control import inspect_media_package
from planet_today.video_assembly import assemble_video


def run_approved_newsroom_workflow(connection, draft_id: str, output_dir: str | Path,
                                   *, tts_engine=None, ffmpeg: str | None = None,
                                   ffprobe: str | None = None) -> dict:
    """Run approved script → visuals/voice → MP4 → technical QC for both languages.

    The existing upstream workflow (reviewed feeds, research approval, selection,
    script approval and Day 8 human parity sign-off) is enforced by the preview stage.
    Missing real TTS or media tooling returns an explicit blocked result. No upload
    or publishing action exists in this workflow.
    """
    root = Path(output_dir)
    preview = prepare_production_preview(connection, draft_id, root, tts_engine=tts_engine)
    result = {
        "draft_id": draft_id,
        "status": preview["status"],
        "preview": preview,
        "videos": {},
        "quality_control": {},
        "publication_status": "NOT_PUBLISHED",
        "owner_approval_required": True,
    }
    if preview["status"] != "PREVIEW_READY":
        result["status"] = "BLOCKED_AUDIO"
        result["blockers"] = preview.get("audio_errors", {})
        return result

    for language in ("en", "bn"):
        audio = preview["assets"]["audio"][language]
        visual = preview["assets"]["visuals"][language]
        video_path = root / f"{draft_id}-{language}-preview.mp4"
        try:
            import cairosvg
            png_path = root / f"{draft_id}-{language}-title.png"
            cairosvg.svg2png(url=visual["path"], write_to=str(png_path),
                             output_width=1280, output_height=720)
            video = assemble_video(
                image_path=png_path, audio_path=audio["path"],
                output_path=video_path, editorial_approved=True, ffmpeg=ffmpeg,
            )
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            result["status"] = "BLOCKED_VIDEO"
            result.setdefault("blockers", {})[language] = f"{type(exc).__name__}: {exc}"
            continue
        version = preview["language_versions"][language]
        qc = inspect_media_package(
            video_path=video["path"], language=language,
            script_text=version["narration"],
            source_ids=[item["source_id"] for item in version["sources"]],
            captions_language=language, owner_approved=False, ffprobe=ffprobe,
        )
        result["videos"][language] = video
        result["quality_control"][language] = qc

    if result["status"] == "PREVIEW_READY":
        if set(result["videos"]) != {"en", "bn"}:
            result["status"] = "BLOCKED_VIDEO"
        elif any(item["status"] != "PASS" for item in result["quality_control"].values()):
            result["status"] = "BLOCKED_QC"
        else:
            result["status"] = "REVIEW_REQUIRED"
    result["owner_approval_required"] = True
    result["publication_status"] = "NOT_PUBLISHED"
    return result
