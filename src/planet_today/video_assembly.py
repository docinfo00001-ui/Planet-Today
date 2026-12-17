"""Render review-only MP4s from approved bilingual scene graphics, narration and captions."""
from __future__ import annotations
import math
import shutil
import subprocess
from pathlib import Path


def assemble_video(*, image_path: str | Path, audio_path: str | Path,
                   captions_path: str | Path, output_path: str | Path,
                   language: str, editorial_approved: bool = False,
                   ffmpeg: str | None = None,
                   scene_images: list[str | Path] | None = None,
                   scene_durations: list[float] | None = None) -> dict:
    if not editorial_approved:
        raise ValueError("Video assembly requires an editorial-approved story package")
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    image, audio, captions, target = map(Path, (image_path, audio_path, captions_path, output_path))
    for path, label in ((image, "visual asset"), (audio, "narration audio"), (captions, "caption file")):
        if not path.is_file() or path.stat().st_size == 0:
            raise ValueError(f"A non-empty {label} is required")
    scenes = [Path(path) for path in (scene_images or [image])]
    if not scenes:
        raise ValueError("At least one scene image is required")
    for scene in scenes:
        if not scene.is_file() or scene.stat().st_size == 0:
            raise ValueError(f"Scene image is missing or empty: {scene}")
    if scene_durations is not None:
        if len(scene_durations) != len(scenes) or any(
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or value <= 0
            for value in scene_durations
        ):
            raise ValueError("Each scene requires a positive finite duration")
    elif len(scenes) > 1:
        raise ValueError("Multi-scene video requires an explicit duration for every scene")

    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise RuntimeError("FFmpeg is not installed in this runtime")
    target.parent.mkdir(parents=True, exist_ok=True)
    language_tag = "eng" if language == "en" else "ben"

    if len(scenes) == 1:
        command = [
            executable, "-hide_banner", "-loglevel", "error", "-y",
            "-loop", "1", "-i", str(scenes[0]), "-i", str(audio), "-i", str(captions),
            "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2",
            "-r", "25", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text",
            "-metadata:s:s:0", f"language={language_tag}",
            "-shortest", "-movflags", "+faststart", str(target),
        ]
    else:
        command = [executable, "-hide_banner", "-loglevel", "error", "-y"]
        for scene, duration in zip(scenes, scene_durations):
            command.extend(["-loop", "1", "-t", f"{float(duration):.6f}", "-i", str(scene)])
        audio_index = len(scenes)
        command.extend(["-i", str(audio), "-i", str(captions)])
        filters = []
        for index in range(len(scenes)):
            filters.append(
                f"[{index}:v]scale=1280:720:force_original_aspect_ratio=decrease,"
                f"pad=1280:720:(ow-iw)/2:(oh-ih)/2,fps=25,setsar=1,"
                f"format=yuv420p,setpts=PTS-STARTPTS[v{index}]"
            )
        concat_inputs = "".join(f"[v{index}]" for index in range(len(scenes)))
        filters.append(f"{concat_inputs}concat=n={len(scenes)}:v=1:a=0[vout]")
        command.extend([
            "-filter_complex", ";".join(filters),
            "-map", "[vout]", "-map", f"{audio_index}:a:0", "-map", f"{audio_index + 1}:0",
            "-r", "25", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text",
            "-metadata:s:s:0", f"language={language_tag}",
            "-shortest", "-movflags", "+faststart", str(target),
        ])

    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0 or not target.is_file() or target.stat().st_size <= 0:
        target.unlink(missing_ok=True)
        raise RuntimeError(f"FFmpeg video assembly failed: {result.stderr.strip() or result.returncode}")
    return {
        "path": str(target), "format": "mp4", "editorial_approved": True,
        "captions_path": str(captions), "language": language,
        "scene_count": len(scenes),
        "scene_timing_method": "proportional_estimate" if len(scenes) > 1 else "single_still",
        "publication_status": "NOT_PUBLISHED",
    }
