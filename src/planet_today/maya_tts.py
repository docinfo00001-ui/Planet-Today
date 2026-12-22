"""Optional self-hosted Maya 2 Native TTS adapter (no hosted/paid API)."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from threading import Lock
from typing import Any

import numpy as np

from planet_today.voice_profiles import canonical_voice_for_language


_DEFAULT_ENGINE = None
_DEFAULT_ENGINE_LOCK = Lock()
MAYA_MODEL_ID = "maya-research/maya2-native"
MAYA_MODEL_REVISION = "76aedafc325fb72413569a0e15121d58ea2ac312"
SAMPLE_RATE_HZ = 24000
MIN_AUDIO_DURATION_SECONDS = 0.25
MIN_AUDIBLE_PEAK = 1e-5


def _load_default_engine():
    """Load the large local model once per process for both language passes."""
    global _DEFAULT_ENGINE
    if _DEFAULT_ENGINE is not None:
        return _DEFAULT_ENGINE
    with _DEFAULT_ENGINE_LOCK:
        if _DEFAULT_ENGINE is None:
            try:
                from maya3 import Maya3TTS, hub
            except ImportError as exc:
                raise RuntimeError(
                    "Maya 2 Native runtime is not installed; use the free NVIDIA CUDA voice-worker image"
                ) from exc
            # Pin the reviewed checkpoint independently from the pinned inference-engine source.
            paths = hub.resolve(MAYA_MODEL_ID, revision=MAYA_MODEL_REVISION)
            if not paths.get("voices_json"):
                raise RuntimeError("Pinned Maya checkpoint is missing its named voice catalog")
            engine = Maya3TTS.from_pretrained(
                paths["ckpt"],
                backbone_dir=paths["backbone_dir"],
                mimi_dir=paths["mimi_dir"],
                ecapa_dir=paths["ecapa_dir"],
                voices=False,
                max_seats=1,
            )
            engine.load_named_voices(paths["voices_json"])
            _DEFAULT_ENGINE = engine
    return _DEFAULT_ENGINE


def generate_maya_preview(*, text: str, language: str, voice: str,
                          output_path: str | Path, script_editorially_approved: bool = False,
                          engine: Any = None) -> dict:
    """Generate a local review sample after editorial approval; never publish it."""
    if not script_editorially_approved:
        raise ValueError("TTS preview requires an editorial-approved script")
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("non-empty narration text is required")
    voice = canonical_voice_for_language(language, voice)

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Never leave a previous successful render looking like the result of this run.
    target.unlink(missing_ok=True)
    temporary = target.with_name(f".{target.stem}.tmp{target.suffix}")
    temporary.unlink(missing_ok=True)

    if engine is None:
        engine = _load_default_engine()

    try:
        audio = engine.generate(text, lang=language, voice=voice, normalize=True)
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

    measured = waveform.astype(np.float64, copy=False)
    peak = float(np.max(np.abs(measured)))
    rms = float(np.sqrt(np.mean(np.square(measured))))
    clipped_ratio = float(np.mean(np.abs(measured) >= 0.9999))
    duration = float(waveform.size / SAMPLE_RATE_HZ)
    if duration < MIN_AUDIO_DURATION_SECONDS:
        raise RuntimeError("Maya 2 Native audio is too short to be a valid narration preview")
    if peak < MIN_AUDIBLE_PEAK or rms < MIN_AUDIBLE_PEAK / 3:
        raise RuntimeError("Maya 2 Native returned silent or near-silent audio")
    if peak > 1.0:
        raise RuntimeError("Maya 2 Native audio samples are outside the normalized [-1, 1] range")
    if clipped_ratio > 0.01:
        raise RuntimeError("Maya 2 Native audio contains excessive clipped samples")

    try:
        import soundfile as sf
    except ImportError as exc:
        raise RuntimeError("soundfile is required to write the local WAV preview") from exc

    try:
        sf.write(str(temporary), measured, SAMPLE_RATE_HZ, subtype="PCM_16", format="WAV")
        info = sf.info(str(temporary))
        if (not temporary.is_file() or temporary.stat().st_size <= 44
                or info.samplerate != SAMPLE_RATE_HZ or info.channels != 1
                or info.duration < MIN_AUDIO_DURATION_SECONDS):
            raise RuntimeError("Maya 2 Native returned an empty or invalid 24 kHz mono WAV preview")
        os.replace(temporary, target)
    except Exception:
        temporary.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise

    audio_sha256 = hashlib.sha256(target.read_bytes()).hexdigest()
    return {
        "path": str(target), "format": "wav", "sample_rate": SAMPLE_RATE_HZ,
        "channels": 1, "duration_seconds": round(duration, 3),
        "rms_amplitude": round(rms, 6), "peak_amplitude": round(peak, 6),
        "clipped_sample_ratio": round(clipped_ratio, 6),
        "audio_sha256": audio_sha256,
        "language": language, "voice": voice, "provider": "Maya 2 Native",
        "script_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "review_status": "AWAITING_OWNER_REVIEW", "publication_status": "NOT_PUBLISHED",
        "human_review_required": True,
    }
