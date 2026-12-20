"""Local GPU/CPU voice provider routing for Planet Today.

GPU uses the pinned Maya adapter. CPU uses Bangladeshi Bangla VITS and
Parler-TTS Mini v1 for English. Neither provider publishes or calls a hosted
TTS API. CPU model weights are cached under HF_HOME.
"""
from __future__ import annotations

import hashlib
import os
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

import numpy as np

from planet_today.maya_tts import generate_maya_preview

BN_MODEL_ID = "EMTIAZZ/bangladeshi-bangla-tts-vits"
EN_MODEL_ID = "parler-tts/parler-tts-mini-v1"
CPU_EN_VOICE_DESCRIPTION = (
    "A professional female British English news presenter speaking in clear, "
    "measured, neutral modern British English with precise diction, a calm "
    "authoritative broadcast delivery, natural pauses and very clear close-mic audio."
)
_CPU_LOAD_LOCK = Lock()


def _gpu_runtime_available() -> bool:
    """Only prefer GPU when the pinned Maya package and a production-sized CUDA device exist."""
    try:
        import torch
        from importlib.util import find_spec
        if find_spec("maya3") is None or not torch.cuda.is_available():
            return False
        properties = torch.cuda.get_device_properties(0)
        return properties.total_memory >= 10 * 1024**3
    except Exception:
        return False


def resolve_voice_execution_mode(requested_mode: str = "auto", *,
                                 cuda_available: bool | None = None) -> str:
    """Resolve auto to GPU only when a compatible local Maya CUDA runtime is present."""
    if not isinstance(requested_mode, str) or requested_mode not in {"auto", "gpu", "cpu"}:
        raise ValueError("voice_mode must be one of: auto, gpu, cpu")
    if requested_mode != "auto":
        return requested_mode
    available = _gpu_runtime_available() if cuda_available is None else bool(cuda_available)
    return "gpu" if available else "cpu"


@lru_cache(maxsize=1)
def _load_bangla_vits():
    """Load the Apache-2.0 Bangladeshi Bangla VITS checkpoint for CPU inference."""
    try:
        from huggingface_hub import hf_hub_download
        from TTS.utils.synthesizer import Synthesizer
    except ImportError as exc:
        raise RuntimeError(
            "CPU Bangla voice dependencies are missing; install requirements-voice-cpu.txt"
        ) from exc
    revision = os.environ.get("PLANET_TODAY_BN_TTS_REVISION", "main")
    checkpoint = hf_hub_download(
        repo_id=BN_MODEL_ID, filename="pytorch_model.pth", revision=revision
    )
    config = hf_hub_download(
        repo_id=BN_MODEL_ID, filename="config.json", revision=revision
    )
    try:
        return Synthesizer(
            tts_checkpoint=checkpoint, tts_config_path=config, use_cuda=False
        )
    except Exception as exc:
        raise RuntimeError(f"Could not initialize Bangladeshi Bangla VITS: {exc}") from exc


@lru_cache(maxsize=1)
def _load_parler_english():
    """Load the Apache-2.0 Parler-TTS Mini v1 model on CPU."""
    try:
        import torch
        from parler_tts import ParlerTTSForConditionalGeneration
        from transformers import AutoTokenizer
    except ImportError as exc:
        raise RuntimeError(
            "CPU English voice dependencies are missing; install requirements-voice-cpu.txt"
        ) from exc
    threads = max(1, int(os.environ.get("PLANET_TODAY_CPU_TTS_THREADS", "2")))
    torch.set_num_threads(threads)
    model = ParlerTTSForConditionalGeneration.from_pretrained(EN_MODEL_ID).to("cpu")
    model.eval()
    tokenizer = AutoTokenizer.from_pretrained(EN_MODEL_ID)
    return model, tokenizer


