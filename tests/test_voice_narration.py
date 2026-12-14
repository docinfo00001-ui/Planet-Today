import struct
import pytest
from planet_today.voice_narration import generate_narration


def fake_espeak(tmp_path):
    executable = tmp_path / "fake-espeak"
    executable.write_text("""#!/usr/bin/env python3
import sys, wave
args=sys.argv
out=args[args.index('-w')+1]
with wave.open(out, 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
    w.writeframes(b'\\x00\\x00' * 2205)
""")
    executable.chmod(0o755)
    return str(executable)


def test_generates_real_wav_container_for_approved_english_script(tmp_path):
    result = generate_narration(text="Hello world", language="en", output_path=tmp_path / "en.wav",
        script_id="script-1", approved=True, engine=fake_espeak(tmp_path))
    data = (tmp_path / "en.wav").read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WAVE"
    assert result["format"] == "wav" and result["bytes"] > 44


def test_requires_approval_and_supported_language(tmp_path):
    with pytest.raises(ValueError, match="approved"):
        generate_narration(text="Hello", language="en", output_path=tmp_path / "x.wav", script_id="s1")
    with pytest.raises(ValueError, match="language"):
        generate_narration(text="Hello", language="fr", output_path=tmp_path / "x.wav",
            script_id="s1", approved=True, engine=fake_espeak(tmp_path))


def test_reports_missing_engine(tmp_path):
    with pytest.raises(RuntimeError, match="executable not found"):
        generate_narration(text="Hello", language="en", output_path=tmp_path / "x.wav",
            script_id="s1", approved=True, engine="/missing/espeak")
