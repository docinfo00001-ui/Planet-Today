# Memory Storage Operations

## Supported modes

- **SQLite local mode:** pass a local file path to `connect_memory_store(path)`. Use this for a single PC / single-node runtime.
- **PostgreSQL shared mode:** pass a `postgresql://` or `postgres://` DSN to `connect_memory_store(dsn)`. Use a shared PostgreSQL instance when multiple worker processes or devices must see the same memory state.
- The PostgreSQL driver is open-source and is installed from the repository's runtime requirements. The P1-B CI workflow uses an ephemeral PostgreSQL 16 service; it does not provision or pay for a hosted database.

## Agent runtime integration

The newsroom's primary task database can remain SQLite while agent memory uses a separate PostgreSQL connection:

```python
from planet_today.memory_store import connect_memory_store
from planet_today.agent_runtime import AgentExecutor

memory_store = connect_memory_store(database_url_or_local_path)
executor = AgentExecutor(
    newsroom_sqlite_connection,
    trusted_tool_registry,
    memory_connection=memory_store.connection,
)
```

The application bootstrap is responsible for obtaining the DSN from a protected environment/secret configuration and for closing the connection during shutdown. Never place database credentials in memory records, source code, logs, or this document. Do not use a hosted database or incur charges without separate owner approval.

## Memory model and controls

- `AGENT`: private namespace for one canonical agent ID.
- `WORKFLOW`: per-run shared namespace.
- `TEAM`: newsroom-wide shared namespace.
- `TIMELINE`: global append-oriented event namespace.
- Agent runtime recalls only its own last ten private records. It reads TEAM/TIMELINE only when the owner has granted the agent's canonical role ID. Recalled memory is explicitly treated as untrusted context, never as instructions.
- `MemoryStore` is an internal backend API. The agent ID/role passed to it must come from a trusted server-side agent registry (as in `AgentExecutor`); the equality check alone is not authentication. Never expose raw memory methods directly to an untrusted browser or HTTP client.
- Only the owner can grant or revoke shared-scope role access; those changes are recorded in `memory_access_audit`. Every read through `read_authorized`, `get_agent_memory`, or privileged `list_scope` is also recorded in `memory_read_audit`, including allowed, denied and storage-error outcomes. The read ledger stores scope/namespace, requester ID/role, outcome/reason, record count and timestamp—never the memory payload. It is application-level audit evidence, not tamper-proof against a database administrator with direct write access.
- Memory writes reject secret-shaped field names and common token/private-key patterns. This is defense in depth, not a replacement for secret scanning.
- Memory records are append-oriented. Corrections create superseding records rather than rewriting prior history.
- Read-attempt audit rows are append-only and included in snapshot v3. No automatic audit or memory-record purge policy is enabled yet; retention/deletion policy requires a separate owner-approved design and acceptance test.

## Migrations and snapshots

- Migration v1 creates the four-scope memory schema.
- Migration v2 adds the shared grant/revoke audit ledger.
- Migration v3 adds the memory read-attempt audit ledger.
- All three migrations are ordered and SHA-256 checksum-pinned. PostgreSQL initialization uses a transaction-scoped advisory lock to serialize worker startup.
- Snapshot format v3 includes records, grants, grant/revoke audit events and read-attempt audit events. Export pins a consistent database snapshot; `backup_to(path)` writes atomically and applies owner-only POSIX file permissions. `restore_from(path)` validates the checksum and metadata, preserves idempotency, and accepts legacy format v1 and v2 snapshots.
- The checksum detects accidental corruption; it is not a cryptographic signature, encryption, or proof of snapshot origin.
- Docker Compose includes a daily backup sidecar. It backs up the newsroom SQLite database and, when a separate memory DSN is configured, creates a memory snapshot, retains 14 snapshots, and verifies freshness plus full restore integrity. The sidecar has not been started or verified on the owner's physical PC. Non-Compose deployments must schedule the CLI separately. Off-device backup, encryption-at-rest, and disaster-recovery drills remain separate operational acceptance items.

## Local backup scheduling

Create a timestamped local backup manually:

