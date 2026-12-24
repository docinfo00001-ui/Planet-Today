# Planet Today — Production Operations Runbook

## Start
- Set `PLANET_TODAY_ACCESS_PASSWORD` in the host environment (never commit it).
- Optionally set `PLANET_TODAY_LLM_API_KEY`.
- Start: `docker compose up -d --build` (newsroom, scheduled reviewed-feed worker, and backup sidecar start together).
- Inspect: `docker compose ps` and `docker compose logs --tail=200 newsroom backup`.
- Local health endpoint: `http://127.0.0.1:8501/_stcore/health`. Port 8501 is bound to host loopback only; configure the host reverse proxy to upstream `127.0.0.1:8501` and terminate TLS there. Do not change the bind address to a public interface.

## Background worker\n- The `runtime-worker` service polls the durable SQLite queue, schedules collection every 15 minutes for feeds that are both `REVIEWED` and active, queues script drafting after human editorial selection when the configured Groq-compatible LLM key is present, and queues media-preview production only for scripts explicitly approved for production with a passing English/Bangla parity review.\n- RSS collection is automated for active reviewed feeds. When a human has evaluated every active claim as SUPPORTED by at least two distinct publishers with no contradiction, approves the brief and selects it for coverage, and an LLM API key is configured, the worker creates English/Bangla analysis and script drafts. Withdrawn claims are passed to the model as exclusions. Research briefs remain `REVIEW_REQUIRED`; generated scripts remain `DRAFT_REVIEW_REQUIRED`. A human must explicitly approve a bilingual script after parity review before the worker can generate a review-only media package. The worker rechecks approval immediately before production, never approves a source, fact, script or publication, and never uploads or publishes. Every generated package remains `REVIEW_REQUIRED` with `NOT_PUBLISHED` status and requires owner review.\n- Inspect worker activity: `docker compose logs --tail=200 runtime-worker`.\n- Pause collection: `docker compose stop runtime-worker`; resume: `docker compose start runtime-worker`.\n- Failed tasks use bounded retries. Review the error and feed status before any manual replay.\n\n## Data and backup
- App database and generated output live in named volume `newsroom_data`.
- Backup sidecar runs daily and retains 14 local SQLite database backups in `newsroom_backups`.
- If `PLANET_TODAY_MEMORY_DATABASE_URL` is configured for a separate memory store, the same sidecar also writes a checksummed memory snapshot under `/backups/memory` and retains the newest 14 snapshots; its healthcheck verifies the newest memory snapshot's age and full restore integrity. If the variable is unset, memory resides in the newsroom SQLite database and is covered by the database backup.
- List backups: `docker compose exec backup ls -lh /backups` and `docker compose exec backup ls -lh /backups/memory` when separate memory backup is enabled.
- A PostgreSQL memory DSN must be reachable from the backup container and its credential must be supplied only through the host environment. Local snapshots still require separate off-host replication.
- Restore test (use a separate destination, never overwrite production during a test):
  `docker compose exec backup python -c "from scripts.backup_database import restore_verified_backup; restore_verified_backup('/backups/FILE.sqlite3','/tmp/restore-test.sqlite3')"`
- Copy a backup off-host/off-site using the host's approved secure backup mechanism. Local Docker volumes are not disaster recovery.

## Incident response
- Unhealthy app: inspect logs, host disk, volume permissions, and health endpoint.
- Database corruption: stop writes, preserve the original volume, restore the newest verified backup to a separate volume, validate row counts, then switch only with owner/operator approval.
- Repeated task failure: inspect task state, last_error, attempts and idempotency key; do not blindly replay a non-idempotent external action.
- API outage/quota: pause affected worker, preserve queue, retry only after bounded backoff and provider recovery.
- Rollback: deploy previous immutable image tag; keep database backup and migration notes. Never delete the data volume as a rollback shortcut.

## Security
- Keep secrets in host environment/secret manager, not Git.
- Restrict network ingress; terminate TLS at a maintained reverse proxy.
- Rotate leaked credentials immediately.
- Review logs before sharing; redact tokens and private user data.
- Public upload/publishing remains disabled until exact final artifact approval and all launch gates pass.


## Backup sidecar health and failure recovery

- Confirm the `backup` service is `healthy` in `docker compose ps`. Its healthcheck verifies that the newest retained backup is SQLite-integrity-valid and no older than 30 hours.
- The sidecar runs the backup command with shell fail-fast behavior. If a backup fails, the process exits and Docker's `unless-stopped` restart policy retries it; it no longer sleeps for a full day after a failed run.
- Inspect failures with `docker compose logs --tail=200 backup`. Do not treat a running container alone as proof of a recent valid backup.
- This remains a local Docker-volume backup only. Configure off-site replication and alert delivery on the real host, then perform a restore drill to a separate database before production acceptance.


## Android remote control while the PC is running

The owner's PC is the local newsroom host. The owner must be able to use the newsroom from an Android phone or browser anywhere without sitting at the PC. PC-off 24/7 processing is not required; shutting down the PC stops local processing.

- Keep the dashboard bound to `127.0.0.1:8501`. Never expose port 8501 directly to the LAN/public internet.
- Use the private Tailscale network and Tailscale Serve HTTPS proxy. After Tailscale is installed and joined on the host and Android device, configure on the host: `tailscale serve --bg 8501`.
- Verify with `tailscale serve status`, then use the exact HTTPS tailnet URL printed by Tailscale from the Android browser while the phone is connected to the same tailnet.
- Do not enable Tailscale Funnel or router port forwarding for the private newsroom.
- Remote PC administration is separate from dashboard operation and must be restricted to the private tailnet and least-privilege accounts. Never expose public RDP/VNC/SSH or Docker TCP.
- Keep the PC awake while newsroom operation is enabled; display sleep is acceptable. Docker services must recover after PC restart and resume durable jobs idempotently.
- Full device-specific steps and acceptance checklist: `docs/REMOTE_CONTROL_SETUP.md`.

This network setup is not yet deployed or verified on the owner's physical PC/Android phone. Do not claim remote access is live until the actual external-network test passes.
