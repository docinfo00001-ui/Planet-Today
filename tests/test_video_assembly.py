from pathlib import Path
import pytest
from planet_today.video_assembly import assemble_video


def test_video_assembly_requires_editorial_approval(tmp_path):
    with pytest.raises(ValueError, match="editorial-approved"):
        assemble_video(image_path=tmp_path / "i.png", audio_path=tmp_path / "a.wav",
                       output_path=tmp_path / "out.mp4")


def test_video_assembly_rejects_missing_media_even_if_approved(tmp_path):
    with pytest.raises(ValueError, match="visual asset"):
        assemble_video(image_path=tmp_path / "missing.png", audio_path=tmp_path / "a.wav",
                       output_path=tmp_path / "out.mp4", editorial_approved=True)


def test_video_assembly_fails_clearly_without_ffmpeg(tmp_path, monkeypatch):
    image, audio = tmp_path / "i.png", tmp_path / "a.wav"
    image.write_bytes(b"image")
    audio.write_bytes(b"audio")
    monkeypatch.setattr("planet_today.video_assembly.shutil.which", lambda _: None)
    with pytest.raises(RuntimeError, match="FFmpeg is not installed"):
        assemble_video(image_path=image, audio_path=audio, output_path=tmp_path / "out.mp4",
                       editorial_approved=True)
