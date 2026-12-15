import json
import math
import shutil
import subprocess
import wave

import pytest

from planet_today.video_assembly import assemble_video


def _write_test_inputs(tmp_path):
    image = tmp_path / "scene.ppm"
    image.write_bytes(b"P6\n64 64\n255\n" + bytes([24, 48, 72]) * (64 * 64))

    audio = tmp_path / "narration.wav"
    with wave.open(str(audio), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(b"\x00\x00" * 24000)

    captions = tmp_path / "captions.srt"
    captions.write_text(
        "1\n00:00:00,000 --> 00:00:01,000\nPlanet Today test narration.\n",
        encoding="utf-8",
    )
    return image, audio, captions


@pytest.mark.parametrize(("language", "expected_tag"), [("en", "eng"), ("bn", "ben")])
def test_video_assembly_produces_probeable_review_mp4_with_language_metadata(tmp_path, language, expected_tag):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg and FFprobe are required for the media integration test")

    image, audio, captions = _write_test_inputs(tmp_path)
    output = tmp_path / "review.mp4"

    result = assemble_video(
        image_path=image,
        audio_path=audio,
        captions_path=captions,
        output_path=output,
        language=language,
        editorial_approved=True,
    )

    assert output.is_file() and output.stat().st_size > 0
    assert result["publication_status"] == "NOT_PUBLISHED"
    probe = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,codec_name:stream_tags=language",
            "-of", "json", str(output),
        ],
        capture_output=True, text=True, check=True,
    )
    metadata = json.loads(probe.stdout)
    stream_types = {stream["codec_type"] for stream in metadata["streams"]}
    assert {"video", "audio", "subtitle"} <= stream_types
    subtitle = next(stream for stream in metadata["streams"] if stream["codec_type"] == "subtitle")
    assert subtitle["codec_name"] == "mov_text"
    assert subtitle.get("tags", {}).get("language") == expected_tag
    assert 0.8 <= float(metadata["format"]["duration"]) <= 1.5


def test_video_assembly_refuses_unapproved_story_package(tmp_path):
    image, audio, captions = _write_test_inputs(tmp_path)
    with pytest.raises(ValueError, match="editorial-approved"):
        assemble_video(
            image_path=image, audio_path=audio, captions_path=captions,
            output_path=tmp_path / "blocked.mp4", language="en",
        )

@pytest.mark.parametrize("duration", [math.nan, math.inf, -math.inf, 0.0, -1.0, True])
def test_multi_scene_video_rejects_non_finite_or_non_positive_scene_durations(tmp_path, duration):
    image, audio, captions = _write_test_inputs(tmp_path)
    second_image = tmp_path / "scene-two.ppm"
    shutil.copyfile(image, second_image)

    with pytest.raises(ValueError, match="positive finite duration"):
        assemble_video(
            image_path=image,
            audio_path=audio,
            captions_path=captions,
            output_path=tmp_path / "invalid-scenes.mp4",
            language="en",
            editorial_approved=True,
            scene_images=[image, second_image],
            scene_durations=[duration, 1.0],
        )
    assert not (tmp_path / "invalid-scenes.mp4").exists()

