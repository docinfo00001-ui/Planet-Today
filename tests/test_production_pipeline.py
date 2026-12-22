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
        return [0.05] * 24000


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
        "excerpt": "A public institution issued a statement",
        "alignment_status": "MATCHED",
        "entities": ["Public institution"],
        "quantities": [],
    }]
    coverage_bn = [{
        "fact_id": "fact-1",
        "excerpt": "একটি সরকারি প্রতিষ্ঠান বিবৃতি প্রকাশ করেছে।",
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
                   "source_ids": ["source-1"], "fact_coverage": coverage_bn},
        },
        "human_review_required": True, "publication_status": "NOT_PUBLISHED",
    }
    draft_id = save_ai_script_draft(db, "brief-1", "writer", {}, script)
    review_ai_script_draft(db, draft_id, "APPROVED_FOR_PRODUCTION", "editor", "Approved")
    return db, draft_id, decision_id


def test_pipeline_generates_bilingual_visual_and_audio_previews(tmp_path):
    db, draft_id, decision_id = setup_approved_draft()
    result = prepare_production_preview(
        db, draft_id, tmp_path, voice_map={"en": "Siddhant", "bn": "Jahnavi"},
        tts_engine=FakeEngine(),
    )
    assert result["status"] == "PREVIEW_READY"
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["editorial_decision_id"] == decision_id
    assert set(result["assets"]["visuals"]) == {"en", "bn"}
    assert set(result["assets"]["audio"]) == {"en", "bn"}
    for item in result["assets"]["audio"].values():
        assert sf.info(item["path"]).samplerate == 24000
    for item in result["assets"]["visuals"].values():
        assert item["path"].endswith(".svg")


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


def test_pipeline_creates_source_traced_fact_scene_cards_for_both_languages(tmp_path):
    db, draft_id, _ = setup_approved_draft()
    result = prepare_production_preview(db, draft_id, tmp_path, tts_engine=FakeEngine())

    for language in ("en", "bn"):
        visual = result["assets"]["visuals"][language]
        assert len(visual["scene_cards"]) == 1
        scene = visual["scene_cards"][0]
        assert scene["scene_type"] == "fact_card"
        assert scene["source_ids"] == ["source-1"]
        import hashlib
        assert scene["asset_sha256"] == hashlib.sha256(Path(scene["path"]).read_bytes()).hexdigest()
        assert Path(scene["path"]).is_file()


def test_pipeline_binds_each_audio_artifact_to_exact_approved_script_version(tmp_path):
    import hashlib

    db, draft_id, _ = setup_approved_draft()
    script_json = db.execute(
        "SELECT script_json FROM ai_script_drafts WHERE draft_id=?", (draft_id,)
    ).fetchone()["script_json"]
    expected_hash = hashlib.sha256(script_json.encode("utf-8")).hexdigest()

    result = prepare_production_preview(db, draft_id, tmp_path, tts_engine=FakeEngine())

    for language in ("en", "bn"):
        audio = result["assets"]["audio"][language]
        assert audio["script_draft_id"] == draft_id
        assert audio["script_sha256"] == expected_hash
        assert audio["audio_sha256"] == hashlib.sha256(Path(audio["path"]).read_bytes()).hexdigest()
        assert audio["editorial_decision_id"] == result["editorial_decision_id"]


def test_pipeline_uses_verified_colab_wavs_when_import_directory_is_configured(tmp_path, monkeypatch):
    import hashlib
    import numpy as np

    db, draft_id, _ = setup_approved_draft()
    script_row = db.execute(
        "SELECT script_json FROM ai_script_drafts WHERE draft_id=?", (draft_id,)
    ).fetchone()
    script = json.loads(script_row["script_json"])
    import_dir = tmp_path / "tts-imports"
    import_dir.mkdir()
    outputs = {}
    for language in ("en", "bn"):
        wav_path = import_dir / f"{language}.wav"
        sf.write(wav_path, np.full(2400, 0.05, dtype="float32"), 24000, subtype="PCM_16")
        narration = script["languages"][language]["narration"]
        outputs[language] = {
            "file": f"{language}.wav",
            "voice": "Siddhant",
            "script_sha256": hashlib.sha256(narration.encode("utf-8")).hexdigest(),
            "audio_sha256": hashlib.sha256(wav_path.read_bytes()).hexdigest(),
            "duration_seconds": 0.1,
        }
    (import_dir / "manifest.json").write_text(json.dumps({
        "story_id": draft_id,
        "sample_rate_hz": 24000,
        "channels": 1,
        "review_status": "AWAITING_OWNER_LISTENING_REVIEW",
        "publication_status": "NOT_PUBLISHED",
        "human_review_required": True,
        "outputs": outputs,
    }), encoding="utf-8")
    monkeypatch.setenv("PLANET_TODAY_TTS_IMPORT_DIR", str(import_dir))

    class NeverGenerate:
        def generate(self, *args, **kwargs):
            raise AssertionError("verified Colab WAVs should be used instead of local inference")

    result = prepare_production_preview(db, draft_id, tmp_path / "preview", tts_engine=NeverGenerate())

    assert result["status"] == "PREVIEW_READY"
    assert result["assets"]["audio"]["en"]["provider"] == "Maya 2 Native (free Colab)"
    assert result["assets"]["audio"]["bn"]["provider"] == "Maya 2 Native (free Colab)"
    assert Path(result["assets"]["audio"]["en"]["path"]).parent == tmp_path / "preview"
    assert Path(result["assets"]["audio"]["bn"]["path"]).parent == tmp_path / "preview"
