import json
import zipfile
from pathlib import Path

from scripts.generate_maya_voice_auditions import (
    AUDITION_SCRIPTS,
    generate_audition_set,
)


class FakeEngine:
    def generate(self, text, *, lang, voice, normalize):
        assert text == AUDITION_SCRIPTS[lang]
        assert lang in {"en", "bn"}
        assert voice
        assert normalize is True
        return [0.1, -0.1] * 12000


def test_audition_set_generates_six_candidates_per_language_and_review_manifest(tmp_path):
    manifest = generate_audition_set(tmp_path, engine=FakeEngine())

    assert manifest["candidate_count"] == 12
    assert set(manifest["outputs"]) == {"en", "bn"}
    assert manifest["review_status"] == "AWAITING_OWNER_LISTENING_REVIEW"
    assert manifest["publication_status"] == "NOT_PUBLISHED"
    assert manifest["owner_voice_selection_required"] is True
    assert Path(manifest["archive_path"]).is_file()
    assert manifest["accent_status"]["bangladesh_standard_bangla"] == "NOT_VERIFIED"
    assert manifest["accent_status"]["modern_rp_british_english"] == "NOT_VERIFIED"

    for language, voices in manifest["outputs"].items():
        assert len(voices) == 6
        for voice, item in voices.items():
            path = Path(item["path"])
            assert path.is_file()
            assert item["voice"] == voice
            assert item["language"] == language
            assert item["review_status"] == "AWAITING_OWNER_REVIEW"
            assert item["publication_status"] == "NOT_PUBLISHED"
            assert len(item["audio_sha256"]) == 64

    saved = json.loads((tmp_path / "voice-audition-manifest.json").read_text(encoding="utf-8"))
    assert saved["candidate_count"] == 12
    with zipfile.ZipFile(manifest["archive_path"]) as archive:
        bundled = json.loads(archive.read("voice-audition-manifest.json").decode("utf-8"))
        for language_outputs in bundled["outputs"].values():
            for item in language_outputs.values():
                assert not Path(item["path"]).is_absolute()
