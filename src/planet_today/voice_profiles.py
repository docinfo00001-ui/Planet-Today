"""Curated Maya 2 Native voice profiles for Planet Today's bilingual newsroom.

The default uses one named voice for both languages to preserve voice identity
across the English and Bangla editions. Voice choice remains configurable and
must be auditioned by a human before production acceptance.
"""
from __future__ import annotations

import os
from collections.abc import Mapping

# Maya's published roster. These ten voices have >=1 hour of training data in
# both Bengali and English; other roster voices may speak cross-lingually but
# are not selected for the newsroom default.
_BILINGUAL_VOICES = {
    "ahana": "Ahana",
    "vaidehi": "Vaidehi",
    "malini": "Malini",
    "charvi": "Charvi",
    "jahnavi": "Jahnavi",
    "anirban": "Anirban",
    "nakul": "Nakul",
    "vasant": "Vasant",
    "siddhant": "Siddhant",
    "satvik": "Satvik",
}

_DEFAULT_VOICE = "Siddhant"
_LANGUAGE_ENV = {
    "en": "PLANET_TODAY_TTS_VOICE_EN",
    "bn": "PLANET_TODAY_TTS_VOICE_BN",
}


def available_bilingual_voices() -> tuple[str, ...]:
    """Return canonical named voices trained for both project languages."""
    return tuple(_BILINGUAL_VOICES.values())


def resolve_voice_map(
    overrides: Mapping[str, str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Resolve and validate the English/Bangla voice pair.

    Explicit overrides take precedence over environment variables. If neither
    is supplied, the same professional adult male voice is used for both
    editions to preserve identity. This is a technical default, not a claim
    about accent quality or editorial suitability.
    """
    env = os.environ if environ is None else environ
    explicit = dict(overrides or {})
    unknown_languages = set(explicit) - {"en", "bn"}
    if unknown_languages:
        raise ValueError("voice map may contain only en and bn")

    result: dict[str, str] = {}
    for language in ("en", "bn"):
        raw = explicit.get(language)
        if raw is None:
            raw = env.get(_LANGUAGE_ENV[language], _DEFAULT_VOICE)
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError(f"{language} voice selection must not be empty")
        canonical = _BILINGUAL_VOICES.get(raw.strip().casefold())
        if canonical is None:
            raise ValueError(f"Unknown Maya voice for bilingual production: {raw.strip()}")
        result[language] = canonical

    # All entries in this curated list have documented Bengali and English
    # training data. Keep the explicit guard so future catalog edits fail safe.
    if result["bn"].casefold() not in _BILINGUAL_VOICES:
        raise ValueError(f"{result['bn']} is not trained for Bengali")
    if result["en"].casefold() not in _BILINGUAL_VOICES:
        raise ValueError(f"{result['en']} is not trained for English")
    return result