def _write_validated_wav(*, waveform, sample_rate: int, language: str,
                         output_path: str | Path, provider: str, voice: str,
                         script: str) -> dict:
    """Validate and atomically write a mono PCM WAV with provenance metadata."""
    import soundfile as sf

    samples = np.asarray(waveform)
    samples = np.squeeze(samples)
    if samples.ndim != 1 or samples.size == 0:
        raise RuntimeError("CPU TTS returned empty or non-mono audio")
    if not np.issubdtype(samples.dtype, np.number) or not np.isfinite(samples).all():
        raise RuntimeError("CPU TTS returned non-finite or non-numeric audio")
    samples = samples.astype(np.float32, copy=False)
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(np.square(samples, dtype=np.float64))))
    clipped_ratio = float(np.mean(np.abs(samples) >= 0.9999))
    duration = float(samples.size / sample_rate)
    if sample_rate < 8000 or duration < 0.25:
        raise RuntimeError("CPU TTS returned an invalid sample rate or too-short narration")
    if peak < 1e-5 or rms < 1e-5:
        raise RuntimeError("CPU TTS returned silent or near-silent audio")
    if peak > 1.0 or clipped_ratio > 0.01:
        raise RuntimeError("CPU TTS returned out-of-range or excessively clipped audio")

    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.unlink(missing_ok=True)
    temporary = target.with_name(f".{target.stem}.cpu-tmp{target.suffix}")
    temporary.unlink(missing_ok=True)
    try:
        sf.write(str(temporary), samples, sample_rate, subtype="PCM_16", format="WAV")
        info = sf.info(str(temporary))
        if (not temporary.is_file() or temporary.stat().st_size <= 44
                or info.samplerate != sample_rate or info.channels != 1
                or info.duration < 0.25):
            raise RuntimeError("CPU TTS failed WAV integrity validation")
        os.replace(temporary, target)
    except Exception:
        temporary.unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        raise

    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    return {
        "path": str(target), "format": "wav", "sample_rate": sample_rate,
        "channels": 1, "duration_seconds": round(duration, 3),
        "rms_amplitude": round(rms, 6), "peak_amplitude": round(peak, 6),
        "clipped_sample_ratio": round(clipped_ratio, 6),
        "audio_sha256": digest,
        "script_sha256": hashlib.sha256(script.encode("utf-8")).hexdigest(),
        "language": language, "voice": voice, "provider": provider,
        "execution_mode": "cpu", "review_status": "AWAITING_OWNER_REVIEW",
        "publication_status": "NOT_PUBLISHED", "human_review_required": True,
    }


def _split_text_chunks(text: str, max_chars: int = 360) -> list[str]:
    """Keep CPU model inputs bounded while preserving sentence order."""
    sentences = [part.strip() for part in re.split(r"(?<=[.!?।])\\s+", text.strip()) if part.strip()]
    chunks: list[str] = []
    current = ""
    for sentence in sentences or [text.strip()]:
        pieces = [sentence]
        if len(sentence) > max_chars:
            words = sentence.split()
            pieces, fragment = [], ""
            for word in words:
                candidate = f"{fragment} {word}".strip()
                if fragment and len(candidate) > max_chars:
                    pieces.append(fragment)
                    fragment = word
                else:
                    fragment = candidate
            if fragment:
                pieces.append(fragment)
        for piece in pieces:
            candidate = f"{current} {piece}".strip()
            if current and len(candidate) > max_chars:
                chunks.append(current)
                current = piece
            else:
                current = candidate
    if current:
        chunks.append(current)
    return chunks


def _generate_cpu_preview(*, text: str, language: str,
                          output_path: str | Path) -> dict:
    segments = _split_text_chunks(text)
    silence = np.zeros( int(0.18 * 22050), dtype=np.float32)
    if language == "bn":
        synthesizer = _load_bangla_vits()
        generated_segments = [np.asarray(synthesizer.tts(segment)).squeeze() for segment in segments]
        sample_rate = 22050
        provider = "Bangladeshi Bangla VITS"
        voice = "bangladeshi-vits-female"
    elif language == "en":
        import torch
        model, tokenizer = _load_parler_english()
        description = tokenizer(
            CPU_EN_VOICE_DESCRIPTION, return_tensors="pt"
        ).input_ids
        generated_segments = []
        for segment in segments:
            prompt = tokenizer(segment, return_tensors="pt").input_ids
            with torch.inference_mode():
                generated = model.generate(
                    input_ids=description, prompt_input_ids=prompt
                )
            generated_segments.append(generated.detach().cpu().numpy().squeeze())
        sample_rate = int(model.config.sampling_rate)
        provider = "Parler-TTS Mini v1"
        voice = "british-news-presenter"
    else:
        raise ValueError("language must be en or bn")
    if sample_rate != 22050:
        silence = np.zeros(int(0.18 * sample_rate), dtype=np.float32)
    waveform_parts = []
    for index, segment in enumerate(generated_segments):
        if index:
            waveform_parts.append(silence)
        waveform_parts.append(np.asarray(segment).squeeze())
    waveform = np.concatenate(waveform_parts)
    return _write_validated_wav(
        waveform=waveform, sample_rate=sample_rate, language=language,
        output_path=output_path, provider=provider, voice=voice, script=text,
    )


def generate_voice_preview(*, text: str, language: str, voice: str,
                           output_path: str | Path,
                           script_editorially_approved: bool,
                           requested_mode: str = "auto", engine=None) -> dict:
    """Generate a review-only WAV using the selected/automatically resolved local provider."""
    if not script_editorially_approved:
        raise ValueError("TTS preview requires an editorial-approved script")
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("non-empty narration text is required")
    # Injected engines are test doubles for the existing Maya adapter.
    if engine is not None:
        selected_mode = "gpu"
    else:
        selected_mode = resolve_voice_execution_mode(requested_mode)
    if selected_mode == "gpu":
        result = generate_maya_preview(
            text=text, language=language, voice=voice, output_path=output_path,
            script_editorially_approved=True, engine=engine,
        )
        result["execution_mode"] = "gpu"
        return result
    return _generate_cpu_preview(
        text=text, language=language, output_path=output_path
    )
