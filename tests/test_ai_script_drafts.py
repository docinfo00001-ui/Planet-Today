import json
import sqlite3

import pytest

from planet_today.ai_script_drafts import (
    generate_bilingual_script, list_ai_script_drafts,
    review_ai_script_draft, save_ai_script_draft,
)
from planet_today.database import initialize_database
from planet_today.editorial_selection import record_editorial_decision
from planet_today.research_subsystem import review_research_brief


def setup_db():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize_database(db)
    brief = {
        "stories": [{
            "story_id": "story-1",
            "title": "Sample event",
            "summary": "A public institution issued a statement.",
            "sources": [{
                "source_id": "source-1",
                "publisher": "Example News",
                "url": "https://example.com/story",
            }],
        }]
    }
    db.execute(
        "INSERT INTO research_briefs (brief_id,candidate_title,payload_json) VALUES (?,?,?)",
        ("brief-1", "Sample event", json.dumps(brief)),
    )
    db.commit()
    return db, brief


def sample_model(_prompt):
    return json.dumps({
        "en": {
            "headline": "Institution issues statement",
            "narration": "A public institution issued a statement, according to the cited report.",
            "source_ids": ["source-1"],
        },
        "bn": {
            "headline": "প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে",
            "narration": "প্রতিবেদন অনুযায়ী, একটি সরকারি প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে।",
            "source_ids": ["source-1"],
        },
    })


def approve_and_select(db):
    review_research_brief(db, "brief-1", "APPROVED", "editor", "Source reviewed")
    record_editorial_decision(db, "brief-1", "SELECTED", "editor", 5, "Selected for review")


def test_generates_bilingual_script_and_requires_human_review():
    _, brief = setup_db()
    result = generate_bilingual_script(brief, {"summary": "A statement was issued."}, sample_model)
    assert set(result["languages"]) == {"en", "bn"}
    assert result["human_review_required"] is True
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["languages"]["bn"]["source_ids"] == ["source-1"]


def test_rejects_model_citations_outside_research_brief():
    _, brief = setup_db()

    def invalid_model(_prompt):
        result = json.loads(sample_model(""))
        result["bn"]["source_ids"] = ["made-up-source"]
        return json.dumps(result)

    with pytest.raises(ValueError, match="outside"):
        generate_bilingual_script(brief, {}, invalid_model)


def test_requires_both_languages_and_citations():
    _, brief = setup_db()
    with pytest.raises(ValueError, match="Both en and bn"):
        generate_bilingual_script(brief, {}, lambda _prompt: '{"en":{}}')


def test_saving_requires_approved_and_selected_brief():
    db, brief = setup_db()
    script = generate_bilingual_script(brief, {}, sample_model)
    with pytest.raises(ValueError, match="approved"):
        save_ai_script_draft(db, "brief-1", "writer", {}, script)
    approve_and_select(db)
    draft_id = save_ai_script_draft(db, "brief-1", "writer", {}, script)
    [draft] = list_ai_script_drafts(db)
    assert draft["draft_id"] == draft_id
    assert draft["status"] == "DRAFT_REVIEW_REQUIRED"


def test_review_does_not_publish_and_is_audited():
    db, brief = setup_db()
    approve_and_select(db)
    script = generate_bilingual_script(brief, {}, sample_model)
    draft_id = save_ai_script_draft(db, "brief-1", "writer", {}, script)
    review_ai_script_draft(db, draft_id, "APPROVED_FOR_PRODUCTION", "editor", "Reviewed")
    [draft] = list_ai_script_drafts(db)
    stored = json.loads(draft["script_json"])
    assert draft["status"] == "APPROVED_FOR_PRODUCTION"
    assert stored["publication_status"] == "NOT_PUBLISHED"
    assert db.execute(
        "SELECT COUNT(*) FROM audit_events WHERE target_id=? AND action='AI_SCRIPT_DRAFT_REVIEWED'",
        (draft_id,),
    ).fetchone()[0] == 1


def test_review_rejects_invalid_decision_and_unknown_draft():
    db, _ = setup_db()
    with pytest.raises(ValueError, match="Decision"):
        review_ai_script_draft(db, "missing", "PUBLISHED", "editor")
    with pytest.raises(KeyError):
        review_ai_script_draft(db, "missing", "REJECTED", "editor")


def test_rejects_bilingual_versions_with_different_source_sets():
    _, brief = setup_db()
    brief["stories"][0]["sources"].append({
        "source_id": "source-2",
        "publisher": "Second Example News",
        "url": "https://second.example/story",
    })

    def mismatched_model(_prompt):
        return json.dumps({
            "en": {
                "headline": "Institution issues statement",
                "narration": "A public institution issued a statement.",
                "source_ids": ["source-1"],
            },
            "bn": {
                "headline": "প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে",
                "narration": "একটি সরকারি প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে।",
                "source_ids": ["source-2"],
            },
        })

    with pytest.raises(ValueError, match="same source set"):
        generate_bilingual_script(brief, {}, mismatched_model)
