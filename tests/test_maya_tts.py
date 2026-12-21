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
            return np.full(2400, 0.05, dtype="float32")

    result = generate_maya_preview(
        text="Hello newsroom", language="en", voice="VoiceA",
        output_path=tmp_path / "preview.wav",
        script_editorially_approved=True, engine=FakeEngine(),
    )
    assert Path(result["path"]).is_file()
    assert result["review_status"] == "AWAITING_OWNER_REVIEW"
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert sf.info(result["path"]).samplerate == 24000
    import hashlib
    assert result["script_sha256"] == hashlib.sha256(b"Hello newsroom").hexdigest()
    assert result["rms_amplitude"] > 0
    assert result["peak_amplitude"] <= 1.0


def test_default_maya_model_is_loaded_once_for_both_languages(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    import planet_today.maya_tts as maya_tts

    loads = []

    class FakeEngine:
        def generate(self, text, *, lang, voice, normalize):
            return [0.05] * 2400

    class FakeMaya3TTS:
        @classmethod
        def from_pretrained(cls, model, *, max_seats):
            loads.append((model, max_seats))
            return FakeEngine()

    monkeypatch.setitem(sys.modules, "maya3", SimpleNamespace(Maya3TTS=FakeMaya3TTS))
    monkeypatch.setattr(maya_tts, "_DEFAULT_ENGINE", None)

    for language, voice in (("en", "Siddhant"), ("bn", "Jahnavi")):
        maya_tts.generate_maya_preview(
            text="A short approved line", language=language, voice=voice,
            output_path=tmp_path / f"{language}.wav",
            script_editorially_approved=True,
        )

    assert loads == [("maya-research/maya2-native", 1)]


@pytest.mark.parametrize(
    "waveform, message",
    [
        ([], "empty"),
        ([float("nan"), 0.0], "non-finite"),
        ([float("inf"), 0.0], "non-finite"),
        ([[0.0, 0.0], [0.0, 0.0]], "mono"),
    ],
)
def test_maya_preview_rejects_invalid_audio_before_writing(tmp_path, waveform, message):
    class InvalidAudioEngine:
        def generate(self, text, *, lang, voice, normalize):
            return waveform

    target = tmp_path / "invalid.wav"
    with pytest.raises((ValueError, RuntimeError), match=message):
        generate_maya_preview(
            text="Approved test line", language="en", voice="VoiceA",
            output_path=target, script_editorially_approved=True,
            engine=InvalidAudioEngine(),
        )
    assert not target.exists()



@pytest.mark.parametrize(
    "waveform, message",
    [
        ([0.0] * 2400, "silent"),
        ([1.2] * 2400, "clipping"),
    ],
)
def test_maya_preview_rejects_silent_or_clipped_audio(tmp_path, waveform, message):
    class BadQualityEngine:
        def generate(self, text, *, lang, voice, normalize):
            return waveform

    target = tmp_path / "bad-quality.wav"
    with pytest.raises(RuntimeError, match=message):
        generate_maya_preview(
            text="Approved newsroom narration", language="en", voice="Siddhant",
            output_path=target, script_editorially_approved=True,
            engine=BadQualityEngine(),
        )
    assert not target.exists()
