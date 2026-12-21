"""Validate and import review-only bilingual Maya WAV bundles from free Colab."""
from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf


_ALLOWED_FILES = {"manifest.json", "en.wav", "bn.wav"}
_MAX_BUNDLE_BYTES = 512 * 1024 * 1024


def _validate_wav(data: bytes, language: str) -> dict:
    if len(data) <= 44:
        raise ValueError(f"{language} WAV is empty or truncated")
    try:
        audio, sample_rate = sf.read(io.BytesIO(data), dtype="float32", always_2d=True)
    except Exception as exc:
        raise ValueError(f"{language} WAV cannot be decoded: {type(exc).__name__}: {exc}") from exc
    if sample_rate != 24000 or audio.shape[1] != 1 or audio.shape[0] == 0:
        raise ValueError(f"{language} WAV must be non-empty 24 kHz mono audio")
    if not np.isfinite(audio).all():
        raise ValueError(f"{language} WAV contains non-finite samples")
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(np.square(audio))))
    if rms < 1e-5:
        raise ValueError(f"{language} WAV is silent or near-silent")
    if peak > 1.0 + 1e-6:
        raise ValueError(f"{language} WAV contains clipping-range samples")
    return {
        "sample_rate": sample_rate,
        "channels": int(audio.shape[1]),
        "duration_seconds": round(audio.shape[0] / sample_rate, 3),
        "peak_amplitude": round(peak, 6),
        "rms_amplitude": round(rms, 6),
    }


def _validate_manifest(manifest: dict, expected_scripts: dict, expected_voices: dict,
                       audio_files: dict[str, bytes], expected_story_id: str) -> dict:
    if manifest.get("story_id") != expected_story_id:
        raise ValueError("Voice bundle story/draft ID does not match the selected draft")
    if manifest.get("sample_rate_hz") != 24000 or manifest.get("channels") != 1:
        raise ValueError("Voice bundle manifest must declare 24 kHz mono audio")
    if manifest.get("review_status") != "AWAITING_OWNER_LISTENING_REVIEW":
        raise ValueError("Voice bundle is not marked as awaiting owner listening review")
    if manifest.get("publication_status") != "NOT_PUBLISHED" or manifest.get("human_review_required") is not True:
        raise ValueError("Voice bundle must remain review-only and NOT_PUBLISHED")
    outputs = manifest.get("outputs")
    if not isinstance(outputs, dict) or set(outputs) != {"en", "bn"}:
        raise ValueError("Voice bundle must contain both en and bn outputs")

    validated = {}
    for language in ("en", "bn"):
        item = outputs[language]
        if not isinstance(item, dict) or item.get("file") != f"{language}.wav":
            raise ValueError(f"{language} manifest must reference its expected WAV filename")
        script_hash = hashlib.sha256(expected_scripts[language].encode("utf-8")).hexdigest()
        if item.get("script_sha256") != script_hash:
            raise ValueError(f"{language} script SHA-256 does not match the approved script")
        if str(item.get("voice", "")).casefold() != str(expected_voices[language]).casefold():
            raise ValueError(f"{language} voice mismatch: expected {expected_voices[language]}")
        audio_data = audio_files[language]
        audio_hash = hashlib.sha256(audio_data).hexdigest()
        if item.get("audio_sha256") != audio_hash:
            raise ValueError(f"{language} audio SHA-256 mismatch")
        wav_info = _validate_wav(audio_data, language)
        recorded_duration = item.get("duration_seconds")
        if not isinstance(recorded_duration, (int, float)) or abs(recorded_duration - wav_info["duration_seconds"]) > 0.05:
            raise ValueError(f"{language} duration metadata does not match the WAV")
        validated[language] = {
            **wav_info,
            "voice": expected_voices[language],
            "script_sha256": script_hash,
            "audio_sha256": audio_hash,
            "review_status": "AWAITING_OWNER_REVIEW",
            "publication_status": "NOT_PUBLISHED",
            "human_review_required": True,
        }
    return validated


