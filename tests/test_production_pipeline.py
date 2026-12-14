import json
import sqlite3
from pathlib import Path

import soundfile as sf

from planet_today.database import initialize_database
from planet_today.editorial_selection import record_editorial_decision
from planet_today.production_pipeline import prepare_production_preview
from planet_today.research_subsystem import review_research_brief
from planet_today.ai_script_drafts import save_ai_script_draft, review_ai_script_draft


class FakeEngine:
    def generate(self, text, *, lang, voice, normalize):
        assert text.strip()
        assert lang in {"en", "bn"}
        assert voice
        assert normalize is True
        return [0.0] * 24000


def setup_approved_draft():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize_database(db)
    brief = {"stories": [{
        "story_id": "story-1", "title": "Sample event",
        "summary": "A public institution issued a statement.",
        "sources": [{"source_id": "source-1", "publisher": "Example News",
                     "url": "https://example.com/story"}],
    }]}
    db.execute("INSERT INTO research_briefs (brief_id,candidate_title,payload_json) VALUES (?,?,?)",
               ("brief-1", "Sample event", json.dumps(brief)))
    db.commit()
    review_research_brief(db, "brief-1", "APPROVED", "editor", "Reviewed source")
    decision_id = record_editorial_decision(db, "brief-1", "SELECTED", "editor", 5, "Selected")
    fact_ledger = [{
        "fact_id": "fact-1",
        "canonical_fact": "A public institution issued a statement.",
        "entities": ["Public institution"],
        "quantities": [], "source_ids": ["source-1"],
    }]
    coverage = [{
        "fact_id": "fact-1",
        "excerpt": "A public institution issued a statement.",
        "alignment_status": "MATCHED",
        "entities": ["Public institution"],
        "quantities": [],
    }]
    script = {
        "fact_ledger": fact_ledger,
        "parity_review": {"decision": "APPROVED", "reviewer": "editor",
                          "reviewed_at": "2026-12-14T20:00:00Z"},
        "languages": {
            "en": {"language": "en", "headline": "Institution issues statement",
                   "narration": "A public institution issued a statement, according to the cited report.",
                   "source_ids": ["source-1"], "fact_coverage": coverage},
            "bn": {"language": "bn", "headline": "প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে",
                   "narration": "প্রতিবেদন অনুযায়ী, একটি সরকারি প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে।",
                   "source_ids": ["source-1"], "fact_coverage": coverage},
        },
        "human_review_required": True, "publication_status": "NOT_PUBLISHED",
    }
    draft_id = save_ai_script_draft(db, "brief-1", "writer", {}, script)
    review_ai_script_draft(db, draft_id, "APPROVED_FOR_PRODUCTION", "editor", "Approved")
    return db, draft_id, decision_id


def test_pipeline_generates_bilingual_visual_audio_video_and_qc_previews(tmp_path):
    db, draft_id, decision_id = setup_approved_draft()

    def fake_assembler(**kwargs):
        Path(kwargs["output_path"]).write_bytes(b"test-mp4")
        return {"path": str(kwargs["output_path"]), "format": "mp4",
                "publication_status": "NOT_PUBLISHED"}

    def fake_qc(**kwargs):
        return {"status": "PASS", "release_status": "BLOCKED_OWNER_APPROVAL",
                "publication_status": "NOT_PUBLISHED", "defects": []}

    result = prepare_production_preview(
        db, draft_id, tmp_path, voice_map={"en": "Siddhant", "bn": "Jahnavi"},
        tts_engine=FakeEngine(), video_assembler=fake_assembler, qc_inspector=fake_qc,
    )
    assert result["status"] == "PREVIEW_READY"
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["editorial_decision_id"] == decision_id
    assert set(result["assets"]["visuals"]) == {"en", "bn"}
    assert set(result["assets"]["audio"]) == {"en", "bn"}
    assert set(result["assets"]["captions"]) == {"en", "bn"}
    assert set(result["assets"]["videos"]) == {"en", "bn"}
    assert set(result["quality_control"]) == {"en", "bn"}
    for item in result["assets"]["audio"].values():
        assert sf.info(item["path"]).samplerate == 24000
    for item in result["assets"]["visuals"].values():
        assert item["path"].endswith(".svg")
    for item in result["assets"]["captions"].values():
        assert Path(item["path"]).read_text(encoding="utf-8").strip()
    for item in result["assets"]["videos"].values():
        assert Path(item["path"]).read_bytes() == b"test-mp4"


def test_pipeline_blocks_unapproved_draft(tmp_path):
    db, draft_id, _ = setup_approved_draft()
    db.execute("UPDATE ai_script_drafts SET status='DRAFT_REVIEW_REQUIRED' WHERE draft_id=?", (draft_id,))
    db.commit()
    try:
        prepare_production_preview(db, draft_id, tmp_path, tts_engine=FakeEngine())
        assert False, "unapproved draft must be rejected"
    except ValueError as exc:
        assert "APPROVED_FOR_PRODUCTION" in str(exc)


def test_pipeline_never_marks_preview_as_published(tmp_path):
    db, draft_id, _ = setup_approved_draft()
    result = prepare_production_preview(db, draft_id, tmp_path, tts_engine=FakeEngine())
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["human_review_required"] is True
    assert result["owner_approval_required"] is True



def test_pipeline_blocks_missing_day08_parity_signoff(tmp_path):
    db, draft_id, _ = setup_approved_draft()
    row = db.execute("SELECT script_json FROM ai_script_drafts WHERE draft_id=?", (draft_id,)).fetchone()
    script = json.loads(row["script_json"])
    script.pop("parity_review")
    db.execute("UPDATE ai_script_drafts SET script_json=? WHERE draft_id=?",
               (json.dumps(script, ensure_ascii=False), draft_id))
    db.commit()
    try:
        prepare_production_preview(db, draft_id, tmp_path, tts_engine=FakeEngine())
        assert False, "production must be blocked without Day 8 parity signoff"
    except ValueError as exc:
        assert "parity review must be APPROVED" in str(exc)


def test_pipeline_connects_audio_visual_video_and_qc_in_one_run(tmp_path):
    db, draft_id, _ = setup_approved_draft()
    assembled = []
    inspected = []

    def fake_assembler(**kwargs):
        target = str(kwargs["output_path"])
        Path(target).write_bytes(b"test-mp4")
        assembled.append(kwargs)
        return {"path": target, "format": "mp4", "publication_status": "NOT_PUBLISHED"}

    def fake_qc(**kwargs):
        inspected.append(kwargs)
        return {"status": "PASS", "release_status": "BLOCKED_OWNER_APPROVAL",
                "publication_status": "NOT_PUBLISHED", "defects": []}

    result = prepare_production_preview(
        db, draft_id, tmp_path, tts_engine=FakeEngine(),
        video_assembler=fake_assembler, qc_inspector=fake_qc,
    )

    assert set(result["assets"]["videos"]) == {"en", "bn"}
    assert set(result["quality_control"]) == {"en", "bn"}
    assert len(assembled) == 2
    assert len(inspected) == 2
    assert all(item["status"] == "PASS" for item in result["quality_control"].values())
    assert result["publication_status"] == "NOT_PUBLISHED"
