"""Pre-publication checks for Planet Today media packages."""
from __future__ import annotations

from pathlib import Path


def inspect_media_package(*, video_path: str | Path, language: str,
                           script_text: str, source_ids: list[str],
                           captions_language: str, owner_approved: bool = False) -> dict:
    """Return QC defects; this function never publishes or uploads content."""
    defects: list[str] = []
    video = Path(video_path)
    if language not in {"en", "bn"}:
        defects.append("language must be en or bn")
    if not video.is_file() or video.stat().st_size == 0:
        defects.append("video file is missing or empty")
    if not isinstance(script_text, str) or not script_text.strip():
        defects.append("approved script text is required")
    if not source_ids or any(not isinstance(item, str) or not item.strip() for item in source_ids):
        defects.append("traceable source IDs are required")
    if captions_language != language:
        defects.append("caption language must match video language")
    if not owner_approved:
        defects.append("owner approval is required before publication")
    return {
        "status": "PASS" if not defects else "FAIL",
        "defects": defects,
        "language": language,
        "publication_status": "NOT_PUBLISHED",
        "owner_approved": owner_approved,
    }
