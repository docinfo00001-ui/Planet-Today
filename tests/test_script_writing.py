import json
import sqlite3

import pytest

from planet_today.database import initialize_database
from planet_today.editorial_selection import record_editorial_decision
from planet_today.research_subsystem import review_research_brief
from planet_today.script_writing import create_script_draft, list_script_drafts


def setup():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize_database(db)
    payload = {
        "cluster_id": "brief-1",
        "candidate_title": "Parliament approves climate bill",
        "stories": [
            {
                "story_id": "story-1",
                "title": "Parliament approves climate bill",
                "summary": "Lawmakers approved the climate bill after a recorded vote.",
                "sources": [
                    {"source_id": "src-1", "publisher": "Alpha News",
                     "url": "https://alpha.example/story", "published_at": "2026-12-14T08:00:00Z"}
                ],
            }
        ],
    }
    db.execute(
        "INSERT INTO research_briefs (brief_id,candidate_title,payload_json) VALUES (?,?,?)",
        ("brief-1", payload["candidate_title"], json.dumps(payload)),
    )
    db.commit()
    return db


def select_brief(db):
    review_research_brief(db, "brief-1", "APPROVED", "chief-editor", "Evidence reviewed")
    record_editorial_decision(
        db, "brief-1", "SELECTED", "chief-editor", 5, "High public interest"
    )


def test_script_draft_requires_human_selected_story():
    db = setup()
    with pytest.raises(ValueError, match="selected"):
        create_script_draft(db, "brief-1", "news-writer")


def test_script_draft_contains_only_traceable_story_material_and_source_links():
    db = setup()
    select_brief(db)
    draft_id = create_script_draft(db, "brief-1", "news-writer")
    [draft] = list_script_drafts(db, "brief-1")
    script = json.loads(draft["script_json"])
    assert draft["draft_id"] == draft_id
    assert draft["status"] == "DRAFT_REVIEW_REQUIRED"
    assert draft["writer"] == "news-writer"
    assert script["headline"] == "Parliament approves climate bill"
    assert "Lawmakers approved the climate bill" in script["narration"]
    assert script["sources"][0]["url"] == "https://alpha.example/story"
    assert script["human_review_required"] is True
    assert db.execute(
        "SELECT COUNT(*) FROM audit_events WHERE action='SCRIPT_DRAFT_CREATED' AND target_id=?",
        (draft_id,),
    ).fetchone()[0] == 1


def test_script_draft_rejects_unknown_brief_and_missing_writer():
    db = setup()
    select_brief(db)
    with pytest.raises(KeyError):
        create_script_draft(db, "missing", "news-writer")
    with pytest.raises(ValueError, match="writer"):
        create_script_draft(db, "brief-1", " ")


def test_script_draft_requires_source_traceability_and_summary():
    db = setup()
    select_brief(db)
    payload = {
        "candidate_title": "Unsubstantiated headline",
        "stories": [{"story_id": "s1", "title": "Unsubstantiated headline",
                     "summary": "", "sources": []}],
    }
    db.execute("UPDATE research_briefs SET payload_json=? WHERE brief_id='brief-1'",
               (json.dumps(payload),))
    db.commit()
    with pytest.raises(ValueError, match="summary"):
        create_script_draft(db, "brief-1", "news-writer")


def test_script_drafts_are_append_only_versions():
    db = setup()
    select_brief(db)
    create_script_draft(db, "brief-1", "writer-1")
    create_script_draft(db, "brief-1", "writer-2")
    drafts = list_script_drafts(db, "brief-1")
    assert len(drafts) == 2
    assert {draft["writer"] for draft in drafts} == {"writer-1", "writer-2"}
