"""Pre-publication checks for Planet Today media packages."""
from __future__ import annotations

from pathlib import Path


def inspect_media_package(*, video_path: str | Path, language: str,
                           script_text: str, source_ids: list[str],
                           captions_language: str, captions_path: str | Path | None = None,
                           owner_approved: bool = False) -> dict:
    """Run structural QC independently from the owner's final release decision."""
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
    if captions_path is not None:
        captions = Path(captions_path)
        if not captions.is_file() or captions.stat().st_size == 0:
            defects.append("caption sidecar is missing or empty")
    qc_passed = not defects
    release_status = ("BLOCKED_QC_FAILURE" if not qc_passed else
                      "OWNER_APPROVED" if owner_approved else "BLOCKED_OWNER_APPROVAL")
    return {
        "status": "PASS" if qc_passed else "FAIL", "defects": defects,
        "language": language, "qc_passed": qc_passed,
        "release_status": release_status, "publication_status": "NOT_PUBLISHED",
        "owner_approved": owner_approved,
    }
