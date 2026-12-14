"""Render review-only video previews from approved stills and narration using FFmpeg."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def assemble_video(*, image_path: str | Path, audio_path: str | Path,
                   output_path: str | Path, editorial_approved: bool = False,
                   ffmpeg: str | None = None) -> dict:
    """Create a video preview; editorial approval is required, publication is not performed."""
    if not editorial_approved:
        raise ValueError("Video assembly requires an editorial-approved story package")
    image = Path(image_path)
    audio = Path(audio_path)
    target = Path(output_path)
    if not image.is_file() or image.stat().st_size == 0:
        raise ValueError("A non-empty visual asset is required")
    if not audio.is_file() or audio.stat().st_size == 0:
        raise ValueError("A non-empty narration audio file is required")
    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise RuntimeError("FFmpeg is not installed in this runtime")
    target.parent.mkdir(parents=True, exist_ok=True)
    command = [
        executable, "-hide_banner", "-loglevel", "error", "-y",
        "-loop", "1", "-i", str(image), "-i", str(audio),
        "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
        str(target),
    ]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not target.is_file() or target.stat().st_size == 0:
        target.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg video assembly failed: {result.stderr.strip() or result.returncode}")
    return {"path": str(target), "format": "mp4", "editorial_approved": True,
            "publication_status": "NOT_PUBLISHED", "command": "ffmpeg"}