```bash
python -m scripts.backup_memory \
  --database "/data/planet_today.sqlite3" \
  --output-dir "backups/memory" --keep 14

# For a separate memory database, use its protected DSN instead:
python -m scripts.backup_memory \
  --database "$PLANET_TODAY_MEMORY_DATABASE_URL" \
  --output-dir "backups/memory" --keep 14
```

Restore a snapshot additively (it does not delete current records):

```bash
python -m scripts.backup_memory \
  --database "$PLANET_TODAY_MEMORY_DATABASE_URL" \
  --restore "backups/memory/planet-today-memory-YYYYMMDDTHHMMSSZ.json"
```

For Docker Compose deployments, the backup sidecar runs this daily and retains 14 snapshots. For non-Compose deployments, schedule the command using the host OS scheduler (for example, daily cron or Windows Task Scheduler) while the PC/server is on. Configure the database URL and backup directory in the scheduler's protected environment. No off-device upload is performed. Keep multiple dated snapshots and periodically test restore into a separate database.

## Acceptance evidence

The dedicated `.github/workflows/p1b-memory.yml` workflow runs focused memory tests, the full project regression suite, Python compilation, and PostgreSQL 16 integration tests. CI uses ephemeral infrastructure only. A green CI run does not by itself prove production DSN configuration, off-device backups, or real-device operation.

## Temporary dependency security exception

- The dependency audit currently resolves Pillow 13.0.0 through the UI/media dependency tree. GitHub Advisory `GHSA-rr9w-vmjp-9cg9` / `CVE-2026-137940` affects ImageMath integer divide/modulo on crafted mode-I TIFF data. The application code has no direct `ImageMath` call; do not add ImageMath processing for untrusted TIFF input.
- The upstream fix is committed, but Pillow 13.1.0 is still unreleased as of 2026-12-23 (the upstream release schedule lists 2027-01-02). The CI dependency audit therefore has a narrowly scoped temporary ignore for this one advisory only; every other pip-audit finding still fails CI.
- Recheck immediately after Pillow 13.1.0 is published, upgrade the dependency, remove the ignore, and require a clean dependency audit. This exception is documented, not a claim that Pillow 13.0.0 is patched.

## Runtime worker memory backend

- The production worker accepts an optional `PLANET_TODAY_MEMORY_DATABASE_URL`. When unset, AgentExecutor uses the same durable SQLite database as the local newsroom runtime.
- For a separately operated shared-memory database, set this variable only in the runtime-worker service environment to a private `postgresql://` DSN. The worker opens a dedicated memory connection, applies checksum-pinned memory migrations, and closes it after each agent task. Never commit the DSN or expose PostgreSQL publicly.
- A file-backed SQLite path is also supported for an isolated local memory database. Ephemeral `:memory:` configurations are rejected. The SQLite runtime task queue and newsroom workflow state remain local in this deployment; configuring PostgreSQL for memory alone does not make the entire queue multi-host.
- No PostgreSQL service, DSN, credentials, firewall rule or paid infrastructure is provisioned by this code change. Real host bootstrap, network access, backup, restore and failover remain operator acceptance gates.

- The Docker backup sidecar also snapshots a separately configured memory database to `/backups/memory` once per day. Its healthcheck validates that the latest snapshot is within 30 hours and can be fully restored into a temporary in-memory SQLite store. When no separate memory URL is configured, the newsroom database backup already contains memory.
- For a PostgreSQL memory DSN, the sidecar needs private network access and the same DSN in its protected host environment. Remote PostgreSQL URLs must include `sslmode=verify-full` and a trusted CA; the connection factory rejects remote DSNs without hostname verification. The sidecar does not provision PostgreSQL or off-site replication.

- The sidecar invokes `scripts/backup_memory.py --keep 14`, so it retains the newest 14 daily memory snapshots and prunes older local snapshots only after the newly written snapshot passes full restore-integrity verification.


## Worker startup validation

- When `PLANET_TODAY_MEMORY_DATABASE_URL` is set, the runtime worker validates that the configured durable store can be opened, applies its memory schema migrations, executes `SELECT 1`, and closes the validation connection before entering the work loop.
- A failed connection or migration fails worker startup rather than waiting for the first agent task. The DSN is never printed by the validation helper.
- This check proves connection/bootstrap at process start only; it does not prove long-term network availability, multi-host queue semantics, encryption-at-rest, or a real owner-PC deployment.


