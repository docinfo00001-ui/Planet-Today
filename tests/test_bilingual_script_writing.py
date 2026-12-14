import json
import sqlite3

import pytest

from planet_today.database import initialize_database
from planet_today.editorial_selection import record_editorial_decision
from planet_today.research_subsystem import review_research_brief
from planet_today.script_writing import create_script_draft, list_script_drafts


def setup_bilingual_brief():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize_database(db)
    payload = {
        "stories": [{
            "story_id": "story-1",
            "summary": "Parliament approved the climate bill after a recorded vote.",
            "localized_content": {
                "en": {"headline": "Parliament approves climate bill",
                       "summary": "Parliament approved the climate bill after a recorded vote."},
                "bn": {"headline": "সংসদে জলবায়ু বিল পাস",
                       "summary": "সংসদে ভোটের মাধ্যমে জলবায়ু বিলটি পাস হয়েছে।"}
            },
            "sources": [{"source_id": "src-1", "publisher": "Alpha News",
                         "url": "https://alpha.example/story"}]
        }]
    }
    db.execute(
        "INSERT INTO research_briefs (brief_id,candidate_title,payload_json) VALUES (?,?,?)",
        ("brief-1", "Parliament approves climate bill", json.dumps(payload, ensure_ascii=False)),
    )
    review_research_brief(db, "brief-1", "APPROVED", "chief-editor", "Evidence reviewed")
    record_editorial_decision(db, "brief-1", "SELECTED", "chief-editor", 5, "High public interest")
    return db


def test_bilingual_draft_contains_bangla_and_english_with_shared_sources():
    db = setup_bilingual_brief()
    draft_id = create_script_draft(db, "brief-1", "writer", languages=["en", "bn"])
    [draft] = list_script_drafts(db, "brief-1")
    package = json.loads(draft["script_json"])
    assert draft_id == draft["draft_id"]
    assert set(package["language_versions"]) == {"en", "bn"}
    assert "Parliament approved" in package["language_versions"]["en"]["narration"]
    assert "সংসদে ভোটের মাধ্যমে" in package["language_versions"]["bn"]["narration"]
    assert package["language_versions"]["en"]["sources"] == package["language_versions"]["bn"]["sources"]
    assert package["human_review_required"] is True


def test_bilingual_draft_rejects_missing_reviewed_translation_instead_of_guessing():
    db = setup_bilingual_brief()
    payload = json.loads(db.execute(
        "SELECT payload_json FROM research_briefs WHERE brief_id='brief-1'"
    ).fetchone()[0])
    del payload["stories"][0]["localized_content"]["bn"]
    db.execute("UPDATE research_briefs SET payload_json=? WHERE brief_id='brief-1'",
               (json.dumps(payload, ensure_ascii=False),))
    db.commit()
    with pytest.raises(ValueError, match="bn"):
        create_script_draft(db, "brief-1", "writer", languages=["en", "bn"])


def test_bilingual_draft_preserves_bangla_unicode_after_database_round_trip():
    db = setup_bilingual_brief()
    create_script_draft(db, "brief-1", "writer", languages=["bn"])
    package = json.loads(list_script_drafts(db, "brief-1")[0]["script_json"])
    assert "সংসদে জলবায়ু বিল পাস" == package["language_versions"]["bn"]["headline"]


def test_script_writer_rejects_unsupported_language():
    db = setup_bilingual_brief()
    with pytest.raises(ValueError, match="language"):
        create_script_draft(db, "brief-1", "writer", languages=["fr"])
