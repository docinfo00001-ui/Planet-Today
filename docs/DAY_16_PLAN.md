# Day 16 — Persistent 24/7 Deployment Foundation

## Implemented
- Non-root Docker image with FFmpeg and Streamlit healthcheck.
- Docker Compose app with named persistent data volume, restart policy, healthcheck, and isolated network.
- Daily SQLite backup sidecar with integrity verification and 14-backup rotation.
- Backup restore utility and automated round-trip test.

## Operator requirements
- Run on an always-on host/VM with Docker Compose; the host itself must remain online.
- Supply `PLANET_TODAY_ACCESS_PASSWORD` in the host environment and optionally `PLANET_TODAY_LLM_API_KEY`.
- Named volumes survive container replacement, not host loss. Copy backups off-host/off-site and test restore regularly.
- TLS/reverse proxy, host firewall, disk monitoring, off-site backup, and host-level monitoring must be configured before public internet exposure.

## Status
Deployment artifacts and tests are implemented. No cloud account, VM, DNS, TLS endpoint, or 24/7 host has been provisioned or deployed. Docker configuration is not evidence of a live service.
