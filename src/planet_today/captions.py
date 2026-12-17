"""Generate timed SRT caption sidecars from approved bilingual narration."""
from __future__ import annotations
import math
import re
from pathlib import Path


def _is_finite_positive_duration(value: object) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value > 0
    )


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
    if not _is_finite_positive_duration(duration_seconds):
        raise ValueError("duration must be finite positive seconds")
    if not isinstance(max_words, int) or isinstance(max_words, bool) or max_words < 1:
        raise ValueError("max_words must be a positive integer")
    sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", text.strip()) if s.strip()]
    chunks = []
    for sentence in sentences:
        words = sentence.split()
        chunks.extend(" ".join(words[i:i + max_words]) for i in range(0, len(words), max_words))
    if not chunks:
        raise ValueError("no caption text could be produced")
    weights = [max(1, len(chunk.split())) for chunk in chunks]
    total = sum(weights)
    milliseconds_value = duration_seconds * 1000
    if not math.isfinite(milliseconds_value):
        raise ValueError("duration is too large to represent in SRT milliseconds")
    total_milliseconds = round(milliseconds_value)
    if total_milliseconds < len(chunks):
        raise ValueError("duration is too short to represent every caption cue")

    cursor_milliseconds, cumulative_weight, lines = 0, 0, []
    for index, (chunk, weight) in enumerate(zip(chunks, weights), start=1):
        cumulative_weight += weight
        if index == len(chunks):
            end_milliseconds = total_milliseconds
        else:
            ideal_end = round(total_milliseconds * cumulative_weight / total)
            remaining_cues = len(chunks) - index
            end_milliseconds = max(
                cursor_milliseconds + 1,
                min(total_milliseconds - remaining_cues, ideal_end),
            )
        lines.extend([
            str(index),
            f"{_stamp(cursor_milliseconds / 1000)} --> {_stamp(end_milliseconds / 1000)}",
            chunk,
            "",
        ])
        cursor_milliseconds = end_milliseconds
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(lines), encoding="utf-8")
    return {"path": str(target), "format": "srt", "language": language,
            "caption_count": len(chunks), "duration_seconds": duration_seconds}


def validate_srt_captions(path: str | Path, script_text: str,
                          media_duration_seconds: float) -> dict:
    """Validate SRT structure, timeline bounds and exact narration text parity.

    This is structural validation only; proportional word timing is not forced
    alignment and cannot prove that cues synchronize with spoken audio.
    """
    target = Path(path)
    errors: list[str] = []
    if not target.is_file() or target.stat().st_size == 0:
        return {"valid": False, "cue_count": 0, "errors": ["caption file is missing or empty"]}
    if not _is_finite_positive_duration(media_duration_seconds):
        return {"valid": False, "cue_count": 0, "errors": ["media duration must be finite positive seconds"]}

    content = target.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").strip()
    # Split only on actual blank lines; generic \s also consumes line breaks
    # and can merge/drop cue boundaries in otherwise valid SRT files.
    blocks = [block for block in re.split(r"\n[ \t]*\n+", content) if block.strip()]
    normalized_captions = []
    previous_end = 0.0
    first_start = None
    final_end = None

    def seconds(value: str) -> float:
        match = re.fullmatch(r"\s*(\d{2,}):(\d{2}):(\d{2}),(\d{3})\s*", value)
        if not match:
            raise ValueError("invalid SRT timestamp")
        hours, minutes, seconds_value, millis = map(int, match.groups())
        if minutes >= 60 or seconds_value >= 60:
            raise ValueError("invalid SRT timestamp range")
        return hours * 3600 + minutes * 60 + seconds_value + millis / 1000

    for expected_index, block in enumerate(blocks, start=1):
        lines = block.strip().splitlines()
        if len(lines) < 3 or " --> " not in lines[1]:
            errors.append(f"cue {expected_index} has invalid SRT structure")
            continue
        try:
            index = int(lines[0].strip())
            start_value, end_value = lines[1].split(" --> ", 1)
            start = seconds(start_value)
            end = seconds(end_value)
        except (ValueError, TypeError):
            errors.append(f"cue {expected_index} has invalid SRT timestamps")
            continue
        cue_text = "\n".join(lines[2:]).strip()
        if index != expected_index:
            errors.append(f"cue index {index} is not sequential")
        if start >= end:
            errors.append(f"cue {index} has a non-positive duration")
        if start < previous_end:
            errors.append(f"cue {index} overlaps the previous cue")
        # MP4 container duration can differ slightly from the source WAV due
        # to muxer time-base rounding; keep this tolerance small and explicit.
        if end > media_duration_seconds + 0.25:
            errors.append(f"cue {index} exceeds media duration")
        if first_start is None:
            first_start = start
        previous_end = max(previous_end, end)
        final_end = end
        normalized_captions.append(cue_text)

    expected_text = re.sub(r"\s+", " ", (script_text or "").strip())
    actual_text = re.sub(r"\s+", " ", " ".join(normalized_captions).strip())
    if actual_text != expected_text:
        errors.append("caption text does not match approved narration")
    if first_start is not None and first_start > 0.1:
        errors.append("first caption does not begin near media start")
    if final_end is not None and final_end < media_duration_seconds - 0.25:
        errors.append("last caption ends before media duration")
    return {"valid": not errors, "cue_count": len(blocks), "errors": errors,
            "timing_method": "proportional_estimate",
            "forced_alignment_verified": False}
