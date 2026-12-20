from pathlib import Path
import hashlib

import numpy as np
import pytest
import soundfile as sf

from planet_today.maya_tts import generate_maya_preview


def tone(samples=24000, amplitude=0.1):
    return np.sin(np.linspace(0, 20 * np.pi, samples, dtype=np.float32)) * amplitude


def test_maya_preview_requires_editorially_approved_script(tmp_path):
    with pytest.raises(ValueError, match="editorial-approved"):
        generate_maya_preview(text="Hello", language="en", voice="Siddhant",
                              output_path=tmp_path / "a.wav")


def test_maya_preview_rejects_unknown_language(tmp_path):
    with pytest.raises(ValueError, match="language"):
        generate_maya_preview(text="Hello", language="fr", voice="Siddhant",
                              output_path=tmp_path / "a.wav",
                              script_editorially_approved=True)


def test_maya_preview_uses_selected_voice_and_normalizes_text(tmp_path):
    class FakeEngine:
        def generate(self, text, *, lang, voice, normalize):
            assert text == "Hello newsroom"
            assert lang == "en"
            assert voice == "Siddhant"
            assert normalize is True
            return tone()

    result = generate_maya_preview(
        text="Hello newsroom", language="en", voice="Siddhant",
        output_path=tmp_path / "preview.wav",
        script_editorially_approved=True, engine=FakeEngine(),
    )
    assert Path(result["path"]).is_file()
    assert result["review_status"] == "AWAITING_OWNER_REVIEW"
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert sf.info(result["path"]).samplerate == 24000
    assert result["duration_seconds"] == pytest.approx(1.0, abs=0.01)
    assert result["peak_amplitude"] > 0
    assert result["clipped_sample_ratio"] == 0
    assert result["rms_amplitude"] > 0
    assert result["script_sha256"] == hashlib.sha256(b"Hello newsroom").hexdigest()


def test_default_maya_model_is_loaded_once_for_both_languages(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    import planet_today.maya_tts as maya_tts

    loads = []

    class FakeEngine:
        def generate(self, text, *, lang, voice, normalize):
            return tone()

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
        (np.zeros(24000, dtype=np.float32), "silent"),
        (np.ones(24000, dtype=np.float32) * 1.2, "outside"),
        (np.ones(24000, dtype=np.float32), "clipped"),
        (np.ones(100, dtype=np.float32) * 0.1, "too short"),
    ],
)
def test_maya_preview_rejects_invalid_audio_before_writing(tmp_path, waveform, message):
    class InvalidAudioEngine:
        def generate(self, text, *, lang, voice, normalize):
            return waveform

    target = tmp_path / "invalid.wav"
    with pytest.raises((ValueError, RuntimeError), match=message):
        generate_maya_preview(
            text="Approved test line", language="en", voice="Siddhant",
            output_path=target, script_editorially_approved=True,
            engine=InvalidAudioEngine(),
        )
    assert not target.exists()


def test_maya_preview_rejects_voice_not_trained_for_requested_language(tmp_path):
    with pytest.raises(ValueError, match="not trained"):
        generate_maya_preview(
            text="Approved test line", language="bn", voice="Abhay",
            output_path=tmp_path / "wrong-voice.wav",
            script_editorially_approved=True, engine=object(),
        )
