"""Read-only runtime worker health probe."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import shutil
from importlib.util import find_spec
from pathlib import Path


def check_worker_health(
    database_path: str,
    heartbeat_path: str,
    *,
    now: float | None = None,
    max_age_seconds: int = 45,
    max_consecutive_errors: int = 2,
    require_voice_runtime: bool = False,
) -> bool:
    now = time.time() if now is None else now
    try:
        database = Path(database_path)
        if not database.is_file():
            return False
        heartbeat = json.loads(Path(heartbeat_path).read_text(encoding="utf-8"))
        heartbeat_at = float(heartbeat["heartbeat_at"])
        consecutive_errors = int(heartbeat["consecutive_errors"])
        if heartbeat_at > now or now - heartbeat_at > max_age_seconds:
            return False
        if consecutive_errors > max_consecutive_errors:
            return False

        # A health probe must never create/migrate queue tables or mutate the
        # live database merely by checking it. Open SQLite explicitly read-only.
        database_uri = database.resolve().as_uri() + "?mode=ro"
        with sqlite3.connect(database_uri, uri=True, timeout=5) as connection:
            integrity = connection.execute("PRAGMA quick_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                return False
            table = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='runtime_tasks'"
            ).fetchone()
            if table is None:
                return False
            counts = dict(connection.execute(
                "SELECT status, COUNT(*) FROM runtime_tasks GROUP BY status"
            ).fetchall())
            failed_count = counts.get("FAILED", 0)
            expired_lease_count = connection.execute(
                """SELECT COUNT(*) FROM runtime_tasks
                   WHERE status='RUNNING' AND lease_until <= ?""",
                (now,),
            ).fetchone()[0]
            queue_healthy = failed_count == 0 and expired_lease_count == 0
        if not queue_healthy:
            return False
        if require_voice_runtime and heartbeat.get("voice_runtime_ready") is not True:
            return False
        return True
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError,
            sqlite3.Error):
        return False


def check_cpu_voice_runtime() -> bool:
    """Check CPU TTS dependencies and minimum resources without downloading model weights."""
    try:
        required = ("torch", "TTS", "parler_tts", "transformers", "huggingface_hub", "soundfile")
        if not all(find_spec(module) is not None for module in required):
            return False
        if shutil.which("ffmpeg") is None:
            return False
        page_size = os.sysconf("SC_PAGE_SIZE")
        total_pages = os.sysconf("SC_PHYS_PAGES")
        total_memory = page_size * total_pages
        cgroup_limit = Path("/sys/fs/cgroup/memory.max")
        if cgroup_limit.is_file():
            raw_limit = cgroup_limit.read_text(encoding="utf-8").strip()
            if raw_limit.isdigit():
                total_memory = min(total_memory, int(raw_limit))
        if total_memory < 8 * 1024**3:
            return False
        cache = Path(os.environ.get("HF_HOME", "/model-cache"))
        disk_probe = cache if cache.exists() else cache.parent
        return shutil.disk_usage(disk_probe).free >= 5 * 1024**3
    except (ImportError, ValueError, OSError):
        return False


def check_voice_runtime(runtime_inspector=None, *, mode: str | None = None) -> bool:
    """Check the requested local provider; auto accepts compatible GPU or CPU runtime."""
    selected = (mode or os.environ.get("PLANET_TODAY_WORKER_MODE", "auto")).strip().lower()
    if selected not in {"auto", "gpu", "cpu"}:
        return False
    cpu_ready = check_cpu_voice_runtime
    if selected == "cpu":
        return cpu_ready()
    gpu_ready = False
    try:
        if runtime_inspector is None:
            from scripts.verify_maya_runtime import inspect_runtime
            runtime_inspector = inspect_runtime
        runtime = runtime_inspector()
        cuda_version = str(runtime.get("cuda_runtime_version") or "")
        gpu_memory = runtime.get("gpu_memory_gib")
        gpu_ready = bool(
            runtime.get("maya_module_available")
            and runtime.get("torch_available")
            and runtime.get("soundfile_available")
            and runtime.get("ffmpeg_available")
            and runtime.get("cuda_available")
            and cuda_version.startswith("12.8")
            and isinstance(gpu_memory, (int, float))
            and gpu_memory >= 10.0
        )
    except Exception:
        gpu_ready = False
    return gpu_ready if selected == "gpu" else (gpu_ready or cpu_ready())


def read_voice_worker_status(heartbeat_path: str | Path, *, now: float | None = None,
                             max_age_seconds: int = 45,
                             max_consecutive_errors: int = 2) -> dict:
    """Read the shared heartbeat for UI display without touching the task database."""
    now = time.time() if now is None else now
    try:
        heartbeat = json.loads(Path(heartbeat_path).read_text(encoding="utf-8"))
        heartbeat_at = float(heartbeat["heartbeat_at"])
        age = now - heartbeat_at
        errors = int(heartbeat.get("consecutive_errors", 0))
        ready = bool(
            0 <= age <= max_age_seconds
            and errors <= max_consecutive_errors
            and heartbeat.get("voice_runtime_ready") is True
        )
        return {
            "ready": ready,
            "age_seconds": round(age, 1) if age >= 0 else None,
            "last_status": heartbeat.get("last_status", "UNKNOWN"),
            "voice_runtime_mode": heartbeat.get("voice_runtime_mode", "unknown"),
        }
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
        return {"ready": False, "age_seconds": None, "last_status": "UNKNOWN"}


if __name__ == "__main__":
    database = os.environ.get("PLANET_TODAY_DB_PATH", "/data/planet_today.sqlite3")
    heartbeat = os.environ.get(
        "PLANET_TODAY_WORKER_HEARTBEAT", "/tmp/runtime-worker-heartbeat.json"
    )
    if not check_worker_health(database, heartbeat, require_voice_runtime=True):
        print("UNHEALTHY: worker heartbeat, queue, or selected CPU/GPU voice runtime is not ready",
              file=sys.stderr)
        raise SystemExit(1)
    print("HEALTHY: worker heartbeat, queue, and selected voice runtime are healthy")
