"""Acceptance checks for source-traceable bilingual script packages.

Deterministic checks protect source, entity, quantity and claim coverage parity.
Meaning-level equivalence still requires an identified human editor's sign-off.
"""
from __future__ import annotations

from datetime import datetime

REQUIRED_LANGUAGES = {"en", "bn"}


def _source_signature(sources: list) -> list[tuple[str, str, str]]:
    # Normalize malformed values so provenance comparison never crashes before
    # the validator can return a structured source-record error.
    return sorted(
        tuple(str(source.get(field, "")) for field in ("source_id", "publisher", "url"))
        for source in sources if isinstance(source, dict)
    )


def _valid_timestamp(value: str) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def validate_bilingual_script_package(package: dict) -> list[str]:
    errors: list[str] = []
    if not isinstance(package, dict):
        return ["package must be an object"]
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
                if not isinstance(source, dict):
                    errors.append(f"{language}: source record is incomplete")
                    break
                source_id, publisher, url = (
                    source.get("source_id"), source.get("publisher"), source.get("url")
                )
                if (not isinstance(source_id, str) or not source_id.strip()
                        or not isinstance(publisher, str) or not publisher.strip()
                        or not isinstance(url, str) or not url.startswith("https://")):
                    errors.append(f"{language}: source record is incomplete")
                    break
        if version.get("human_review_required") is not True:
            errors.append(f"{language}: human review gate must remain enabled")

    if REQUIRED_LANGUAGES.issubset(versions) and all(
        isinstance(versions.get(lang), dict) for lang in REQUIRED_LANGUAGES
    ):
        en, bn = versions["en"], versions["bn"]
        if _source_signature(en.get("sources", [])) != _source_signature(bn.get("sources", [])):
            errors.append("English and Bangla versions must share identical source provenance")
        if en.get("editorial_decision_id") != bn.get("editorial_decision_id"):
            errors.append("English and Bangla versions must share the same editorial decision")

    ledger = package.get("fact_ledger")
    if not isinstance(ledger, list) or not ledger:
        errors.append("fact_ledger must contain at least one canonical fact")
        ledger = []
    fact_ids = []
    for fact in ledger:
        if not isinstance(fact, dict) or not fact.get("fact_id") or not fact.get("canonical_fact"):
            errors.append("each fact_ledger entry requires fact_id and canonical_fact")
            continue
        fact_ids.append(fact["fact_id"])
        if (not isinstance(fact.get("entities"), list)
                or not isinstance(fact.get("quantities"), list)
                or not isinstance(fact.get("source_ids"), list) or not fact.get("source_ids")):
            errors.append(f"{fact['fact_id']}: canonical entities, quantities and source_ids must be explicit lists")
        else:
            for language in sorted(REQUIRED_LANGUAGES & set(versions)):
                version = versions[language]
                if isinstance(version, dict):
                    available = {source.get("source_id") for source in version.get("sources", [])
                                 if isinstance(source, dict)}
                    if not set(fact["source_ids"]).issubset(available):
                        errors.append(f"{language}: {fact['fact_id']} references a source absent from its source list")
    if len(fact_ids) != len(set(fact_ids)):
        errors.append("fact_ledger contains duplicate fact IDs")

    expected_ids = set(fact_ids)
    for language in sorted(REQUIRED_LANGUAGES & set(versions)):
        version = versions[language]
        if not isinstance(version, dict):
            continue
        coverage = version.get("fact_coverage")
        if not isinstance(coverage, list):
            errors.append(f"{language}: fact_coverage must be a list")
            continue
        coverage_ids = [item.get("fact_id") for item in coverage if isinstance(item, dict)]
        if len(coverage_ids) != len(set(coverage_ids)):
            errors.append(f"{language}: duplicate fact coverage IDs")
        for fact_id in sorted(expected_ids - set(coverage_ids)):
            errors.append(f"{language}: missing fact coverage for {fact_id}")
        for item in coverage:
            if not isinstance(item, dict):
                errors.append(f"{language}: fact coverage entries must be objects")
                continue
            fact_id = item.get("fact_id")
            fact = next((entry for entry in ledger if isinstance(entry, dict)
                         and entry.get("fact_id") == fact_id), None)
            if fact is None:
                errors.append(f"{language}: coverage references unknown fact {fact_id}")
                continue
            if not isinstance(item.get("excerpt"), str) or not item["excerpt"].strip():
                errors.append(f"{language}: {fact_id} requires a supporting script excerpt")
            elif item["excerpt"].strip() not in str(version.get("narration", "")):
                errors.append(f"{language}: {fact_id} excerpt is not present in the narration")
            if item.get("alignment_status") != "MATCHED":
                errors.append(f"{language}: {fact_id} is not marked MATCHED")
            if item.get("entities") != fact.get("entities"):
                errors.append(f"{language}: {fact_id} entities do not match canonical ledger")
            if item.get("quantities") != fact.get("quantities"):
                errors.append(f"{language}: {fact_id} quantities do not match canonical ledger")

    parity = package.get("parity_review")
    if not isinstance(parity, dict) or parity.get("decision") != "APPROVED":
        errors.append("parity review must be APPROVED by a human editor")
    else:
        if not isinstance(parity.get("reviewer"), str) or not parity["reviewer"].strip():
            errors.append("parity reviewer identity is required")
        if not _valid_timestamp(parity.get("reviewed_at")):
            errors.append("parity review requires a valid ISO-8601 reviewed_at timestamp")
    if package.get("human_review_required") is not True:
        errors.append("package-level human review gate must remain enabled")
    return errors



def apply_fact_parity_review(script: dict, review_payload: dict, reviewer: str,
                             reviewed_at: str) -> dict:
    """Attach an editor-prepared canonical fact ledger and both language mappings."""
    if not isinstance(script, dict) or not isinstance(review_payload, dict):
        raise ValueError("script and parity review payload must be JSON objects")
    fact_ledger = review_payload.get("fact_ledger")
    en_coverage = review_payload.get("en_fact_coverage")
    bn_coverage = review_payload.get("bn_fact_coverage")
    if not isinstance(fact_ledger, list) or not fact_ledger:
        raise ValueError("fact_ledger must contain at least one canonical fact")
    if not isinstance(en_coverage, list) or not isinstance(bn_coverage, list):
        raise ValueError("English and Bangla fact coverage must both be lists")
    if not isinstance(reviewer, str) or not reviewer.strip() or not _valid_timestamp(reviewed_at):
        raise ValueError("reviewer and valid ISO-8601 review timestamp are required")
    updated = dict(script)
    updated["fact_ledger"] = fact_ledger
    updated["parity_review"] = {
        "decision": "APPROVED", "reviewer": reviewer.strip(), "reviewed_at": reviewed_at,
    }
    languages = script.get("languages")
    if not isinstance(languages, dict):
        raise ValueError("both English and Bangla script versions are required")
    updated_languages = dict(languages)
    if not isinstance(updated_languages.get("en"), dict) or not isinstance(updated_languages.get("bn"), dict):
        raise ValueError("both English and Bangla script versions are required")
    updated_languages["en"] = dict(updated_languages["en"], fact_coverage=en_coverage)
    updated_languages["bn"] = dict(updated_languages["bn"], fact_coverage=bn_coverage)
    updated["languages"] = updated_languages
    return updated
