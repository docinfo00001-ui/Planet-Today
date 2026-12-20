import json
from pathlib import Path
import scripts.verify_maya_runtime as verifier


def ready_runtime(memory=12.0):
    return {
        "maya_module_available": True,
        "torch_available": True,
        "soundfile_available": True,
        "ffmpeg_available": True,
        "ffmpeg_path": "/usr/bin/ffmpeg",
        "cuda_available": True,
        "gpu_memory_gib": memory,
        "gpu_name": "Test NVIDIA GPU",
        "cuda_runtime_version": "12.8",
    }


def test_runtime_preflight_reports_missing_maya_module(monkeypatch, capsys):
    monkeypatch.setattr(verifier, "inspect_runtime", lambda: {
        "maya_module_available": False,
        "torch_available": True,
        "cuda_available": False,
        "gpu_memory_gib": None,
        "gpu_name": None,
        "cuda_runtime_version": None,
        "blocker": "maya3 module is not installed",
    })

    result = verifier.main([])

    assert result == 2
    report = json.loads(capsys.readouterr().out)
    assert report["ready"] is False
    assert report["blocker"] == "maya3 module is not installed"


def test_runtime_preflight_blocks_when_pytorch_is_missing(monkeypatch, capsys):
    monkeypatch.setattr(verifier, "inspect_runtime", lambda: {
        "maya_module_available": True,
        "torch_available": False,
        "cuda_available": False,
        "gpu_memory_gib": None,
        "gpu_name": None,
        "cuda_runtime_version": None,
        "blocker": "PyTorch runtime unavailable",
    })

    result = verifier.main([])

    assert result == 2
    report = json.loads(capsys.readouterr().out)
    assert report["ready"] is False
    assert report["blocker"] == "PyTorch runtime unavailable"


def test_runtime_preflight_runs_bilingual_inference_and_writes_valid_wavs(tmp_path, monkeypatch, capsys):
    import numpy as np
    import soundfile as sf

    class FakeEngine:
        def generate(self, text, *, lang, voice, normalize):
            assert text.strip()
            assert lang in {"en", "bn"}
            assert voice
            assert normalize is True
            return np.tile(np.array([0.1, -0.1], dtype="float32"), 12000)

    monkeypatch.setattr(verifier, "inspect_runtime", lambda: ready_runtime())

    result = verifier.main(
        ["--run-inference", "--output-dir", str(tmp_path)],
        engine_factory=FakeEngine,
    )

    assert result == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ready"] is True
    assert set(report["samples"]) == {"en", "bn"}
    assert report["gpu_memory_gib"] == 12.0
    for language, item in report["samples"].items():
        assert Path(item["path"]).is_file()
        assert sf.info(item["path"]).samplerate == 24000
        assert item["language"] == language


def test_runtime_preflight_refuses_inference_without_cuda(monkeypatch, capsys):
    runtime = ready_runtime()
    runtime["cuda_available"] = False
    monkeypatch.setattr(verifier, "inspect_runtime", lambda: runtime)

    def forbidden_load():
        raise AssertionError("model must not load without CUDA")

    result = verifier.main(["--run-inference"], engine_factory=forbidden_load)

    assert result == 2
    report = json.loads(capsys.readouterr().out)
    assert report["ready"] is False
    assert "CUDA" in report["blocker"]


def test_runtime_preflight_does_not_load_large_model_without_inference(tmp_path, monkeypatch, capsys):
    runtime = ready_runtime()
    runtime["cuda_available"] = False
    monkeypatch.setattr(verifier, "inspect_runtime", lambda: runtime)

    def forbidden_load():
        raise AssertionError("model must not load for a dependency-only check")

    result = verifier.main([], engine_factory=forbidden_load)

    assert result == 0
    report = json.loads(capsys.readouterr().out)
    assert report["dependencies_ready"] is True
    assert report["ready"] is False
    assert report["model_loaded"] is False
    assert report["cuda_available"] is False


def test_runtime_preflight_rejects_gpu_below_eight_gib(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(verifier, "inspect_runtime", lambda: ready_runtime(memory=7.9))
    result = verifier.main(["--run-inference"], engine_factory=lambda: object())
    assert result == 2
    report = json.loads(capsys.readouterr().out)
    assert report["ready"] is False
    assert "8 GiB" in report["blocker"]
