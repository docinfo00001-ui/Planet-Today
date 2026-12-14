from planet_today.script_acceptance import validate_bilingual_script_package


def package():
    source = [{"source_id": "s1", "publisher": "Example", "url": "https://example.org/story"}]
    def version(language):
        return {"language": language, "headline": "Headline", "narration": "Narration",
                "opening": "Opening", "closing": "Closing", "sources": source,
                "editorial_decision_id": "decision-1", "human_review_required": True}
    return {"language_versions": {"en": version("en"), "bn": version("bn")},
            "human_review_required": True}


def test_accepts_complete_bilingual_package_with_shared_provenance():
    assert validate_bilingual_script_package(package()) == []


def test_rejects_missing_bangla_version():
    value = package()
    del value["language_versions"]["bn"]
    assert any("bn" in error for error in validate_bilingual_script_package(value))


def test_rejects_source_provenance_mismatch():
    value = package()
    value["language_versions"]["bn"]["sources"] = []
    assert any("source" in error for error in validate_bilingual_script_package(value))


def test_rejects_disabled_human_review_gate():
    value = package()
    value["language_versions"]["en"]["human_review_required"] = False
    assert any("human review" in error for error in validate_bilingual_script_package(value))
