"""Technical, caption and provenance QC for review-only Planet Today media packages."""
from __future__ import annotations
import json
import shutil
import subprocess
from pathlib import Path
from planet_today.captions import validate_srt_captions


def inspect_media_package(*, video_path: str | Path, language: str,
                          script_text: str, source_ids: list[str],
                          captions_language: str, captions_path: str | Path,
                          owner_approved: bool = False,
                          ffprobe: str | None = None) -> dict:
    defects: list[str] = []
    video, captions = Path(video_path), Path(captions_path)
    if language not in {"en", "bn"}:
        defects.append("language must be en or bn")
    if not video.is_file() or video.stat().st_size <= 0:
        defects.append("video file is missing or empty")
    if not isinstance(script_text, str) or not script_text.strip():
        defects.append("approved script text is required")
    if not source_ids or any(not isinstance(item, str) or not item.strip() for item in source_ids):
        defects.append("traceable source IDs are required")
    if captions_language != language:
        defects.append("caption language must match video language")
    if not captions.is_file() or captions.stat().st_size <= 0:
        defects.append("caption sidecar is missing or empty")
    elif not captions.read_text(encoding="utf-8").strip():
        defects.append("caption sidecar is empty")

    metadata = {}
    probe = ffprobe or shutil.which("ffprobe")
    if video.is_file() and video.stat().st_size > 0:
        if not probe:
            defects.append("ffprobe is not installed; technical media metadata is unverified")
        else:
            result = subprocess.run(
                [probe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                capture_output=True, text=True, check=False,
            )
            if result.returncode != 0:
                defects.append("ffprobe could not read the generated video")
            else:
                try:
                    data = json.loads(result.stdout)
                    streams = data.get("streams", [])
                    video_stream = next(s for s in streams if s.get("codec_type") == "video")
                    audio_stream = next(s for s in streams if s.get("codec_type") == "audio")
                    subtitle_stream = next(s for s in streams if s.get("codec_type") == "subtitle")
                    duration = float(data.get("format", {}).get("duration", 0))
                    expected_tag = "eng" if language == "en" else "ben"
                    subtitle_tag = subtitle_stream.get("tags", {}).get("language")
                    metadata = {
                        "video_codec": video_stream.get("codec_name"),
                        "audio_codec": audio_stream.get("codec_name"),
                        "subtitle_codec": subtitle_stream.get("codec_name"),
                        "subtitle_language": subtitle_tag,
                        "width": video_stream.get("width"), "height": video_stream.get("height"),
                        "duration_seconds": duration,
                    }
                    if metadata["video_codec"] != "h264": defects.append("video codec must be H.264")
                    if metadata["audio_codec"] != "aac": defects.append("audio codec must be AAC")
                    if metadata["subtitle_codec"] != "mov_text": defects.append("embedded subtitle codec must be mov_text")
                    if subtitle_tag != expected_tag: defects.append("embedded subtitle language tag does not match video language")
                    if (metadata["width"], metadata["height"]) != (1280, 720):
                        defects.append("video dimensions must be 1280x720")
                    if duration <= 0: defects.append("video duration must be greater than zero")
                except (ValueError, StopIteration, TypeError, json.JSONDecodeError):
                    defects.append("video is missing valid video/audio/subtitle streams or metadata")

    metadata["forced_alignment_verified"] = False
    metadata["caption_sync_review_required"] = True
    if metadata.get("duration_seconds"):
        caption_validation = validate_srt_captions(
            captions, script_text, metadata["duration_seconds"]
        )
        metadata["caption_timing_method"] = caption_validation.get(
            "timing_method", "unknown"
        )
        if not caption_validation["valid"]:
            defects.extend(caption_validation["errors"])

    passed = not defects
    release_status = ("BLOCKED_QC_FAILURE" if not passed else
                      "BLOCKED_OWNER_APPROVAL" if not owner_approved else "OWNER_APPROVED")
    return {"status": "PASS" if passed else "FAIL", "defects": defects,
            "metadata": metadata, "language": language, "qc_passed": passed,
            "release_status": release_status, "publication_status": "NOT_PUBLISHED",
            "owner_approved": owner_approved}
