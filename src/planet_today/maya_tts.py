""""Optional self-hosted Maya 2 Native TTS adapter (no hosted/paid API)."""
from __future__ import annotations

import hashlib
from pathlib import Path
from threading import Lock
from typing import Any

import numpy as np


_DEFAULT_ENGINE = None
_DEFAULT_ENGINE_LOCK = Lock()


def _load_default_engine():
    """Load the large local model once per process for both language passes."""
    global _DEFAULT_ENGINE
    if _DEFAULT_ENGINE is not None:
        return _DEFAULT_ENGINE
    with _DEFAULT_ENGINE_LOCK:
        if _DEFAULT_ENGINE is None:
            try:
                from maya3 import Maya3TTS
            except ImportError as exc:
                raise RuntimeError(
                    "Maya 2 Native runtime is not installed; use a free compatible Linux/CUDA runtime"
                ) from exc
            _DEFAULT_ENGINE = Maya3TTS.from_pretrained(
                "maya-research/maya2-native", max_seats=1
            )
    return _DEFAULT_ENGINE


def generate_maya_preview(*, text: str, language: str, voice: str,
                          output_path: str | Path, script_editorially_approved: bool = False,
                          engine: Any = None) -> dict:
    """Generate a local review sample. Owner publication approval is a separate later gate."""
    if not script_editorially_approved:
        raise ValueError("TTS preview requires an editorial-approved script")
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    if not isinstance(text, str) or not text.strip() or not isinstance(voice, str) or not voice.strip():
        raise ValueError("text and an explicitly selected voice are required")

    if engine is None:
        engine = _load_default_engine()

    audio = engine.generate(text, lang=language, voice=voice, normalize=True)
    try:
        waveform = np.asarray(audio)
    except (TypeError, ValueError) as exc:
        raise RuntimeError("Maya 2 Native returned an unreadable audio waveform") from exc
    if waveform.size == 0:
        raise RuntimeError("Maya 2 Native returned an empty audio waveform")
    if waveform.ndim == 2 and waveform.shape[1] == 1:
        waveform = waveform[:, 0]
    if waveform.ndim != 1:
        raise RuntimeError("Maya 2 Native must return a mono audio waveform")
    if not np.issubdtype(waveform.dtype, np.number) or not np.isfinite(waveform).all():
        raise RuntimeError("Maya 2 Native returned non-finite or non-numeric audio samples")
    waveform = waveform.astype(np.float64, copy=False)
    peak_amplitude = float(np.max(np.abs(waveform)))
    rms_amplitude = float(np.sqrt(np.mean(np.square(waveform))))
    if rms_amplitude < 1e-5:
        raise RuntimeError("Maya 2 Native returned silent or near-silent audio")
    if peak_amplitude > 1.0 + 1e-6:
        raise RuntimeError("Maya 2 Native returned audio with clipping-range samples")
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        import soundfile as sf
    except ImportError as exc:
        raise RuntimeError("soundfile is required to write the local WAV preview") from exc
    sf.write(str(target), waveform, 24000, subtype="PCM_16")
    info = sf.info(str(target))
    if not target.is_file() or target.stat().st_size <= 44 or info.samplerate != 24000 or info.channels != 1:
        target.unlink(missing_ok=True)
        raise RuntimeError("Maya 2 Native returned an empty or invalid 24 kHz mono WAV preview")
    return {
        "path": str(target), "format": "wav", "sample_rate": 24000,
        "channels": 1, "language": language, "voice": voice, "provider": "Maya 2 Native",
        "peak_amplitude": round(peak_amplitude, 6),
        "rms_amplitude": round(rms_amplitude, 6),
        "script_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "review_status": "AWAITING_OWNER_REVIEW", "publication_status": "NOT_PUBLISHED",
        "human_review_required": True,
    }
