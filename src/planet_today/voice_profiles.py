"""Approved Maya 2 Native voice catalog and bilingual voice selection.

The catalog reflects the upstream trained-language roster. Accent and delivery
quality are not guaranteed by training-language coverage and require listening.
"""
from __future__ import annotations

import os


# Maya 2 Native reports these ten named voices as having at least one hour of
# training in both Bengali and English. Keep the roster explicit and fail closed.
VOICE_TRAINED_LANGUAGES = {
    "Ahana": frozenset({"bn", "en"}),
    "Vaidehi": frozenset({"bn", "en"}),
    "Malini": frozenset({"bn", "en"}),
    "Charvi": frozenset({"bn", "en"}),
    "Jahnavi": frozenset({"bn", "en"}),
    "Anirban": frozenset({"bn", "en"}),
    "Nakul": frozenset({"bn", "en"}),
    "Vasant": frozenset({"bn", "en"}),
    "Siddhant": frozenset({"bn", "en"}),
    "Satvik": frozenset({"bn", "en"}),
    "Abhay": frozenset({"en", "hi"}),
    "Nivedita": frozenset({"en", "hi"}),
    "Ishwari": frozenset({"hi"}),
    "Ritvik": frozenset({"hi"}),
    "Vrinda": frozenset({"hi"}),
    "Sreekar": frozenset({"en", "hi", "te"}),
    "Kayal": frozenset({"en", "ta"}),
    "Shaunak": frozenset({"en", "hi"}),
    "Akshat": frozenset({"en", "hi"}),
    "Tanushree": frozenset({"en", "hi"}),
}

DEFAULT_VOICE_MAP = {"en": "Siddhant", "bn": "Jahnavi"}

# Audition set spans steady/professional male and mature/calm female personas.
# This is a comparison shortlist, not a claim that any voice has a Bangladesh
# dialect or Modern RP accent.
VOICE_AUDITION_CANDIDATES = {
    "en": ("Siddhant", "Anirban", "Vasant", "Malini", "Vaidehi", "Jahnavi"),
    "bn": ("Siddhant", "Anirban", "Vasant", "Malini", "Vaidehi", "Jahnavi"),
}


def canonical_voice_for_language(language: str, voice: str) -> str:
    """Return the canonical voice name or reject unknown/untrained selections."""
    if language not in {"en", "bn"}:
        raise ValueError("language must be en or bn")
    if not isinstance(voice, str) or not voice.strip():
        raise ValueError("an explicitly selected Maya voice is required")
    lookup = {name.casefold(): name for name in VOICE_TRAINED_LANGUAGES}
    canonical = lookup.get(voice.strip().casefold())
    if canonical is None:
        raise ValueError(f"Unknown Maya 2 Native voice: {voice}")
    if language not in VOICE_TRAINED_LANGUAGES[canonical]:
        raise ValueError(f"Maya voice {canonical} is not trained for language {language}")
    return canonical


def resolve_voice_map(voice_map: dict | None = None) -> dict[str, str]:
    """Resolve an exact English/Bangla voice pair, with environment overrides."""
    if voice_map is None:
        raw = {
            "en": os.environ.get("PLANET_TODAY_TTS_VOICE_EN", DEFAULT_VOICE_MAP["en"]),
            "bn": os.environ.get("PLANET_TODAY_TTS_VOICE_BN", DEFAULT_VOICE_MAP["bn"]),
        }
    else:
        if not isinstance(voice_map, dict):
            raise ValueError("voice map must be an object with both en and bn")
        if set(voice_map) != {"en", "bn"}:
            if set(voice_map) - {"en", "bn"}:
                raise ValueError("voice map may contain only en and bn")
            raise ValueError("voice map must contain both en and bn")
        raw = voice_map

    return {
        language: canonical_voice_for_language(language, raw[language])
        for language in ("en", "bn")
    }
