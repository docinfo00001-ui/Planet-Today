from pathlib import Path
import pytest
from planet_today.maya_tts import generate_maya_preview


def test_maya_preview_requires_editorially_approved_script(tmp_path):
    with pytest.raises(ValueError, match="editorial-approved"):
        generate_maya_preview(text="Hello", language="en", voice="VoiceA",
                              output_path=tmp_path / "a.wav")


def test_maya_preview_rejects_unknown_language(tmp_path):
    with pytest.raises(ValueError, match="language"):
        generate_maya_preview(text="Hello", language="fr", voice="VoiceA",
                              output_path=tmp_path / "a.wav",
                              script_editorially_approved=True)


def test_maya_preview_uses_selected_voice_and_normalizes_text(tmp_path):
    import numpy as np
    import soundfile as sf

    class FakeEngine:
        def generate(self, text, *, lang, voice, normalize):
            assert text == "Hello newsroom"
            assert lang == "en"
            assert voice == "VoiceA"
            assert normalize is True
            return np.zeros(2400, dtype="float32")

    result = generate_maya_preview(
        text="Hello newsroom", language="en", voice="VoiceA",
        output_path=tmp_path / "preview.wav",
        script_editorially_approved=True, engine=FakeEngine(),
    )
    assert Path(result["path"]).is_file()
    assert result["review_status"] == "AWAITING_OWNER_REVIEW"
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert sf.info(result["path"]).samplerate == 24000
