"""Generate timed SRT caption sidecars from approved bilingual narration."""
from __future__ import annotations
import re
from pathlib import Path


def _stamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02}:{minutes:02}:{seconds:02},{milliseconds:03}"


def generate_srt_captions(text: str, duration_seconds: float, language: str,
                          output_path: str | Path, max_words: int = 12) -> dict:
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("approved narration text is required")
    if duration_seconds <= 0 or max_words < 1:
        raise ValueError("positive duration and max_words are required")
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", text.strip()) if s.strip()]
    chunks = []
    for sentence in sentences:
        words = sentence.split()
        chunks.extend(" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words))
    if not chunks:
        raise ValueError("no caption text could be produced")
    weights = [max(1, len(chunk.split())) for chunk in chunks]
    total = sum(weights)
    cursor, lines = 0.0, []
    for index, (chunk, weight) in enumerate(zip(chunks, weights), start=1):
        end = duration_seconds if index == len(chunks) else cursor + duration_seconds * weight / total
        lines.extend([str(index), f"{_stamp(cursor)} --> {_stamp(end)}", chunk, ""])
        cursor = end
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines), encoding="utf-8")
    return {"path": str(target), "format": "srt", "language": language,
            "caption_count": len(chunks), "duration_seconds": duration_seconds}
