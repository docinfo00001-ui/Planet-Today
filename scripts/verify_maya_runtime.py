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
    except Exception as exc:
        torch_available = False
        cuda_available = False
        if blocker is None:
            blocker = f"PyTorch runtime unavailable: {type(exc).__name__}: {exc}"

    return {
        "maya_module_available": maya_available,
        "torch_available": torch_available,
        "cuda_available": cuda_available,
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
    inference_ready = bool(dependencies_ready and runtime["cuda_available"])
    report = {
        **runtime,
        "dependencies_ready": dependencies_ready,
        "ready": inference_ready,
        "model_loaded": False,
        "samples": {},
    }
    if not dependencies_ready:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    if not args.run_inference:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if not inference_ready:
        report["blocker"] = report.get("blocker") or "CUDA GPU is unavailable; Maya inference requires a supported NVIDIA CUDA runtime."
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    try:
        engine = engine_factory() if engine_factory else _load_default_engine()
        report["model_loaded"] = True
        args.output_dir.mkdir(parents=True, exist_ok=True)
        samples = {
            "en": ("Planet Today voice runtime verification.", "Siddhant"),
            "bn": ("এটি প্ল্যানেট টুডে কণ্ঠস্বর পরীক্ষার নমুনা।", "Jahnavi"),
        }
        for language, (sample_text, voice) in samples.items():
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
