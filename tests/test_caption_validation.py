from planet_today.captions import generate_srt_captions, validate_srt_captions


def test_generated_srt_has_valid_ordered_timeline_and_script_parity(tmp_path):
    text = "First sentence. Second sentence."
    path = tmp_path / "captions.srt"
    generate_srt_captions(text, 4.0, "en", path, max_words=3)

    result = validate_srt_captions(path, text, 4.0)

    assert result["valid"] is True
    assert result["cue_count"] == 2
    assert result["errors"] == []


def test_caption_validator_rejects_overlapping_or_out_of_bounds_cues(tmp_path):
    path = tmp_path / "captions.srt"
    path.write_text(
        "1\n00:00:00,000 --> 00:00:03,000\nFirst sentence.\n\n"
        "2\n00:00:02,000 --> 00:00:05,000\nSecond sentence.\n",
        encoding="utf-8",
    )

    result = validate_srt_captions(path, "First sentence. Second sentence.", 4.0)

    assert result["valid"] is False
    assert any("overlap" in error for error in result["errors"])
    assert any("exceeds media duration" in error for error in result["errors"])


def test_caption_validator_rejects_script_text_mismatch(tmp_path):
    path = tmp_path / "captions.srt"
    path.write_text("1\n00:00:00,000 --> 00:00:04,000\nDifferent words.\n", encoding="utf-8")

    result = validate_srt_captions(path, "Expected narration.", 4.0)

    assert result["valid"] is False
    assert "caption text does not match approved narration" in result["errors"]
