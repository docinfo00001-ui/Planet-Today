"""Curated Maya 2 Native voice profiles for Planet Today's bilingual newsroom."""
from __future__ import annotations

import os
from collections.abc import Mapping

# Training-language metadata from Maya Research's published voice roster.
_VOICE_LANGUAGES = {
    "ahana": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "vaidehi": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "malini": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "charvi": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "jahnavi": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "ta", "te"),
    "anirban": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "nakul": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "vasant": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "ta", "te"),
    "siddhant": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "satvik": ("bn", "en", "gu", "hi", "kn", "ml", "mr", "or", "pa", "ta", "te"),
    "abhay": ("en", "hi"),
    "nivedita": ("en", "hi"),
    "ishwari": ("hi",),
    "ritvik": ("hi",),
    "vrinda": ("hi",),
    "sreekar": ("en", "hi", "te"),
    "kayal": ("en", "ta"),
    "shaunak": ("en", "hi"),
    "akshat": ("en", "hi"),
    "tanushree": ("en", "hi"),
}
_CANONICAL = {name.casefold(): name for name in (
    "Ahana", "Vaidehi", "Malini", "Charvi", "Jahnavi", "Anirban", "Nakul",
    "Vasant", "Siddhant", "Satvik", "Abhay", "Nivedita", "Ishwari",
    "Ritvik", "Vrinda", "Sreekar", "Kayal", "Shaunak", "Akshat", "Tanushree",
)}
_DEFAULT_VOICE = "Siddhant"
_LANGUAGE_ENV = {"en": "PLANET_TODAY_TTS_VOICE_EN", "bn": "PLANET_TODAY_TTS_VOICE_BN"}


def available_bilingual_voices() -> tuple[str, ...]:
    """Return named voices with documented training data in both en and bn."""
    return tuple(_CANONICAL[key] for key, languages in _VOICE_LANGUAGES.items()
                 if {"en", "bn"}.issubset(languages))


def resolve_voice_map(
    overrides: Mapping[str, str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Resolve a validated English/Bangla pair, defaulting to one shared voice."""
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
        key = raw.strip().casefold()
        canonical = _CANONICAL.get(key)
        if canonical is None:
            raise ValueError(f"Unknown Maya voice: {raw.strip()}")
        if language not in _VOICE_LANGUAGES[key]:
            label = "Bengali" if language == "bn" else "English"
            raise ValueError(f"{canonical} is not trained for {label}")
        result[language] = canonical
    return result
