"""Safe Maya 2 Native runtime preflight; inference/download is explicitly opt-in."""
from __future__ import annotations

import argparse
import importlib
import json
import shutil
import sys
from pathlib import Path
from typing import Callable

PROJECT_SRC = Path(__file__).resolve().parents[1] / "src"
if str(PROJECT_SRC) not in sys.path:
    sys.path.insert(0, str(PROJECT_SRC))

from planet_today.maya_tts import _load_default_engine, generate_maya_preview
from planet_today.voice_profiles import resolve_voice_map

MIN_GPU_MEMORY_GIB = 10.0
RECOMMENDED_GPU_MEMORY_GIB = 12.0


def inspect_runtime() -> dict:
    """Inspect dependencies, CUDA and VRAM without loading weights or running inference."""
    try:
        importlib.import_module("maya3")
        maya_available = True
        blocker = None
    except Exception as exc:
        maya_available = False
        blocker = f"{type(exc).__name__}: {exc}"

    torch = None
    try:
        torch = importlib.import_module("torch")
        torch_available = True
        cuda_available = bool(torch.cuda.is_available())
    except Exception as exc:
        torch_available = False
        cuda_available = False
        if blocker is None:
            blocker = f"PyTorch runtime unavailable: {type(exc).__name__}: {exc}"

    try:
        importlib.import_module("soundfile")
        soundfile_available = True
    except Exception as exc:
        soundfile_available = False
        if blocker is None:
            blocker = f"soundfile runtime unavailable: {type(exc).__name__}: {exc}"
    ffmpeg_path = shutil.which("ffmpeg")
    ffmpeg_available = bool(ffmpeg_path)

    gpu_name = None
    gpu_memory_gib = None
    cuda_runtime_version = getattr(torch, "version", None) and getattr(torch.version, "cuda", None)
    if torch_available and cuda_available:
        try:
            properties = torch.cuda.get_device_properties(0)
            gpu_name = properties.name
            gpu_memory_gib = round(properties.total_memory / (1024 ** 3), 2)
        except Exception as exc:
            cuda_available = False
            if blocker is None:
                blocker = f"CUDA device inspection failed: {type(exc).__name__}: {exc}"

    return {
        "maya_module_available": maya_available,
        "torch_available": torch_available,
        "soundfile_available": soundfile_available,
        "ffmpeg_available": ffmpeg_available,
        "ffmpeg_path": ffmpeg_path,
        "cuda_available": cuda_available,
        "cuda_runtime_version": cuda_runtime_version,
        "gpu_name": gpu_name,
        "gpu_memory_gib": gpu_memory_gib,
        "blocker": blocker,
    }


def main(argv: list[str] | None = None, *, engine_factory: Callable | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check Maya dependencies safely; download/load weights only with --run-inference."
    )
    parser.add_argument(
        "--run-inference",
        action="store_true",
        help="Download/load Maya 2 Native if needed and generate newsroom English/Bangla WAV samples.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/tmp/planet-today-maya-preflight"),
        help="Directory for disposable inference samples.",
    )
    args = parser.parse_args(argv)

    runtime = inspect_runtime()
    dependencies_ready = bool(
        runtime["maya_module_available"]
        and runtime["torch_available"]
        and runtime.get("soundfile_available", False)
    )
    gpu_memory = runtime.get("gpu_memory_gib")
    gpu_memory_ready = isinstance(gpu_memory, (int, float)) and gpu_memory >= MIN_GPU_MEMORY_GIB
    inference_ready = bool(dependencies_ready and runtime["cuda_available"] and gpu_memory_ready)
    warnings = []
    if runtime["cuda_available"] and gpu_memory_ready and gpu_memory < RECOMMENDED_GPU_MEMORY_GIB:
        warnings.append(
            f"GPU has {gpu_memory} GiB; 12 GiB or more is recommended for additional runtime headroom."
        )
    report = {
        **runtime,
        "dependencies_ready": dependencies_ready,
        "gpu_memory_minimum_gib": MIN_GPU_MEMORY_GIB,
        "gpu_memory_recommended_gib": RECOMMENDED_GPU_MEMORY_GIB,
        "ready": inference_ready,
        "full_media_pipeline_ready": bool(inference_ready and runtime.get("ffmpeg_available", False)),
        "model_loaded": False,
        "voice_map": {},
        "warnings": warnings,
        "samples": {},
    }
    if not dependencies_ready:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    try:
        voice_map = resolve_voice_map()
        report["voice_map"] = voice_map
    except ValueError as exc:
        report["blocker"] = str(exc)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    if not args.run_inference:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    if not inference_ready:
        report["blocker"] = report.get("blocker") or (
            "Maya 2 Native inference requires CUDA 12.8 and an NVIDIA GPU with at least 10 GiB VRAM."
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 2

    try:
        engine = engine_factory() if engine_factory else _load_default_engine()
        report["model_loaded"] = True
        args.output_dir.mkdir(parents=True, exist_ok=True)
        samples = {
            "en": (
                "This is Planet Today. Dhaka, Chattogram and Cox's Bazar. "
                "On 20 December 2026, officials reported 1,250 megawatts of electricity.",
                voice_map["en"],
            ),
            "bn": (
                "এটি প্ল্যানেট টুডে। ঢাকা, চট্টগ্রাম ও কক্সবাজার। "
                "২০২৬ সালের ২০ ডিসেম্বর, কর্মকর্তারা ১ হাজার ২৫০ মেগাওয়াট বিদ্যুতের তথ্য জানিয়েছেন।",
                voice_map["bn"],
            ),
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
        report["full_media_pipeline_ready"] = bool(runtime.get("ffmpeg_available", False))
        report["review_status"] = "AWAITING_OWNER_LISTENING_REVIEW"
        report["publication_status"] = "NOT_PUBLISHED"
    except Exception as exc:
        report["ready"] = False
        report["blocker"] = f"{type(exc).__name__}: {exc}"

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
