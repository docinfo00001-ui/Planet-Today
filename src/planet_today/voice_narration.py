"""Provider-neutral narration via an installed eSpeak-compatible CLI.

No network service or paid API is called. Actual voice generation requires
espeak-ng or espeak to be installed on the runtime.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


LANGUAGE_VOICES = {"en": ("en", "en-us"), "bn": ("bn", "bn")}


def available_tts_engine() -> str | None:
    return shutil.which("espeak-ng") or shutil.which("espeak")


def generate_narration(*, text: str, language: str, output_path: str | Path,
                       script_id: str, approved: bool = False,
                       engine: str | None = None) -> dict:
    if not approved:
        raise ValueError("Voice generation requires an editor-approved script")
    if language not in LANGUAGE_VOICES:
        raise ValueError("language must be en or bn")
    if not text.strip() or not script_id.strip():
        raise ValueError("text and script_id are required")
    executable = engine or available_tts_engine()
    if not executable:
        raise RuntimeError("No local TTS engine found; install espeak-ng or espeak on the runtime")
    voice = LANGUAGE_VOICES[language][0]
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        completed = subprocess.run([executable, "-v", voice, "-w", str(target), text],
                                   capture_output=True, text=True, check=False)
    except FileNotFoundError as exc:
        raise RuntimeError(f"TTS engine executable not found: {executable}") from exc
    if completed.returncode != 0:
        target.unlink(missing_ok=True)
        raise RuntimeError(f"TTS engine failed: {completed.stderr.strip() or completed.returncode}")
    if not target.is_file() or target.stat().st_size <= 44:
        target.unlink(missing_ok=True)
        raise RuntimeError("TTS engine produced an empty or invalid WAV file")
    return {"path": str(target), "format": "wav", "language": language,
            "script_id": script_id, "voice": voice, "engine": executable,
            "bytes": target.stat().st_size, "approved": True,
            "human_review_required": True}
