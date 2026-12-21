import hashlib
import io
import json
import zipfile

import numpy as np
import pytest
import soundfile as sf

from planet_today.external_tts import import_maya_review_bundle, load_imported_maya_audio


def make_bundle(tmp_path, *, en_text="English narration.", bn_text="বাংলা বর্ণনা।",
                en_voice="Siddhant", bn_voice="Siddhant"):
    files = {}
    for language in ("en", "bn"):
        path = tmp_path / f"{language}.wav"
        sf.write(path, np.full(2400, 0.05, dtype="float32"), 24000, subtype="PCM_16")
        files[language] = path.read_bytes()
    scripts = {"en": en_text, "bn": bn_text}
    voices = {"en": en_voice, "bn": bn_voice}
    manifest = {
        "story_id": "story-1",
        "sample_rate_hz": 24000,
        "channels": 1,
        "review_status": "AWAITING_OWNER_LISTENING_REVIEW",
        "publication_status": "NOT_PUBLISHED",
        "human_review_required": True,
        "outputs": {
            language: {
                "file": f"{language}.wav",
                "voice": voices[language],
                "script_sha256": hashlib.sha256(scripts[language].encode("utf-8")).hexdigest(),
                "audio_sha256": hashlib.sha256(files[language]).hexdigest(),
                "duration_seconds": 0.1,
            }
            for language in ("en", "bn")
        },
    }
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
        bundle.writestr("en.wav", files["en"])
        bundle.writestr("bn.wav", files["bn"])
    return archive.getvalue()


def test_import_accepts_exact_bilingual_scripts_voice_pair_and_audio_hashes(tmp_path):
    archive = make_bundle(tmp_path)
    result = import_maya_review_bundle(
        archive, tmp_path / "imported",
        expected_scripts={"en": "English narration.", "bn": "বাংলা বর্ণনা।"},
        expected_voices={"en": "Siddhant", "bn": "Siddhant"},
        expected_story_id="story-1",
    )
    assert set(result) == {"en", "bn"}
    assert result["en"]["review_status"] == "AWAITING_OWNER_REVIEW"
    assert result["bn"]["publication_status"] == "NOT_PUBLISHED"
    assert (tmp_path / "imported" / "en.wav").is_file()


def test_import_rejects_script_hash_mismatch_without_writing_files(tmp_path):
    archive = make_bundle(tmp_path)
    destination = tmp_path / "imported"
    with pytest.raises(ValueError, match="script SHA-256"):
        import_maya_review_bundle(
            archive, destination,
            expected_scripts={"en": "Changed script.", "bn": "বাংলা বর্ণনা।"},
            expected_voices={"en": "Siddhant", "bn": "Siddhant"},
            expected_story_id="story-1",
        )
    assert not destination.exists()


def test_import_rejects_wrong_voice_or_publication_ready_manifest(tmp_path):
    archive = make_bundle(tmp_path, bn_voice="Jahnavi")
    with pytest.raises(ValueError, match="voice mismatch"):
        import_maya_review_bundle(
            archive, tmp_path / "imported",
            expected_scripts={"en": "English narration.", "bn": "বাংলা বর্ণনা।"},
            expected_voices={"en": "Siddhant", "bn": "Siddhant"},
            expected_story_id="story-1",
        )


def test_import_rejects_zip_path_traversal(tmp_path):
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("../outside.txt", "unsafe")
    with pytest.raises(ValueError, match="unsafe archive path"):
        import_maya_review_bundle(
            archive.getvalue(), tmp_path / "imported",
            expected_scripts={"en": "English narration.", "bn": "বাংলা বর্ণনা।"},
            expected_voices={"en": "Siddhant", "bn": "Siddhant"},
            expected_story_id="story-1",
        )



def test_pipeline_loader_rechecks_imported_audio_against_exact_script_and_voice(tmp_path):
    archive = make_bundle(tmp_path)
    imported_dir = tmp_path / "imported"
    import_maya_review_bundle(
        archive, imported_dir,
        expected_scripts={"en": "English narration.", "bn": "বাংলা বর্ণনা।"},
        expected_voices={"en": "Siddhant", "bn": "Siddhant"},
            expected_story_id="story-1",
    )
    item = load_imported_maya_audio(
        text="বাংলা বর্ণনা।", language="bn", voice="Siddhant",
        directory=imported_dir, expected_story_id="story-1",
    )
    assert item["provider"] == "Maya 2 Native (free Colab)"
    with pytest.raises(ValueError, match="does not match the current approved script"):
        load_imported_maya_audio(
            text="Changed narration.", language="bn", voice="Siddhant",
            directory=imported_dir, expected_story_id="story-1",
        )
