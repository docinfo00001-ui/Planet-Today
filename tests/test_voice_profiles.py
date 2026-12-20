import pytest

from planet_today.voice_profiles import (
    DEFAULT_VOICE_MAP,
    VOICE_AUDITION_CANDIDATES,
    resolve_voice_map,
)


def test_default_voice_map_uses_voices_trained_in_both_languages():
    assert DEFAULT_VOICE_MAP == {"en": "Siddhant", "bn": "Jahnavi"}
    assert resolve_voice_map() == DEFAULT_VOICE_MAP


def test_voice_map_can_be_overridden_with_environment(monkeypatch):
    monkeypatch.setenv("PLANET_TODAY_TTS_VOICE_EN", "Anirban")
    monkeypatch.setenv("PLANET_TODAY_TTS_VOICE_BN", "Vaidehi")
    assert resolve_voice_map() == {"en": "Anirban", "bn": "Vaidehi"}


def test_voice_map_canonicalizes_case_and_whitespace():
    assert resolve_voice_map({"en": "  siddhant ", "bn": " jAHNavi "}) == {
        "en": "Siddhant", "bn": "Jahnavi"
    }


@pytest.mark.parametrize("language,voice", [("en", "Ishwari"), ("bn", "Abhay")])
def test_voice_map_rejects_voice_not_trained_for_target_language(language, voice):
    with pytest.raises(ValueError, match="not trained"):
        resolve_voice_map({"en": voice, "bn": "Jahnavi"} if language == "en" else {"en": "Siddhant", "bn": voice})


def test_voice_map_rejects_unknown_voice():
    with pytest.raises(ValueError, match="Unknown Maya"):
        resolve_voice_map({"en": "UnlistedVoice", "bn": "Jahnavi"})


def test_voice_map_requires_both_languages_and_no_unknown_keys():
    with pytest.raises(ValueError, match="both en and bn"):
        resolve_voice_map({"en": "Siddhant"})
    with pytest.raises(ValueError, match="only en and bn"):
        resolve_voice_map({"en": "Siddhant", "bn": "Jahnavi", "hi": "Ahana"})


def test_audition_candidates_are_available_in_both_languages():
    assert set(VOICE_AUDITION_CANDIDATES) == {"en", "bn"}
    assert len(VOICE_AUDITION_CANDIDATES["en"]) >= 3
    assert len(VOICE_AUDITION_CANDIDATES["bn"]) >= 3