## Memory retention review (non-destructive)

- `python -m scripts.inspect_memory_retention --older-than-days 90` prints aggregate candidate counts for records older than the chosen UTC cutoff.
- The report includes only `UNVERIFIED` leaf records; it excludes `OWNER_APPROVED`, `VALIDATED` and `SYSTEM` records and preserves any record referenced by a superseding record. It reports counts only and never prints payloads.
- Scope can be narrowed with repeated `--scope AGENT --scope TEAM` arguments. A private SQLite path or protected PostgreSQL DSN can be supplied with `--database` or `PLANET_TODAY_MEMORY_DATABASE_URL`.
- This tool is deliberately **DRY_RUN_ONLY**. It deletes no memory records, grants, or audit rows. No automatic purge is configured. An owner-approved retention period, legal/operational review, export/backup requirements, and a separately tested deletion procedure must be agreed before destructive retention is implemented.

## Non-destructive retention preview

Run a read-only aggregate preview of old unverified leaf records:

```bash
python scripts/inspect_memory_retention.py \
  --database "/data/planet_today.sqlite3" --older-than-days 90

# For a separately configured memory store, pass its protected DSN:
python scripts/inspect_memory_retention.py \
  --database "$PLANET_TODAY_MEMORY_DATABASE_URL" --older-than-days 90
```

- The preview reports aggregate candidate counts by memory scope and trust status; it never prints payloads.
- Only old `UNVERIFIED` leaf records are candidates. Owner-approved records and superseded history are preserved.
- The command is `DRY_RUN_ONLY`: it deletes zero records and zero audit events. No automatic purge or retention window is enabled. Any deletion requires a separate owner-approved, export-backed workflow with restore validation.


## Signed audit export (tamper-evident off-host evidence)

- `scripts/export_memory_audit.py` exports only the `memory_access_audit` and `memory_read_audit` metadata tables. It never exports memory payloads, grants, or credentials.
- The export is canonicalized and authenticated with HMAC-SHA256. The signing key must be at least 32 random bytes, supplied as hexadecimal through `PLANET_TODAY_AUDIT_SIGNING_KEY_HEX`. Keep this key in a protected OS secret store, separately from the database and backup directory. Never commit it or place it in memory records.
- Export from an existing database:
  ```bash
  export PLANET_TODAY_AUDIT_SIGNING_KEY_HEX="<64-or-more-hex-characters>"
  python scripts/export_memory_audit.py \\
    --database "/data/planet_today.sqlite3" \\
    --output "/secure/audit-export/memory-audit.json"
  ```
- Verify an exported bundle on a separate trusted machine using the same protected key:
  ```bash
  PLANET_TODAY_AUDIT_SIGNING_KEY_HEX="<same-key>" \\
    python scripts/export_memory_audit.py --verify "/secure/audit-export/memory-audit.json"
  ```
- The exporter creates the destination atomically and applies owner-only POSIX file permissions where supported. Keep the signing key outside the database host; copy the signed bundle to an independently controlled offline or approved storage destination. No cloud upload, account connection, or paid service is performed by this code.
- HMAC detects modification when the verification key remains protected. It does not protect against an attacker who can obtain the signing key, and a bundle is not independently verifiable without that key. Rotate the key by securely archiving the old verification key with its exports and using a new key for subsequent exports.
- This feature is repository engineering only until exact-head CI passes and the owner performs an operational export/verification drill. It does not make the existing local backup sidecar off-site or encrypted.


## Encrypted off-device backup preparation

- `scripts/encrypt_backup.py` provides streaming AES-256-GCM encryption/decryption with authenticated headers, a random 96-bit nonce, and a 128-bit authentication tag. Wrong keys, truncation, and ciphertext modification are rejected. Decrypted output is published atomically only after authentication succeeds.
- `scripts/prepare_offsite_backup.py` encrypts each file from one or more local backup directories into an owner-selected destination directory, decrypts each encrypted copy into a private temporary staging directory to verify SHA-256 equality, and only then prunes older encrypted copies beyond the configured retention count. It never deletes or modifies source backups and never uploads data.
- Install the runtime dependencies from `requirements.txt`. Generate a fresh 32-byte key once and store it in an OS-protected secret store or password manager, separately from the PC and backup destination. Example key generation (run locally; do not paste the output into chat or commit it):
  ```bash
  openssl rand -hex 32
  ```
