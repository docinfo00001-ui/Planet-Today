import pytest

from planet_today.voice_profiles import resolve_voice_map


def test_default_bilingual_voice_profile_uses_one_consistent_broadcast_voice():
    assert resolve_voice_map(environ={}) == {"en": "Siddhant", "bn": "Siddhant"}


def test_voice_profile_can_be_overridden_per_language():
    result = resolve_voice_map(environ={
        "PLANET_TODAY_TTS_VOICE_EN": "Ahana",
        "PLANET_TODAY_TTS_VOICE_BN": "Jahnavi",
    })
    assert result == {"en": "Ahana", "bn": "Jahnavi"}


def test_voice_profile_rejects_unknown_voice_names():
    with pytest.raises(ValueError, match="Unknown Maya voice"):
        resolve_voice_map(environ={"PLANET_TODAY_TTS_VOICE_EN": "MadeUpVoice"})


def test_voice_profile_rejects_empty_overrides():
    with pytest.raises(ValueError, match="must not be empty"):
        resolve_voice_map(environ={"PLANET_TODAY_TTS_VOICE_BN": "   "})


def test_voice_profile_accepts_only_bilingual_trained_voices():
    # Voices with no Bengali training must not be selected for the Bangla news feed.
    with pytest.raises(ValueError, match="not trained for Bengali"):
        resolve_voice_map(environ={"PLANET_TODAY_TTS_VOICE_BN": "Abhay"})
