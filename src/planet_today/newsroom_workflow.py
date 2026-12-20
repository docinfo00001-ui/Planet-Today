"""Single Day 1–12 review-gated newsroom production workflow."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from planet_today.captions import generate_srt_captions
from planet_today.production_pipeline import prepare_production_preview
from planet_today.quality_control import inspect_media_package
from planet_today.video_assembly import assemble_video


def _write_review_manifest(root: Path, result: dict) -> dict:
    """Persist a hash-bound inventory of generated review artifacts, never an approval."""
    artifacts = {}

    def record(path_value):
        if not path_value:
            return None
        path = Path(path_value)
        if not path.is_file() or path.stat().st_size <= 0:
            return None
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return {"path": str(path), "size_bytes": path.stat().st_size, "sha256": digest.hexdigest()}

    for language in ("en", "bn"):
        language_artifacts = {}
        for category, collection in (("video", result.get("videos", {})),
                                     ("captions", result.get("captions", {}))):
            item = collection.get(language)
            if item:
                entry = record(item.get("path"))
                if entry:
                    language_artifacts[category] = entry
        preview = result.get("preview", {}).get("assets", {})
        audio = preview.get("audio", {}).get(language)
        if audio:
            entry = record(audio.get("path"))
            if entry:
                language_artifacts["audio"] = entry
        visual = preview.get("visuals", {}).get(language, {})
        if visual:
            entry = record(visual.get("path"))
            if entry:
                language_artifacts["title_visual"] = entry
            scenes = [record(scene.get("path")) for scene in visual.get("scene_cards", [])]
            language_artifacts["fact_visuals"] = [item for item in scenes if item]
        if language_artifacts:
            artifacts[language] = language_artifacts

    manifest = {
        "draft_id": result["draft_id"],
        "status": result["status"],
        "voice_mode": result.get("voice_mode", "unknown"),
        "artifacts": artifacts,
        "publication_status": "NOT_PUBLISHED",
        "owner_approval_required": True,
        "note": "Integrity inventory only; hashes do not constitute editorial or publication approval.",
    }
    manifest_path = root / f"{result['draft_id']}-review-manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    result["review_manifest_path"] = str(manifest_path)
    return result


def run_approved_newsroom_workflow(connection, draft_id: str, output_dir: str | Path,
                                   *, tts_engine=None, voice_mode: str = "auto",
                                   ffmpeg: str | None = None,
                                   ffprobe: str | None = None) -> dict:
    """Run approved bilingual script → graphics/voice → captions → MP4 → technical QC."""
    root = Path(output_dir)
    preview = prepare_production_preview(
        connection, draft_id, root, tts_engine=tts_engine, voice_mode=voice_mode
    )
    result = {"draft_id": draft_id, "status": preview["status"], "preview": preview,
              "voice_mode": preview.get("voice_mode", voice_mode),
              "captions": {}, "videos": {}, "quality_control": {},
              "publication_status": "NOT_PUBLISHED", "owner_approval_required": True}
    if preview["status"] != "PREVIEW_READY":
        result["status"] = "BLOCKED_AUDIO"
        result["blockers"] = preview.get("audio_errors", {})
        return _write_review_manifest(root, result)

    for language in ("en", "bn"):
        try:
            import cairosvg
            import soundfile as sf
            audio = preview["assets"]["audio"][language]
            visual = preview["assets"]["visuals"][language]
            png_path = root / f"{draft_id}-{language}-title.png"
            cairosvg.svg2png(url=visual["path"], write_to=str(png_path),
                             output_width=1280, output_height=720)
            scene_paths = [png_path]
            coverage = preview["language_versions"][language].get("fact_coverage", [])
            scene_weights = [max(1, len(preview["language_versions"][language]["opening"].split()))]
            for scene_index, scene in enumerate(visual.get("scene_cards", []), start=1):
                scene_png = root / f"{draft_id}-{language}-fact-{scene_index:02d}.png"
                cairosvg.svg2png(url=scene["path"], write_to=str(scene_png),
                                 output_width=1280, output_height=720)
                scene_paths.append(scene_png)
                scene_weights.append(max(1, len(coverage[scene_index - 1]["excerpt"].split())))
            duration = float(sf.info(audio["path"]).duration)
            total_weight = sum(scene_weights)
            scene_durations = [duration * weight / total_weight for weight in scene_weights]
            captions = generate_srt_captions(
                preview["language_versions"][language]["narration"], duration, language,
                root / f"{draft_id}-{language}.srt",
            )
            video = assemble_video(
                image_path=png_path, scene_images=scene_paths, scene_durations=scene_durations,
                audio_path=audio["path"], captions_path=captions["path"],
                output_path=root / f"{draft_id}-{language}-preview.mp4",
                language=language, editorial_approved=True, ffmpeg=ffmpeg,
            )
            version = preview["language_versions"][language]
            qc = inspect_media_package(
                video_path=video["path"], language=language, script_text=version["narration"],
                source_ids=[item["source_id"] for item in version["sources"]],
                captions_language=language, captions_path=captions["path"],
                owner_approved=False, ffprobe=ffprobe,
            )
            result["captions"][language] = captions
            result["videos"][language] = video
            result["quality_control"][language] = qc
        except Exception as exc:
            # Fail closed for this language. Keep the other language's preview for
            # diagnosis, but never mark the bilingual package review-ready.
            result["status"] = "BLOCKED_MEDIA"
            result.setdefault("blockers", {})[language] = f"{type(exc).__name__}: {exc}"

    if result["status"] != "BLOCKED_MEDIA":
        if set(result["videos"]) != {"en", "bn"}:
            result["status"] = "BLOCKED_MEDIA"
        elif any(item["status"] != "PASS" for item in result["quality_control"].values()):
            result["status"] = "BLOCKED_QC"
        else:
            result["status"] = "REVIEW_REQUIRED"
    return _write_review_manifest(root, result)
