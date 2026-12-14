"""Acceptance checks for source-traceable bilingual script packages."""
from __future__ import annotations

REQUIRED_LANGUAGES = {"en", "bn"}


def validate_bilingual_script_package(package: dict) -> list[str]:
    errors: list[str] = []
    versions = package.get("language_versions")
    if not isinstance(versions, dict):
        return ["language_versions must be an object"]
    missing = REQUIRED_LANGUAGES - set(versions)
    if missing:
        errors.append("missing language versions: " + ", ".join(sorted(missing)))
    for language in sorted(REQUIRED_LANGUAGES & set(versions)):
        version = versions[language]
        if not isinstance(version, dict):
            errors.append(f"{language}: version must be an object")
            continue
        if version.get("language") != language:
            errors.append(f"{language}: language marker mismatch")
        for field in ("headline", "narration", "opening", "closing"):
            if not isinstance(version.get(field), str) or not version[field].strip():
                errors.append(f"{language}: {field} is required")
        if not version.get("editorial_decision_id"):
            errors.append(f"{language}: editorial decision provenance is required")
        sources = version.get("sources")
        if not isinstance(sources, list) or not sources:
            errors.append(f"{language}: at least one source is required")
        else:
            for source in sources:
                if (not isinstance(source, dict) or not source.get("source_id")
                        or not source.get("publisher")
                        or not str(source.get("url", "")).startswith("https://")):
                    errors.append(f"{language}: source record is incomplete")
                    break
        if version.get("human_review_required") is not True:
            errors.append(f"{language}: human review gate must remain enabled")
    if REQUIRED_LANGUAGES.issubset(versions):
        en_sources = versions["en"].get("sources", [])
        bn_sources = versions["bn"].get("sources", [])
        if en_sources != bn_sources:
            errors.append("English and Bangla versions must share identical source provenance")
        if versions["en"].get("editorial_decision_id") != versions["bn"].get("editorial_decision_id"):
            errors.append("English and Bangla versions must share the same editorial decision")
    if package.get("human_review_required") is not True:
        errors.append("package-level human review gate must remain enabled")
    return errors
