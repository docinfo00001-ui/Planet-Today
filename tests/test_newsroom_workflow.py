import json
import sqlite3

from planet_today.database import initialize_database
from planet_today.editorial_selection import record_editorial_decision
from planet_today.ai_script_drafts import save_ai_script_draft, review_ai_script_draft
from planet_today.research_subsystem import review_research_brief
from planet_today.newsroom_workflow import run_approved_newsroom_workflow


def _approved_draft():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize_database(db)
    brief = {"stories": [{"sources": [{
        "source_id": "source-1", "publisher": "Example", "url": "https://example.org/news"
    }]}]}
    db.execute("INSERT INTO research_briefs (brief_id,candidate_title,payload_json) VALUES (?,?,?)",
               ("brief-1", "Test story", json.dumps(brief)))
    db.commit()
    review_research_brief(db, "brief-1", "APPROVED", "editor", "Reviewed")
    record_editorial_decision(db, "brief-1", "SELECTED", "editor", 5, "Selected")
    fact = {"fact_id": "f1", "canonical_fact": "A public body issued a statement.",
            "entities": ["public body"], "quantities": [], "source_ids": ["source-1"]}
    coverage = [{"fact_id": "f1", "excerpt": "A public body issued a statement.",
                 "alignment_status": "MATCHED", "entities": ["public body"], "quantities": []}]
    script = {
        "languages": {
            "en": {"language": "en", "headline": "Public body issues statement",
                   "narration": "A public body issued a statement.", "source_ids": ["source-1"],
                   "fact_coverage": coverage},
            "bn": {"language": "bn", "headline": "বিবৃতি প্রকাশ",
                   "narration": "একটি সংস্থা বিবৃতি প্রকাশ করেছে।", "source_ids": ["source-1"],
                   "fact_coverage": coverage},
        },
        "fact_ledger": [fact],
        "parity_review": {"decision": "APPROVED", "reviewer": "editor",
                          "reviewed_at": "2026-12-14T20:00:00Z"},
        "human_review_required": True, "publication_status": "NOT_PUBLISHED",
    }
    draft_id = save_ai_script_draft(db, "brief-1", "writer", {}, script)
    review_ai_script_draft(db, draft_id, "APPROVED_FOR_PRODUCTION", "editor", "Approved")
    return db, draft_id


def test_single_workflow_enforces_existing_editorial_and_parity_gates(tmp_path):
    db, draft_id = _approved_draft()
    result = run_approved_newsroom_workflow(db, draft_id, tmp_path)
    assert result["status"] == "BLOCKED_AUDIO"
    assert "en" in result["blockers"] and "bn" in result["blockers"]
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["owner_approval_required"] is True
    assert (tmp_path / f"{draft_id}-en-title.svg").is_file()
    assert (tmp_path / f"{draft_id}-bn-title.svg").is_file()


def test_single_workflow_rejects_unapproved_script(tmp_path):
    db, draft_id = _approved_draft()
    db.execute("UPDATE ai_script_drafts SET status='DRAFT_REVIEW_REQUIRED' WHERE draft_id=?", (draft_id,))
    db.commit()
    try:
        run_approved_newsroom_workflow(db, draft_id, tmp_path)
        assert False, "unapproved script must not enter production"
    except ValueError as exc:
        assert "APPROVED_FOR_PRODUCTION" in str(exc)
