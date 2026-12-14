"""Render review-only MP4s from approved title cards, narration and captions."""
from __future__ import annotations
import shutil
import subprocess
from pathlib import Path


def assemble_video(*, image_path: str | Path, audio_path: str | Path,
                   captions_path: str | Path, output_path: str | Path,
                   language: str, editorial_approved: bool = False,
                   ffmpeg: str | None = None) -> dict:
    if not editorial_approved:
        raise ValueError("Video assembly requires an editorial-approved story package")
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    image, audio, captions, target = map(Path, (image_path, audio_path, captions_path, output_path))
    for path, label in ((image, "visual asset"), (audio, "narration audio"), (captions, "caption file")):
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"A non-empty {label} is required")
    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise RuntimeError("FFmpeg is not installed in this runtime")
    target.parent.mkdir(parents=True, exist_ok=True)
    language_tag = "eng" if language == "en" else "ben"
    command = [
        executable, "-hide_banner", "-loglevel", "error", "-y",
        "-loop", "1", "-i", str(image), "-i", str(audio), "-i", str(captions),
        "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
        "-r", "25", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text",
        "-metadata:s:s:0", f"language={language_tag}",
        "-shortest", "-movflags", "+faststart", str(target),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not target.is_file() or target.stat().st_size <= 0:
        target.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg video assembly failed: {result.stderr.strip() or result.returncode}")
    return {"path": str(target), "format": "mp4", "editorial_approved": True,
            "captions_path": str(captions), "language": language,
            "publication_status": "NOT_PUBLISHED"}