def import_maya_review_bundle(bundle_bytes: bytes, destination: str | Path, *,
                              expected_scripts: dict[str, str],
                              expected_voices: dict[str, str],
                              expected_story_id: str) -> dict:
    """Safely validate and atomically import the three-file Colab review ZIP."""
    if not isinstance(bundle_bytes, (bytes, bytearray)) or not bundle_bytes:
        raise ValueError("Voice bundle upload is empty")
    if len(bundle_bytes) > _MAX_BUNDLE_BYTES:
        raise ValueError("Voice bundle exceeds the 512 MiB safety limit")
    if set(expected_scripts) != {"en", "bn"} or set(expected_voices) != {"en", "bn"}:
        raise ValueError("Expected scripts and voices must contain exactly en and bn")
    with zipfile.ZipFile(io.BytesIO(bundle_bytes)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if any(Path(name).is_absolute() or ".." in Path(name).parts or len(Path(name).parts) != 1 for name in names):
            raise ValueError("Voice bundle contains an unsafe archive path")
        if len(names) != len(set(names)) or set(names) != _ALLOWED_FILES:
            raise ValueError("Voice bundle must contain only manifest.json, en.wav and bn.wav")
        if sum(entry.file_size for entry in entries) > _MAX_BUNDLE_BYTES:
            raise ValueError("Voice bundle uncompressed size exceeds the safety limit")
        raw = {name: archive.read(name) for name in names}

    try:
        manifest = json.loads(raw["manifest.json"].decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"Voice bundle manifest is invalid: {type(exc).__name__}: {exc}") from exc
    audio_files = {"en": raw["en.wav"], "bn": raw["bn.wav"]}
    validated = _validate_manifest(manifest, expected_scripts, expected_voices, audio_files, expected_story_id)

    target = Path(destination)
    target.mkdir(parents=True, exist_ok=True)
    staged = []
    try:
        for language in ("en", "bn"):
            temp_path = target / f".{language}.wav.tmp"
            temp_path.write_bytes(audio_files[language])
            staged.append((temp_path, target / f"{language}.wav"))
        manifest_path = target / "manifest.json.tmp"
        manifest_path.write_bytes(raw["manifest.json"])
        staged.append((manifest_path, target / "manifest.json"))
        for temp_path, final_path in staged:
            temp_path.replace(final_path)
    except Exception:
        for temp_path, _ in staged:
            temp_path.unlink(missing_ok=True)
        raise

    return {
        language: {
            **validated[language],
            "path": str(target / f"{language}.wav"),
            "format": "wav",
            "provider": "Maya 2 Native (free Colab)",
        }
        for language in ("en", "bn")
    }


def load_imported_maya_audio(*, text: str, language: str, voice: str,
                             directory: str | Path, expected_story_id: str) -> dict:
    """Re-verify a previously imported WAV against the current exact script and voice."""
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    root = Path(directory)
    manifest_path = root / "manifest.json"
    audio_path = root / f"{language}.wav"
    if not manifest_path.is_file() or not audio_path.is_file():
        raise FileNotFoundError("A complete imported bilingual Maya voice bundle is not available")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("story_id") != expected_story_id:
        raise ValueError("Imported voice bundle belongs to a different draft")
    if manifest.get("sample_rate_hz") != 24000 or manifest.get("channels") != 1:
        raise ValueError("Imported voice manifest must declare 24 kHz mono audio")
    if manifest.get("review_status") != "AWAITING_OWNER_LISTENING_REVIEW":
        raise ValueError("Imported voice bundle is not awaiting owner listening review")
    item = manifest.get("outputs", {}).get(language, {})
    if item.get("file") != f"{language}.wav":
        raise ValueError(f"Imported {language} manifest filename is invalid")
    audio_data = audio_path.read_bytes()
    expected_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if item.get("script_sha256") != expected_hash:
        raise ValueError(f"{language} imported audio does not match the current approved script")
    if str(item.get("voice", "")).casefold() != voice.casefold():
        raise ValueError(f"{language} imported audio voice does not match the selected voice")
    if item.get("audio_sha256") != hashlib.sha256(audio_data).hexdigest():
        raise ValueError(f"{language} imported audio SHA-256 mismatch")
    if manifest.get("publication_status") != "NOT_PUBLISHED" or manifest.get("human_review_required") is not True:
        raise ValueError("Imported audio must remain review-only and NOT_PUBLISHED")
    info = _validate_wav(audio_data, language)
    return {
        **info,
        "path": str(audio_path),
        "format": "wav",
        "language": language,
        "voice": voice,
        "provider": "Maya 2 Native (free Colab)",
        "script_sha256": expected_hash,
        "audio_sha256": item["audio_sha256"],
        "review_status": "AWAITING_OWNER_REVIEW",
        "publication_status": "NOT_PUBLISHED",
        "human_review_required": True,
    }
