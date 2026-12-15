# Planet Today — Deployment Guide

## Supported deployment architecture

The current release candidate is packaged for an always-on Linux host running Docker Engine and Docker Compose. The Compose stack contains:

- `newsroom`: Streamlit UI, bound to host loopback only (`127.0.0.1:8501`).
- `runtime-worker`: durable background queue and reviewed-feed workflow.
- `backup`: daily local SQLite backup with integrity/freshness healthcheck and fail-fast restart behavior.
- Persistent Docker volumes for `/data` and `/backups`.

This is a deployment package, not a live deployment. No production host, DNS, TLS, reverse proxy, off-host backup target, alert destination, or operational restore drill has yet been verified.

## Host prerequisites

- Linux host with Docker Engine and the Docker Compose plugin.
- Persistent disk capacity for newsroom data and local backups.
- A maintained reverse proxy for TLS and authenticated ingress. Do not expose Streamlit directly.
- A secure host-side secret store or protected environment file.

## Configure and start

1. Review and merge PR #23 only after the owner approves the reviewed release candidate.
2. Provision the host and configure the reverse proxy, DNS, and TLS. Keep the app bound to `127.0.0.1:8501`.
3. Set `PLANET_TODAY_ACCESS_PASSWORD` to a strong private password and, when AI drafting is required, set `PLANET_TODAY_LLM_API_KEY` in the host environment. Optional model configuration is available through `PLANET_TODAY_LLM_BASE_URL` and `PLANET_TODAY_LLM_MODEL`.
4. From the repository root, build and start the stack:

   ```bash
   docker compose up -d --build
   docker compose ps
   docker compose logs --tail=100 newsroom runtime-worker backup
   ```

5. Confirm `newsroom`, `runtime-worker`, and `backup` are healthy. A backup healthcheck passes only when a recent retained backup exists and passes SQLite integrity validation.
6. Register only trusted HTTPS RSS feeds, manually review each publisher/feed, and explicitly enable approved feeds. Resulting briefs remain subject to human editorial review.
7. Complete the real-host acceptance checklist in `docs/OWNER_OPERATOR_MANUAL_HANDOVER.md` and `docs/PRODUCTION_OPERATIONS_RUNBOOK.md`.

## Backup and recovery limits

The Compose backup sidecar retains up to 14 local SQLite backups and checks that the newest backup is no older than 30 hours and passes SQLite integrity validation. A failed backup command exits the sidecar so Docker's restart policy can retry it.

Local backups on the same host or disk are **not** off-site disaster recovery. Before real operations, configure encrypted off-host replication, alert delivery, and a documented restore/rollback drill. CI tests and image builds do not prove these live-host controls.

## Streamlit Community Cloud

Streamlit Community Cloud is **not a supported production target for this release candidate**. Its ephemeral app storage cannot provide the persistent shared SQLite volume, supervised worker, backup sidecar, or host-level recovery guarantees expected by the current architecture.

It may be considered only for a disposable UI demonstration after a separate compatibility review. Do not use it for real newsroom data or 24/7 production operation, and do not treat a successful app start there as production deployment.

## Secrets and safety

- Never commit API keys, access passwords, OAuth client secrets, or token files.
- Keep the app behind the reverse proxy and TLS; do not expose port 8501 publicly.
- Feed registration does not approve a source. Human source review and editorial approval remain mandatory.
- The application does not automatically publish. YouTube OAuth, channel verification, exact-package approval, upload, and public-release approval are separate gates.
- The current Docker image does not install or load Maya model weights. Real GPU inference and bilingual listening review require the separately documented compatible runtime and remain unverified.
