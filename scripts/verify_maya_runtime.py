"""Safe Maya 2 Native runtime preflight; model loading/inference is opt-in."""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Callable

PROJECT_SRC = Path(__file__).resolve().parents[1] / "src"
if str(PROJECT_SRC) not in sys.path:
    sys.path.insert(0, str(PROJECT_SRC))

from planet_today.maya_tts import _load_default_engine, generate_maya_preview
from planet_today.voice_profiles import resolve_voice_map


def inspect_runtime() -> dict:
    """Inspect optional runtime dependencies without downloading/loading the model."""
    try:
        importlib.import_module("maya3")
        maya_available = True
        blocker = None
    except Exception as exc:
        maya_available = False
        blocker = f"{type(exc).__name__}: {exc}"

    try:
        torch = importlib.import_module("torch")
        torch_available = True
        cuda_available = bool(torch.cuda.is_available())
        gpu_name = None
        gpu_memory_gib = None
        if cuda_available:
            properties = torch.cuda.get_device_properties(0)
            gpu_name = properties.name
            gpu_memory_gib = round(properties.total_memory / (1024 ** 3), 2)
    except Exception as exc:
        torch_available = False
        cuda_available = False
        gpu_name = None
        gpu_memory_gib = None
        if blocker is None:
            blocker = f"PyTorch runtime unavailable: {type(exc).__name__}: {exc}"

    return {
        "maya_module_available": maya_available,
        "torch_available": torch_available,
        "cuda_available": cuda_available,
        "gpu_name": gpu_name,
        "gpu_memory_gib": gpu_memory_gib,
        "blocker": blocker,
    }


def main(argv: list[str] | None = None, *, engine_factory: Callable | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check Maya runtime dependencies; load the large model only with --run-inference."
    )
    parser.add_argument(
        "--run-inference",
        action="store_true",
        help="Load Maya 2 Native and generate short English/Bangla WAV verification samples.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/tmp/planet-today-maya-preflight"),
        help="Directory for disposable inference samples.",
    )
    args = parser.parse_args(argv)

    runtime = inspect_runtime()
    dependencies_ready = bool(runtime["maya_module_available"] and runtime["torch_available"])
    gpu_memory_gib = runtime.get("gpu_memory_gib")
    inference_ready = bool(dependencies_ready and runtime["cuda_available"] and (gpu_memory_gib is None or gpu_memory_gib >= 10.0))
    report = {
        **runtime,
        "dependencies_ready": dependencies_ready,
        "ready": inference_ready,
        "model_loaded": False,
        "voice_map": resolve_voice_map(),
        "samples": {},
    }
    if not dependencies_ready:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    if not args.run_inference:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if not inference_ready:
        if runtime["cuda_available"] and gpu_memory_gib is not None and gpu_memory_gib < 10.0:
            report["blocker"] = f"GPU has {gpu_memory_gib} GiB; at least 10 GiB is recommended for Maya single-seat inference."
        else:
            report["blocker"] = report.get("blocker") or "CUDA GPU is unavailable; Maya inference requires a supported NVIDIA CUDA runtime."
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    try:
        engine = engine_factory() if engine_factory else _load_default_engine()
        report["model_loaded"] = True
        args.output_dir.mkdir(parents=True, exist_ok=True)
        samples = {
            "en": "Planet Today voice runtime verification.",
            "bn": "এটি প্ল্যানেট টুডে কণ্ঠস্বর পরীক্ষার নমুনা।",
        }
        for language, sample_text in samples.items():
            voice = report["voice_map"][language]
            result = generate_maya_preview(
                text=sample_text,
                language=language,
                voice=voice,
                output_path=args.output_dir / f"maya-preflight-{language}.wav",
                script_editorially_approved=True,
                engine=engine,
            )
            report["samples"][language] = result
        report["ready"] = set(report["samples"]) == {"en", "bn"}
    except Exception as exc:
        report["ready"] = False
        report["blocker"] = f"{type(exc).__name__}: {exc}"

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
