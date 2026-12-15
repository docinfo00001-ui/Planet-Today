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


def validate_compose_config(config: dict) -> list[str]:
    issues = []
    services = config.get("services", {})
    newsroom = services.get("newsroom")
    worker = services.get("runtime-worker")
    backup = services.get("backup")
    if not isinstance(newsroom, dict):
        return ["newsroom service is missing"]
    if not isinstance(worker, dict):
        issues.append("runtime-worker service is missing")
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
    print("PASS: loopback ingress, read-only newsroom, least privilege, worker and persistent backup services verified.")


if __name__ == "__main__":
    main()