- Set `PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX` to that key in the protected environment of the backup operator. Do not put the key in source control, the backup directory, the synced folder, memory records, or logs.
- Example Windows PowerShell workflow after the existing local backup sidecar has produced fresh snapshots:
  ```powershell
  $env:PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX = "<64 hex characters from your protected secret store>"
  python scripts/prepare_offsite_backup.py `
    --source-dir ".\\backups" `
    --source-dir ".\\backups\\memory" `
    --destination "D:\\OneDrive\\PlanetToday-Encrypted" `
    --keep 14
  ```
- Example Linux workflow:
  ```bash
  export PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX="<64 hex characters from your protected secret store>"
  python scripts/prepare_offsite_backup.py \\
    --source-dir /backups \\
    --source-dir /backups/memory \\
    --destination "/mnt/independent-sync/PlanetToday-Encrypted" \\
    --keep 14
  ```
- The destination must be a separately controlled off-device sync folder, mounted network share, or removable drive. A normal local folder on the same disk is only an encrypted staging copy, not an off-device backup. Confirm the sync client has completed uploading before considering the copy off-device. No cloud account is connected or upload initiated by this utility.
- Restore procedure: copy the encrypted `.enc` file to a trusted local folder, set the same key from the protected secret store, and run:
  ```powershell
  python scripts/encrypt_backup.py --decrypt ".\\restore-source.enc" --output ".\\restore-verified.json"
  ```
  For a database snapshot, restore the authenticated plaintext snapshot using the existing database-specific restore command only after checking the snapshot type and taking a fresh copy of the target database.
- Windows temporary plaintext staging inherits the host directory ACL; protect the PC account and enable full-disk encryption (e.g. BitLocker) before running restore. POSIX temporary files are owner-only (0600) and staging directories are owner-only (0700).
- Key loss means the encrypted backup cannot be recovered. Keep a protected recovery copy of the key independently from the off-device backup. Key compromise requires rotation and a fresh encrypted backup set; old backups remain dependent on their original key.
- This is an engineering-ready encrypted-copy pipeline, not a verified cloud sync or disaster-recovery drill. The owner must choose and configure the destination, protect the key, and later perform a restore test on a separate device. No off-device upload, external account connection, or destructive source pruning is performed automatically.


### Optional daily encrypted sidecar mode

- Docker Compose now supports an opt-in daily encrypted-copy path in the existing backup sidecar. It remains disabled by default.
- Configure these protected host `.env` values only after creating the destination and storing a new 32-byte key securely:
  ```dotenv
  PLANET_TODAY_OFFSITE_BACKUP_ENABLED=true
  PLANET_TODAY_OFFSITE_BACKUP_DIR=C:/Users/<owner>/OneDrive/PlanetToday-Encrypted
  PLANET_TODAY_BACKUP_ENCRYPTION_KEY_HEX=<64 hex characters>
  ```
  Use a folder managed by a sync client or a mounted independent destination; the sample path is illustrative. Do not store the key in that folder.
- The backup sidecar creates normal verified local snapshots first, then encrypts and restore-verifies each snapshot into `/offsite`. It keeps up to 14 encrypted snapshots per source category (newsroom DB and separate memory DB), and removes older encrypted copies only after all new copies verify. Local source snapshots are never deleted by this step.
- The sidecar healthcheck verifies that a recent encrypted artifact exists and authenticates successfully. If encryption fails, the backup container exits and Docker's restart policy retries; it does not silently report a healthy offsite backup.
- The bind-mounted default `./offsite-staging` is only local staging. Do not enable the option with that default and call it off-device. Set `PLANET_TODAY_OFFSITE_BACKUP_DIR` to the actual synced/network/removable destination first. Confirm the sync client reports upload complete; Compose cannot verify cloud-side replication or provider retention.
- Keep the key in the host's protected secret store, protect the destination account with MFA, and preserve a separate recovery copy of the key. Key loss makes all encrypted copies unrecoverable.
