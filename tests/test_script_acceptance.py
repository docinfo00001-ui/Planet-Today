from planet_today.script_acceptance import apply_fact_parity_review


def test_fact_parity_review_preserves_draft_schema_until_production_mapping():
    # AI script drafts intentionally use "languages". The production pipeline
    # later maps these draft versions into "language_versions" before validation.
    script = {
        "human_review_required": True,
        "languages": {
            "en": {
                "headline": "Climate bill passes",
                "narration": "The bill passed after a recorded vote.",
                "source_ids": ["src-1"],
            },
            "bn": {
                "headline": "জলবায়ু বিল পাস",
                "narration": "ভোটের মাধ্যমে বিলটি পাস হয়েছে।",
                "source_ids": ["src-1"],
            },
        },
    }
    fact_ledger = [{
        "fact_id": "fact-1",
        "canonical_fact": "The bill passed after a recorded vote.",
        "entities": ["climate bill"],
        "quantities": [],
        "source_ids": ["src-1"],
    }]
    en_excerpt = "The bill passed after a recorded vote."
    bn_excerpt = "ভোটের মাধ্যমে বিলটি পাস হয়েছে।"
    review_payload = {
        "fact_ledger": fact_ledger,
        "en_fact_coverage": [{
            "fact_id": "fact-1", "excerpt": en_excerpt,
            "alignment_status": "MATCHED", "entities": ["climate bill"], "quantities": [],
        }],
        "bn_fact_coverage": [{
            "fact_id": "fact-1", "excerpt": bn_excerpt,
            "alignment_status": "MATCHED", "entities": ["climate bill"], "quantities": [],
        }],
    }

    reviewed = apply_fact_parity_review(
        script, review_payload, reviewer="editor-1", reviewed_at="2026-12-15T00:00:00Z"
    )

    assert reviewed["languages"]["en"]["fact_coverage"] == review_payload["en_fact_coverage"]
    assert reviewed["languages"]["bn"]["fact_coverage"] == review_payload["bn_fact_coverage"]
    assert reviewed["parity_review"]["decision"] == "APPROVED"
    assert "language_versions" not in reviewed
    assert "fact_ledger" not in script
    assert "parity_review" not in script


def test_fact_parity_review_rejects_non_string_reviewer_without_crashing():
    script = {"languages": {"en": {}, "bn": {}}}
    payload = {
        "fact_ledger": [{"fact_id": "f1", "canonical_fact": "A fact."}],
        "en_fact_coverage": [],
        "bn_fact_coverage": [],
    }

    import pytest
    with pytest.raises(ValueError, match="reviewer"):
        apply_fact_parity_review(
            script, payload, reviewer=None, reviewed_at="2026-12-15T00:00:00Z"
        )


def test_fact_parity_review_rejects_non_object_language_mapping():
    script = {"languages": None}
    payload = {
        "fact_ledger": [{"fact_id": "f1", "canonical_fact": "A fact."}],
        "en_fact_coverage": [],
        "bn_fact_coverage": [],
    }

    import pytest
    with pytest.raises(ValueError, match="both English and Bangla"):
        apply_fact_parity_review(
            script, payload, reviewer="editor", reviewed_at="2026-12-15T00:00:00Z"
        )
