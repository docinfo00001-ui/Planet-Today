"""Fail-closed structural security checks for the resolved Compose stack."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def _mount_targets(service: dict) -> set[str]:
    targets = set()
    for volume in service.get("volumes", []):
        if isinstance(volume, dict) and volume.get("target"):
            targets.add(volume["target"])
        elif isinstance(volume, str):
            parts = volume.split(":")
            if len(parts) >= 2:
                targets.add(parts[1])
    return targets


def _mount_sources(service: dict) -> set[str]:
    sources = set()
    for volume in service.get("volumes", []):
        if isinstance(volume, dict) and volume.get("source"):
            sources.add(volume["source"])
        elif isinstance(volume, str):
            parts = volume.split(":")
            if len(parts) >= 2:
                sources.add(parts[0])
    return sources


def _environment(service: dict) -> dict:
    environment = service.get("environment", {})
    if isinstance(environment, dict):
        return environment
    if isinstance(environment, list):
        result = {}
        for item in environment:
            if isinstance(item, str) and "=" in item:
                key, value = item.split("=", 1)
                result[key] = value
        return result
    return {}


def _has_nvidia_gpu_reservation(worker: dict) -> bool:
    devices = (
        worker.get("deploy", {})
        .get("resources", {})
        .get("reservations", {})
        .get("devices", [])
    )
    for device in devices:
        if not isinstance(device, dict):
            continue
        capabilities = device.get("capabilities", [])
        if (
            device.get("driver") == "nvidia"
            and "gpu" in capabilities
            and (device.get("count") or device.get("device_ids"))
        ):
            return True
    return False


def validate_compose_config(config: dict) -> list[str]:
    issues = []
    services = config.get("services", {})
    newsroom = services.get("newsroom")
    cpu_worker = services.get("runtime-worker-cpu")
    worker = services.get("runtime-worker")
    backup = services.get("backup")
    volume_init = services.get("volume-init")
    if not isinstance(newsroom, dict):
        return ["newsroom service is missing"]
    if not isinstance(cpu_worker, dict):
        issues.append("runtime-worker-cpu service is missing")
    if not isinstance(backup, dict):
        issues.append("backup service is missing")

    ports = newsroom.get("ports", [])
    if not ports:
        issues.append("newsroom must expose a host port only through loopback")
    for port in ports:
        if port.get("host_ip") not in {"127.0.0.1", "::1"}:
            issues.append("newsroom host port must bind to loopback, not public interfaces")
    if newsroom.get("read_only") is not True:
        issues.append("newsroom container filesystem must be read-only")
    if newsroom.get("privileged") is True:
        issues.append("newsroom container must not run privileged")
    if "no-new-privileges:true" not in newsroom.get("security_opt", []):
        issues.append("newsroom must enable no-new-privileges")
    if "/data" not in _mount_targets(newsroom):
        issues.append("newsroom persistent /data volume is missing")
    if _environment(newsroom).get("PLANET_TODAY_WORKER_HEARTBEAT") != "/data/runtime-worker-heartbeat.json":
        issues.append("newsroom must read the shared runtime-worker heartbeat from /data")

    if isinstance(cpu_worker, dict):
        if cpu_worker.get("read_only") is not True:
            issues.append("runtime-worker-cpu container filesystem must be read-only")
        if "no-new-privileges:true" not in cpu_worker.get("security_opt", []):
            issues.append("runtime-worker-cpu must enable no-new-privileges")
        if "/data" not in _mount_targets(cpu_worker):
            issues.append("runtime-worker-cpu must share the persistent /data volume")
        command = cpu_worker.get("command", [])
        command_text = " ".join(command) if isinstance(command, list) else str(command)
        if "scripts.runtime_worker" not in command_text:
            issues.append("runtime-worker-cpu must execute scripts.runtime_worker")
        healthcheck = cpu_worker.get("healthcheck")
        if not isinstance(healthcheck, dict) or not healthcheck.get("test"):
            issues.append("runtime-worker-cpu healthcheck is required")
        build = cpu_worker.get("build", {})
        if not isinstance(build, dict) or build.get("dockerfile") != "Dockerfile.voice.cpu":
            issues.append("runtime-worker-cpu must build from Dockerfile.voice.cpu")
        if cpu_worker.get("image") != "planet-today:voice-cpu":
            issues.append("runtime-worker-cpu must use the dedicated planet-today:voice-cpu image")
        if "/model-cache" not in _mount_targets(cpu_worker) or "voice_model_cache" not in _mount_sources(cpu_worker):
            issues.append("runtime-worker-cpu persistent /model-cache volume is missing")
        environment = _environment(cpu_worker)
        if environment.get("HF_HOME") != "/model-cache" or environment.get("HF_HUB_CACHE") != "/model-cache/hub":
            issues.append("runtime-worker-cpu must persist Hugging Face model cache at /model-cache")
        if environment.get("HOME") != "/tmp":
            issues.append("runtime-worker-cpu HOME must use writable tmpfs")
        if environment.get("PLANET_TODAY_WORKER_HEARTBEAT") != "/data/runtime-worker-heartbeat.json":
            issues.append("runtime-worker-cpu heartbeat must be shared with newsroom on /data")
        if environment.get("PLANET_TODAY_WORKER_MODE") != "cpu":
            issues.append("runtime-worker-cpu must explicitly select CPU mode")
        if str(environment.get("PLANET_TODAY_REQUIRE_VOICE_RUNTIME", "")).lower() not in {"1", "true", "yes"}:
            issues.append("runtime-worker-cpu must fail closed when CPU voice runtime is unavailable")

    if isinstance(worker, dict):
        if worker.get("read_only") is not True:
            issues.append("runtime-worker container filesystem must be read-only")
        if "no-new-privileges:true" not in worker.get("security_opt", []):
            issues.append("runtime-worker must enable no-new-privileges")
        if "/data" not in _mount_targets(worker):
            issues.append("runtime-worker must share the persistent /data volume")
        command = worker.get("command", [])
        command_text = " ".join(command) if isinstance(command, list) else str(command)
        if "scripts.runtime_worker" not in command_text:
            issues.append("runtime-worker must execute scripts.runtime_worker")
        healthcheck = worker.get("healthcheck")
        if not isinstance(healthcheck, dict) or not healthcheck.get("test"):
            issues.append("runtime-worker healthcheck is required")
        if worker.get("privileged") is True:
            issues.append("runtime-worker must not run privileged")

        build = worker.get("build", {})
        if not isinstance(build, dict) or build.get("dockerfile") != "Dockerfile.voice":
            issues.append("runtime-worker must build from Dockerfile.voice with the Maya CUDA runtime")
        if worker.get("image") != "planet-today:voice":
            issues.append("runtime-worker must use the dedicated planet-today:voice image")
        if not _has_nvidia_gpu_reservation(worker):
            issues.append("runtime-worker must declare an NVIDIA GPU reservation")
        if "/model-cache" not in _mount_targets(worker) or "voice_model_cache" not in _mount_sources(worker):
            issues.append("runtime-worker persistent /model-cache volume is missing")
        environment = _environment(worker)
        if environment.get("HF_HOME") != "/model-cache" or environment.get("HF_HUB_CACHE") != "/model-cache/hub":
            issues.append("runtime-worker must persist Hugging Face model cache at /model-cache")
        if environment.get("HOME") != "/tmp":
            issues.append("runtime-worker HOME must use writable tmpfs, not the read-only container filesystem")
        if environment.get("PLANET_TODAY_WORKER_HEARTBEAT") != "/data/runtime-worker-gpu-heartbeat.json":
            issues.append("GPU runtime-worker heartbeat must use its dedicated /data path")
        if not str(environment.get("PLANET_TODAY_TTS_VOICE_EN", "")).strip():
            issues.append("runtime-worker English voice must be configured")
        if not str(environment.get("PLANET_TODAY_TTS_VOICE_BN", "")).strip():
            issues.append("runtime-worker Bangla voice must be configured")
        if str(environment.get("PLANET_TODAY_REQUIRE_VOICE_RUNTIME", "")).lower() not in {"1", "true", "yes"}:
            issues.append("runtime-worker must fail closed when the selected GPU voice runtime is unavailable")

    if isinstance(volume_init, dict):
        if "/model-cache" not in _mount_targets(volume_init):
            issues.append("volume-init must prepare ownership of the persistent voice model cache")
        init_entrypoint = volume_init.get("entrypoint", [])
        entrypoint_text = " ".join(init_entrypoint) if isinstance(init_entrypoint, list) else str(init_entrypoint)
        if "scripts/init_volumes.sh" not in entrypoint_text:
            issues.append("volume-init must execute scripts/init_volumes.sh")
        init_script = Path(__file__).resolve().parents[1] / "scripts" / "init_volumes.sh"
        if not init_script.is_file() or "/model-cache" not in init_script.read_text(encoding="utf-8"):
            issues.append("volume initialization script must set ownership for /model-cache")

    if "voice_model_cache" not in config.get("volumes", {}):
        issues.append("top-level persistent voice_model_cache volume is missing")

    if isinstance(backup, dict):
        if backup.get("read_only") is not True:
            issues.append("backup container filesystem must be read-only")
        if "no-new-privileges:true" not in backup.get("security_opt", []):
            issues.append("backup must enable no-new-privileges")
        if "/backups" not in _mount_targets(backup):
            issues.append("backup service persistent /backups volume is missing")
        healthcheck = backup.get("healthcheck")
        if not isinstance(healthcheck, dict) or not healthcheck.get("test"):
            issues.append("backup healthcheck must verify recent integrity-checked backup freshness")
        command = backup.get("command", [])
        command_text = " ".join(command) if isinstance(command, list) else str(command)
        if "set -e" not in command_text and "set -o errexit" not in command_text:
            issues.append("backup loop must fail fast on backup errors so restart policy can retry")
    return issues


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, help="Path to docker compose config --format json output")
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    issues = validate_compose_config(config)
    if issues:
        for issue in issues:
            print(f"FAIL: {issue}")
        raise SystemExit(1)
    print("PASS: loopback ingress, default CPU fallback worker, optional NVIDIA GPU worker, persistent model caches, least privilege and backups verified.")


if __name__ == "__main__":
    main()
