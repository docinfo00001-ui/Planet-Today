"""Pure presentation helpers for the Streamlit production review surface."""
from __future__ import annotations

from pathlib import Path


_RETRYABLE_STATUSES = {"BLOCKED", "BLOCKED_AUDIO", "BLOCKED_MEDIA", "BLOCKED_QC", "QUEUE_FAILED"}


def should_offer_retry(selected_draft_id: str, last_draft_id: str | None,
                       outcome: dict | None) -> bool:
    """Offer first run for a new draft, or retry only when the prior run was blocked."""
    if selected_draft_id != last_draft_id:
        return True
    return bool(outcome and outcome.get("status") in _RETRYABLE_STATUSES)


def collect_review_artifacts(outcome: dict) -> list[dict]:
    """Return available, current-run review artifacts with safe download metadata."""
    items = []

    def add(label: str, item: dict | None, mime: str, filename: str | None = None):
        path_value = item.get("path") if isinstance(item, dict) else None
        if path_value:
            path = Path(path_value)
            if path.is_file() and path.stat().st_size > 0:
                items.append({
                    "label": label,
                    "path": str(path),
                    "filename": filename or path.name,
                    "mime": mime,
                })

    add("Review manifest", {"path": outcome.get("review_manifest_path")},
        "application/json")
    for language, label in (("en", "English"), ("bn", "Bangla")):
        add(f"{label} MP4", outcome.get("videos", {}).get(language),
            "video/mp4")
        add(f"{label} captions (SRT)", outcome.get("captions", {}).get(language),
            "application/x-subrip")
        audio = outcome.get("preview", {}).get("assets", {}).get("audio", {}).get(language)
        add(f"{label} narration (WAV)", audio, "audio/wav")
    return items
