from planet_today.script_acceptance import (
    apply_fact_parity_review,
    validate_bilingual_script_package,
)


def test_fact_parity_review_updates_the_same_language_versions_schema():
    script = {
        "human_review_required": True,
        "language_versions": {
            "en": {
                "language": "en",
                "headline": "Climate bill passes",
                "opening": "Here is the report.",
                "narration": "The bill passed after a recorded vote.",
                "closing": "More updates will follow.",
                "sources": [{"source_id": "src-1", "publisher": "Alpha", "url": "https://alpha.example/story"}],
                "editorial_decision_id": "decision-1",
                "human_review_required": True,
            },
            "bn": {
                "language": "bn",
                "headline": "জলবায়ু বিল পাস",
                "opening": "এটি সর্বশেষ প্রতিবেদন।",
                "narration": "ভোটের মাধ্যমে বিলটি পাস হয়েছে।",
                "closing": "আরও তথ্য জানানো হবে।",
                "sources": [{"source_id": "src-1", "publisher": "Alpha", "url": "https://alpha.example/story"}],
                "editorial_decision_id": "decision-1",
                "human_review_required": True,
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

    assert set(reviewed["language_versions"]) == {"en", "bn"}
    assert reviewed["language_versions"]["en"]["fact_coverage"][0]["fact_id"] == "fact-1"
    assert reviewed["language_versions"]["bn"]["fact_coverage"][0]["excerpt"] == bn_excerpt
    assert validate_bilingual_script_package(reviewed) == []
