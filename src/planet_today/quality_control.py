"""Technical and provenance QC for review-only Planet Today media packages."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def inspect_media_package(*, video_path: str | Path, language: str,
                          script_text: str, source_ids: list[str],
                          captions_language: str, owner_approved: bool = False,
                          ffprobe: str | None = None) -> dict:
    defects: list[str] = []
    video = Path(video_path)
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
                    duration = float(data.get("format", {}).get("duration", 0))
                    metadata = {
                        "video_codec": video_stream.get("codec_name"),
                        "audio_codec": audio_stream.get("codec_name"),
                        "width": video_stream.get("width"),
                        "height": video_stream.get("height"),
                        "duration_seconds": duration,
                    }
                    if metadata["video_codec"] != "h264":
                        defects.append("video codec must be H.264")
                    if metadata["audio_codec"] != "aac":
                        defects.append("audio codec must be AAC")
                    if (metadata["width"], metadata["height"]) != (1280, 720):
                        defects.append("video dimensions must be 1280x720")
                    if duration <= 0:
                        defects.append("video duration must be greater than zero")
                except (ValueError, StopIteration, TypeError, json.JSONDecodeError):
                    defects.append("video is missing valid video/audio streams or metadata")

    passed = not defects
    release_status = ("BLOCKED_QC_FAILURE" if not passed else
                      "BLOCKED_OWNER_APPROVAL" if not owner_approved else "OWNER_APPROVED")
    return {
        "status": "PASS" if passed else "FAIL", "defects": defects,
        "metadata": metadata, "language": language, "qc_passed": passed,
        "release_status": release_status, "publication_status": "NOT_PUBLISHED",
        "owner_approved": owner_approved,
    }
