from planet_today.captions import generate_srt_captions, validate_srt_captions
import pytest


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


@pytest.mark.parametrize("duration", [float("nan"), float("inf"), float("-inf"), 0.0, -1.0])
def test_caption_generation_rejects_non_finite_or_non_positive_duration(tmp_path, duration):
    with pytest.raises(ValueError, match="finite positive"):
        generate_srt_captions(
            "A valid caption.", duration, "en", tmp_path / "invalid.srt"
        )


@pytest.mark.parametrize("duration", [float("nan"), float("inf"), float("-inf"), 0.0, -1.0])
def test_caption_validation_rejects_non_finite_or_non_positive_media_duration(tmp_path, duration):
    path = tmp_path / "captions.srt"
    path.write_text("1\n00:00:00,000 --> 00:00:04,000\nA valid caption.\n", encoding="utf-8")

    result = validate_srt_captions(path, "A valid caption.", duration)

    assert result["valid"] is False
    assert any("finite positive" in error for error in result["errors"])



def test_caption_generation_rejects_duration_too_short_for_distinct_millisecond_cues(tmp_path):
    path = tmp_path / "too-short.srt"

    with pytest.raises(ValueError, match="too short to represent"):
        generate_srt_captions(
            "First sentence. Second sentence.", 0.001, "en", path, max_words=3
        )

    assert not path.exists()


def test_caption_generation_allocates_at_least_one_millisecond_to_each_cue(tmp_path):
    text = ("word " * 99) + "word. Tiny."
    path = tmp_path / "minimum-cue-duration.srt"

    generate_srt_captions(text, 0.003, "en", path, max_words=100)
    result = validate_srt_captions(path, text, 0.003)

    assert result["valid"] is True
    assert result["cue_count"] == 2

def test_caption_generation_rejects_finite_duration_that_overflows_millisecond_conversion(tmp_path):
    path = tmp_path / "overflow-duration.srt"

    with pytest.raises(ValueError, match="duration is too large"):
        generate_srt_captions(
            "A valid caption.", 1e308, "en", path
        )

    assert not path.exists()
