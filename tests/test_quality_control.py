from planet_today.quality_control import inspect_media_package


def test_qc_fails_when_owner_has_not_approved(tmp_path):
    video = tmp_path / "preview.mp4"
    video.write_bytes(b"video")
    result = inspect_media_package(video_path=video, language="bn", script_text="সংবাদ",
                                   source_ids=["src-1"], captions_language="bn")
    assert result["status"] == "FAIL"
    assert "owner approval is required before publication" in result["defects"]
    assert result["publication_status"] == "NOT_PUBLISHED"


def test_qc_passes_structural_checks_only_after_owner_approval(tmp_path):
    video = tmp_path / "preview.mp4"
    video.write_bytes(b"video")
    result = inspect_media_package(video_path=video, language="en", script_text="News",
                                   source_ids=["src-1"], captions_language="en",
                                   owner_approved=True)
    assert result["status"] == "PASS"


def test_qc_rejects_caption_language_mismatch(tmp_path):
    video = tmp_path / "preview.mp4"
    video.write_bytes(b"video")
    result = inspect_media_package(video_path=video, language="bn", script_text="সংবাদ",
                                   source_ids=["src-1"], captions_language="en",
                                   owner_approved=True)
    assert "caption language must match video language" in result["defects"]
