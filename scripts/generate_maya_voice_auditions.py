"""Generate a review-only Maya 2 Native voice audition set for English and Bangla."""
from __future__ import annotations

import argparse
import zipfile
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

PROJECT_SRC = Path(__file__).resolve().parents[1] / "src"
if str(PROJECT_SRC) not in sys.path:
    sys.path.insert(0, str(PROJECT_SRC))

from planet_today.maya_tts import _load_default_engine, generate_maya_preview
from planet_today.voice_profiles import VOICE_AUDITION_CANDIDATES


AUDITION_SCRIPTS = {
    "en": (
        "This is Planet Today. Dhaka, Chattogram and Cox's Bazar. "
        "On 20 December 2026, officials reported 1,250 megawatts of electricity. "
        "The update includes the words technology, international and emergency."
    ),
    "bn": (
        "এটি প্ল্যানেট টুডে। ঢাকা, চট্টগ্রাম ও কক্সবাজার। "
        "২০২৬ সালের ২০ ডিসেম্বর, কর্মকর্তারা ১ হাজার ২৫০ মেগাওয়াট বিদ্যুতের তথ্য জানিয়েছেন। "
        "এই প্রতিবেদনে প্রযুক্তি, আন্তর্জাতিক ও জরুরি শব্দগুলো রয়েছে।"
    ),
}


def generate_audition_set(output_dir: str | Path, *, engine=None) -> dict:
    """Render the six shortlisted trained voices in both languages for human comparison."""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    engine = engine or _load_default_engine()
    outputs = {}
    for language in ("en", "bn"):
        outputs[language] = {}
        for voice in VOICE_AUDITION_CANDIDATES[language]:
            safe_voice = voice.lower()
            item = generate_maya_preview(
                text=AUDITION_SCRIPTS[language],
                language=language,
                voice=voice,
                output_path=root / f"audition-{language}-{safe_voice}.wav",
                script_editorially_approved=True,
                engine=engine,
            )
            outputs[language][voice] = {
                **item,
                "script_text": AUDITION_SCRIPTS[language],
            }

    manifest = {
        "provider": "Maya 2 Native",
        "model_id": "maya-research/maya2-native",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "languages": ["en", "bn"],
        "candidate_count": sum(len(items) for items in outputs.values()),
        "outputs": outputs,
        "review_status": "AWAITING_OWNER_LISTENING_REVIEW",
        "accent_status": {
            "bangladesh_standard_bangla": "NOT_VERIFIED",
            "modern_rp_british_english": "NOT_VERIFIED",
        },
        "publication_status": "NOT_PUBLISHED",
        "owner_voice_selection_required": True,
        "note": (
            "Technical WAV checks and hashes do not prove accent, naturalness, "
            "pronunciation, script fidelity or broadcast suitability. Listen to every "
            "candidate and select/reject each language independently."
        ),
    }
    portable_outputs = {
        language: {
            voice: {**item, "path": Path(item["path"]).name}
            for voice, item in language_outputs.items()
        }
        for language, language_outputs in outputs.items()
    }
    portable_manifest = {**manifest, "outputs": portable_outputs}
    manifest_path = root / "voice-audition-manifest.json"
    manifest_path.write_text(
        json.dumps(portable_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    archive_path = root / "planet-today-voice-auditions.zip"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for language_outputs in outputs.values():
            for item in language_outputs.values():
                audio_path = Path(item["path"])
                archive.write(audio_path, arcname=audio_path.name)
        archive.write(manifest_path, arcname=manifest_path.name)
    manifest["manifest_path"] = str(manifest_path)
    manifest["archive_path"] = str(archive_path)
    return manifest


def main(argv: list[str] | None = None, *, engine_factory: Callable | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/data/outputs/voice-auditions"),
        help="Persistent directory for the 12 review-only WAV samples and manifest.",
    )
    args = parser.parse_args(argv)
    try:
        engine = engine_factory() if engine_factory else None
        manifest = generate_audition_set(args.output_dir, engine=engine)
    except Exception as exc:
        print(json.dumps({
            "ready": False,
            "blocker": f"{type(exc).__name__}: {exc}",
            "publication_status": "NOT_PUBLISHED",
        }, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps({
        "ready": True,
        "candidate_count": manifest["candidate_count"],
        "manifest_path": manifest["manifest_path"],
        "archive_path": manifest["archive_path"],
        "review_status": manifest["review_status"],
        "publication_status": manifest["publication_status"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
