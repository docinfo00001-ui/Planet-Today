from planet_today.script_acceptance import apply_fact_parity_review, validate_bilingual_script_package


def valid_package():
    source = {"source_id": "src-1", "publisher": "Example News", "url": "https://example.com/a"}
    fact = {"fact_id": "fact-1", "canonical_fact": "The council approved 12 projects on 2026-12-01.",
            "entities": ["City Council"], "quantities": ["12", "2026-12-01"], "source_ids": ["src-1"]}
    def version(lang, headline, narration, excerpt):
        coverage = {"fact_id": "fact-1", "excerpt": excerpt,
                    "alignment_status": "MATCHED", "entities": ["City Council"],
                    "quantities": ["12", "2026-12-01"]}
        return {
            "language": lang, "headline": headline, "narration": narration,
            "opening": narration, "closing": narration, "sources": [dict(source)],
            "editorial_decision_id": "decision-1", "human_review_required": True,
            "fact_coverage": [coverage],
        }
    return {
        "language_versions": {
            "en": version("en", "Council approves 12 projects", "The council approved 12 projects.", "The council approved 12 projects."),
            "bn": version("bn", "পরিষদ ১২টি প্রকল্প অনুমোদন করেছে", "পরিষদ ১২টি প্রকল্প অনুমোদন করেছে।", "পরিষদ ১২টি প্রকল্প অনুমোদন করেছে।"),
        },
        "fact_ledger": [fact],
        "parity_review": {"decision": "APPROVED", "reviewer": "editor-1",
                          "reviewed_at": "2026-12-14T20:00:00Z"},
        "human_review_required": True,
    }


def test_accepts_bilingual_package_with_shared_fact_ledger_and_editor_signoff():
    assert validate_bilingual_script_package(valid_package()) == []


def test_rejects_fact_missing_from_bangla_version():
    package = valid_package()
    package["language_versions"]["bn"]["fact_coverage"] = []
    errors = validate_bilingual_script_package(package)
    assert any("bn: missing fact coverage for fact-1" in error for error in errors)


def test_rejects_entity_or_quantity_mismatch_between_canonical_fact_and_translation():
    package = valid_package()
    package["language_versions"]["bn"]["fact_coverage"][0]["quantities"] = ["13", "2026-12-01"]
    errors = validate_bilingual_script_package(package)
    assert any("bn: fact-1 quantities do not match canonical ledger" in error for error in errors)


def test_rejects_unreviewed_or_unapproved_semantic_parity():
    package = valid_package()
    package["parity_review"]["decision"] = "PENDING"
    errors = validate_bilingual_script_package(package)
    assert any("parity review must be APPROVED" in error for error in errors)


def test_rejects_different_source_provenance_between_languages():
    package = valid_package()
    package["language_versions"]["bn"]["sources"][0]["source_id"] = "src-2"
    errors = validate_bilingual_script_package(package)
    assert any("identical source provenance" in error for error in errors)


def test_rejects_duplicate_fact_ids_and_missing_review_identity():
    package = valid_package()
    package["fact_ledger"].append(dict(package["fact_ledger"][0]))
    package["parity_review"]["reviewer"] = ""
    errors = validate_bilingual_script_package(package)
    assert any("fact_ledger contains duplicate fact IDs" in error for error in errors)
    assert any("parity reviewer identity is required" in error for error in errors)



def test_apply_fact_parity_review_attaches_both_language_maps():
    script = {"languages": {"en": {"headline": "Title"}, "bn": {"headline": "শিরোনাম"}}}
    payload = {
        "fact_ledger": [{"fact_id": "F1", "canonical_fact": "A fact",
                         "entities": [], "quantities": [], "source_ids": ["S1"]}],
        "en_fact_coverage": [{"fact_id": "F1", "excerpt": "A fact",
                              "alignment_status": "MATCHED", "entities": [], "quantities": []}],
        "bn_fact_coverage": [{"fact_id": "F1", "excerpt": "একটি তথ্য",
                              "alignment_status": "MATCHED", "entities": [], "quantities": []}],
    }
    result = apply_fact_parity_review(script, payload, "editor", "2026-12-14T20:00:00Z")
    assert result["languages"]["en"]["fact_coverage"] == payload["en_fact_coverage"]
    assert result["languages"]["bn"]["fact_coverage"] == payload["bn_fact_coverage"]
    assert result["parity_review"]["decision"] == "APPROVED"


def test_apply_fact_parity_review_rejects_missing_language_mapping():
    script = {"languages": {"en": {"headline": "Title"}}}
    payload = {"fact_ledger": [{"fact_id": "F1", "canonical_fact": "A fact"}],
               "en_fact_coverage": [], "bn_fact_coverage": []}
    try:
        apply_fact_parity_review(script, payload, "editor", "2026-12-14T20:00:00Z")
        assert False, "both language versions are mandatory"
    except ValueError as exc:
        assert "both English and Bangla" in str(exc)


def test_rejects_fact_excerpt_that_is_not_in_its_language_narration():
    package = valid_package()
    package["language_versions"]["bn"]["fact_coverage"][0]["excerpt"] = "The council approved 12 projects."
    errors = validate_bilingual_script_package(package)
    assert any("bn: fact-1 excerpt is not present in the narration" in error for error in errors)

def test_rejects_malformed_source_id_type_without_crashing():
    package = valid_package()
    package["language_versions"]["bn"]["sources"].append({
        "source_id": 42, "publisher": "Example News", "url": "https://example.com/b"
    })

    errors = validate_bilingual_script_package(package)

    assert any("source record is incomplete" in error for error in errors)
