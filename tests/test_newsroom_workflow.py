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
    coverage_bn = [{"fact_id": "f1", "excerpt": "একটি সংস্থা বিবৃতি প্রকাশ করেছে।",
                    "alignment_status": "MATCHED", "entities": ["public body"], "quantities": []}]
    script = {
        "languages": {
            "en": {"language": "en", "headline": "Public body issues statement",
                   "narration": "A public body issued a statement.", "source_ids": ["source-1"],
                   "fact_coverage": coverage},
            "bn": {"language": "bn", "headline": "বিবৃতি প্রকাশ",
                   "narration": "একটি সংস্থা বিবৃতি প্রকাশ করেছে।", "source_ids": ["source-1"],
                   "fact_coverage": coverage_bn},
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


def test_single_workflow_builds_and_qc_checks_both_mp4s_with_test_tts(tmp_path):
    import shutil
    import pytest

    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg/ffprobe are installed in CI; skip on runtimes without media tools")

    class TestEngine:
        def generate(self, text, *, lang, voice, normalize):
            assert text.strip() and lang in {"en", "bn"} and voice and normalize
            return [0.1, -0.1] * 12000

    db, draft_id = _approved_draft()
    result = run_approved_newsroom_workflow(
        db, draft_id, tmp_path, tts_engine=TestEngine(), ffmpeg=ffmpeg, ffprobe=ffprobe
    )
    assert result["status"] == "REVIEW_REQUIRED"
    assert set(result["videos"]) == {"en", "bn"}
    assert set(result["quality_control"]) == {"en", "bn"}
    for language in ("en", "bn"):
        assert result["quality_control"][language]["status"] == "PASS"
        assert result["videos"][language]["scene_count"] == 2
        assert result["videos"][language]["scene_timing_method"] == "proportional_estimate"
        assert result["quality_control"][language]["metadata"]["video_codec"] == "h264"
        assert result["quality_control"][language]["metadata"]["audio_codec"] == "aac"
        assert result["quality_control"][language]["metadata"]["subtitle_codec"] == "mov_text"
        assert result["quality_control"][language]["metadata"]["subtitle_language"] == ("eng" if language == "en" else "ben")
        assert result["quality_control"][language]["metadata"]["width"] == 1280
        assert result["quality_control"][language]["metadata"]["height"] == 720
        assert result["quality_control"][language]["metadata"]["forced_alignment_verified"] is False
        assert result["quality_control"][language]["metadata"]["caption_sync_review_required"] is True
        assert result["quality_control"][language]["release_status"] == "BLOCKED_OWNER_APPROVAL"
    assert result["publication_status"] == "NOT_PUBLISHED"
    import hashlib
    manifest_path = tmp_path / f"{draft_id}-review-manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["status"] == "REVIEW_REQUIRED"
    assert manifest["publication_status"] == "NOT_PUBLISHED"
    assert manifest["owner_approval_required"] is True
    for language in ("en", "bn"):
        video_path = result["videos"][language]["path"]
        expected_hash = hashlib.sha256(open(video_path, "rb").read()).hexdigest()
        assert manifest["artifacts"][language]["video"]["sha256"] == expected_hash
        assert manifest["artifacts"][language]["captions"]["sha256"]


def test_single_workflow_fails_closed_on_unexpected_language_exception(tmp_path, monkeypatch):
    import shutil
    import pytest
    import planet_today.newsroom_workflow as workflow

    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg/ffprobe are installed in CI; skip on runtimes without media tools")

    class TestEngine:
        def generate(self, text, *, lang, voice, normalize):
            return [0.1, -0.1] * 12000

    real_assemble = workflow.assemble_video

    def fail_bangla(**kwargs):
        if kwargs["language"] == "bn":
            raise KeyError("unexpected encoder metadata failure")
        return real_assemble(**kwargs)

    monkeypatch.setattr(workflow, "assemble_video", fail_bangla)
    db, draft_id = _approved_draft()
    result = workflow.run_approved_newsroom_workflow(
        db, draft_id, tmp_path, tts_engine=TestEngine(), ffmpeg=ffmpeg, ffprobe=ffprobe
    )
    assert result["status"] == "BLOCKED_MEDIA"
    assert "en" in result["videos"]
    assert "bn" in result["blockers"]
    assert "KeyError" in result["blockers"]["bn"]
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["owner_approval_required"] is True


def test_single_workflow_converts_unexpected_tts_engine_error_into_language_blocker(tmp_path):
    class PartialEngine:
        def generate(self, text, *, lang, voice, normalize):
            if lang == "bn":
                raise KeyError("voice configuration missing")
            return [0.1, -0.1] * 12000

    db, draft_id = _approved_draft()
    result = run_approved_newsroom_workflow(
        db, draft_id, tmp_path, tts_engine=PartialEngine()
    )

    assert result["status"] == "BLOCKED_AUDIO"
    assert "bn" in result["blockers"]
    assert "KeyError" in result["blockers"]["bn"]
    assert "en" in result["preview"]["assets"]["audio"]
    assert result["publication_status"] == "NOT_PUBLISHED"
