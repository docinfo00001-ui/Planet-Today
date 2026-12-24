# P1-B — Professional Memory System Implementation

**Working branch:** `feat/p1b-professional-memory-system`  
**Baseline:** `feat/agent-memory-skill-foundation` at `d214c0139c7d2dcafb46e7876a2261792dc692a1`  
**Status:** IN PROGRESS — memory backend and worker integration implemented on the feature branch; latest-head CI and operational acceptance remain pending.  
**Rule:** Extend the existing four-scope memory implementation. Do not rewrite it or claim production readiness from documentation or isolated unit tests.

## Objective

Deliver a professional memory subsystem for all ten newsroom agents that preserves private agent memory and controlled workflow/team/timeline memory across restarts, supports a shared database path for multi-worker operation, and provides verified backup, restore, audit and recovery behavior.

## Existing baseline to preserve

- `src/planet_today/memory_store.py`: SQLite four-scope store; agent-bound private namespaces; owner-granted shared reads; provenance, trust labels, schema versions and append-oriented supersession; secret-shaped field/value rejection; checksummed JSON snapshots.
- `src/planet_today/database.py`: SQLite schema and checksum-pinned baseline migration ledger.
- Existing tests include memory access-control, backup/restore and migration coverage. Their actual behavior must be inspected and run before changes.
- SQLite remains the supported local single-node mode. A PostgreSQL implementation must be additive and preserve the SQLite developer/test path.

## Work breakdown and gates

### P1-B-01 — Memory architecture and contracts
- Inventory current APIs, schemas, tests and callers.
- Specify storage/repository boundaries, identity model, namespace rules, transaction semantics, migration compatibility and failure behavior.
- Preserve four scopes: AGENT, WORKFLOW, TEAM, TIMELINE.
- Gate: architecture matches current code and all ten canonical agent identities; no undocumented privilege escalation.

### P1-B-02 — PostgreSQL shared-database support
- Introduce a storage/repository abstraction only where needed to support SQLite and PostgreSQL without breaking current callers.
- Add incremental, ordered, checksum-verified migrations; define constraints/indexes and safe concurrent initialization.
- Gate: SQLite regression suite passes; PostgreSQL integration tests cover schema creation, transactions, concurrency and restart persistence. If no free PostgreSQL test service is available, report the integration gate as BLOCKED rather than inventing evidence.

### P1-B-03 — Agent memory isolation
- Enforce private namespace binding to authenticated canonical agent identity at the service boundary.
- Keep owner/service administration separate from agent-facing APIs.
- Gate: cross-agent read/write attempts fail for all ten agents; shared-scope reads require explicit owner grants; revocation takes effect.

### P1-B-04 — Shared memory synchronization
- Define transactionally consistent shared workflow/team/timeline access across workers.
- Add conflict handling and deterministic append/supersession semantics; avoid last-write-wins data loss.
- Gate: multi-connection tests prove visibility, isolation and conflict behavior.

### P1-B-05 — Backup and restore
- Add consistent database backup/snapshot procedures and restore validation, including grants, records, schema version and integrity checks.
- Document local backup destinations and optional off-device backup separately; never claim off-site backup unless verified.
- Gate: restore into a clean database, corruption detection, idempotent recovery and restart recovery tests pass.

### P1-B-06 — Security and reliability
- Review secret filtering, identity boundaries, SQL parameterization, auditability, retention and error handling.
- Add tests for malformed/corrupt snapshots, unauthorized access, migration checksum drift, interrupted writes and concurrent access.
- Gate: security and reliability tests pass without weakening existing controls.

### P1-B-07 — Final acceptance and integration
- Run focused and full test suites plus available database integration tests.
- Record exact commit, commands, results, limitations and unresolved blockers.
- Prepare a draft PR and merge only after required checks and acceptance gates; deployment and real-device acceptance remain separate.

## Current status register

| Work item | Status | Evidence required next |
|---|---|---|
| P1-B-01 Architecture/contracts | COMPLETE (source inventory + contract documented) | Existing API, schema, migration, callers and focused tests inspected; four scopes and additive SQLite compatibility retained |
| P1-B-02 PostgreSQL | IMPLEMENTED; INTEGRATION CI VERIFIED | PostgreSQL adapter, checksum migrations, advisory-locked initialization, psycopg driver, separate AgentExecutor memory connection, and enforced `sslmode=verify-full` for remote hosts; production DSN/CA bootstrap and operations acceptance remain |
| P1-B-03 Isolation | IMPLEMENTED; CI VERIFIED | Ten-agent private-memory isolation matrix, owner-only shared grants/revocation, access audit, private recall/write and owner-granted TEAM/TIMELINE context in AgentExecutor; runtime revocation test passed |
| P1-B-04 Synchronization | FOUNDATION IMPLEMENTED; CI VERIFIED | PostgreSQL cross-connection visibility, advisory-locked concurrent initialization and concurrent append tests; operational multi-host/network soak and recovery still pending |
| P1-B-05 Backup/restore | IMPLEMENTED; COMPOSE SIDECAR CONFIGURED; HOST ACCEPTANCE PENDING | Consistent snapshots, atomic owner-only local backup files, restore CLI, 14-snapshot retention, newest-snapshot freshness/full-restore healthcheck, SQLite and PostgreSQL paths; sidecar not yet started on owner PC; off-device backup/drills pending |
| P1-B-06 Security/reliability | PARTIAL; READ AUDIT IMPLEMENTED; STATIC SCANS VERIFIED | Secret-field rejection, checksum-pinned migrations v1-v3, owner-only grants/revokes, payload-free allowed/denied/error read-attempt audit, Bandit clean, pip-audit clean with one documented temporary upstream Pillow advisory exception; non-destructive retention preview implemented; owner-approved retention period and destructive deletion workflow remain pending; full threat review pending |
| P1-B-07 Acceptance/integration | WORKER/COMPOSE/PREFLIGHT/READ AUDIT IMPLEMENTED; EXACT CI PENDING | Previous code run `51411534353` passed 142 focused and 518 full-suite tests, PostgreSQL 16, startup preflight, read-audit migration v3, worker acceptance, Compose config, Bandit and pip-audit; latest storage-error audit test and exact-head full regression are queued. Live host/backup gates remain |

## Non-negotiable constraints

- No paid database, hosted service, API, subscription or purchase without separate explicit owner approval. Prefer local/free test infrastructure.
- Never store passwords, API keys, OAuth tokens or raw secrets in memory.
- Memory cannot approve content, bypass owner approval, grant tool privileges or authorize publishing.
- Do not merge, deploy or claim completion without exact-head verification and acceptance evidence.
- Maintain the project's Complete / Incomplete / In Progress / Blocked status vocabulary.

## Engineering log — 2026-12-23

- Added `MemoryStore.revoke_read`: only the owner can revoke a WORKFLOW, TEAM or TIMELINE role grant; AGENT memory cannot be revoked through shared grants; missing grants return `False` (idempotent); successful deletion returns `True`.
- Added four focused tests for immediate revocation, non-owner denial, private-scope rejection and idempotency.
- Added `.github/workflows/p1b-memory.yml` to run focused memory tests, full pytest regression and Python compilation on the P1-B branch.
- The repository's existing `tests.yml` does not trigger on this feature branch, so the dedicated workflow was added.
- Local execution is not yet verified: the available container could not resolve github.com for cloning, and GitHub Actions has not yet reported a run. Do not mark P1-B-03 complete until the focused and full suites pass.

## Engineering log — 2026-12-23 (continued)

- PostgreSQL shared-memory adapter is integrated into `AgentExecutor` through an optional dedicated `memory_connection`, so newsroom task state can remain local SQLite while memory uses shared PostgreSQL.
- Agent runtime now recalls the last ten records from its own private namespace and appends completion/failure metadata to that namespace. Recalled memory is explicitly treated as untrusted context, not instructions.
- Agent runtime reads TEAM and TIMELINE only when the owner has granted that agent's canonical role ID. Shared grant revocation is checked on each execution, so a revoked role no longer receives the shared context.
- Snapshot format v2 contains records, grants and shared-access audit events; restore accepts legacy v1 snapshots, validates v2 audit metadata, and uses portable conflict handling for SQLite and PostgreSQL.
- Added operational guidance at `docs/MEMORY_STORAGE_OPERATIONS.md`.
- CI run `51401736948` on commit `bdb30d873acb0d5509c40879e5e3671c58812502`: focused memory tests passed (123); full project regression passed (486 passed, 4 skipped); Python compilation passed. The run includes PostgreSQL 16 service integration.
- Remaining limits: no production PostgreSQL DSN has been configured or verified; no scheduled/off-device backup, encryption-at-rest, retention scheduler, disaster-recovery drill, multi-host soak, or live worker integration test has been accepted. The existing runtime worker does not yet construct `AgentExecutor`; this branch proves the memory-aware AgentExecutor path, not end-to-end newsroom-worker activation.

- Final AgentExecutor shared-memory revocation gate passed in GitHub Actions run `51401761480` on `1db52aa08d31326efe7dc897ec27906ac7cfb2f6`: 123 focused memory tests passed; 486 full-suite tests passed, 4 skipped; compilation passed. This verifies that owner revocation removes shared TEAM context on the next agent execution.

- Added `scripts/backup_memory.py` for owner-scheduled local snapshot creation and additive restore. Snapshot export now uses one consistent read transaction; backup files are written atomically with owner-only POSIX permissions and the local backup folder is git-ignored. The OS schedule itself is not installed.
- Security CI run `51403396783`: Bandit passed; pip-audit passed with only the documented temporary ignore for `GHSA-rr9w-vmjp-9cg9`. Pillow 13.0.0 remains the latest published release on 2026-12-23; upstream 13.1.0 is scheduled for 2027-01-02 and contains the fix. The app has no direct ImageMath call; CI enforces that no direct call is introduced. Remove the exception once the fixed release is available.

- P1-B pull request opened as Draft: [PR #35](https://github.com/docinfo00001-ui/Planet-Today/pull/35), base `feat/agent-memory-skill-foundation`, head `c844eed702d824a6db51e16d342b53486368e3ef`.
- Production worker integration is now implemented on the P1-B branch: `scripts/runtime_worker.py` registers a reserved `agent.execute` queue handler that initializes the ten canonical contracts, constructs AgentExecutor with the shared capability broker, and persists agent-private/workflow/timeline memory. Unknown agents fail closed; all agent results explicitly retain `NOT_PUBLISHED` and owner-approval-required metadata.
- The worker defaults to the existing durable local SQLite memory database, and optionally accepts `PLANET_TODAY_MEMORY_DATABASE_URL` for a separate file-backed SQLite or PostgreSQL memory store. The newsroom task queue and workflow state remain SQLite; a PostgreSQL memory DSN alone is not represented as multi-host queue support. Ephemeral memory URLs are rejected.
- Added acceptance tests for repeated private-memory recall, unknown-agent rejection, isolated durable memory DB, ephemeral DB rejection, and PostgreSQL worker routing (the latter runs when the CI PostgreSQL DSN is available). The latest full acceptance result for these new tests is pending.
- Final PR-head push run `51403594930` and pull-request run `51403654337` both passed: 130 focused memory tests, 494 full regression tests, Python compilation, PostgreSQL 16 integration, Bandit and pip-audit (with the one documented temporary Pillow advisory exception).
- P1-B code/CI acceptance is verified. Do not mark the full workstream Complete until the production PostgreSQL bootstrap, production worker integration, owner-scheduled backup, off-device/restore drills and remaining security/retention gates are verified.

- Production runtime worker now supports reserved `agent.execute` tasks through AgentExecutor. CI verified all ten canonical roles, private-memory recall across tasks, owner-granted shared memory and revocation, separate SQLite memory storage, and PostgreSQL memory routing.
- The worker preserves owner-disabled agent state during canonical registration and rejects execution before calling the model. A separate worker acceptance test verifies the disabled state is not reset.
- The Compose backup sidecar now snapshots separate memory DSNs daily, retains 14 memory snapshots, and checks the latest snapshot's freshness and full restore integrity. The PostgreSQL backup CLI and retention tests are added; exact-head CI remains pending.
- The existing `draft_selected_brief` production stage now runs the canonical `scriptwriter` role through AgentExecutor. It feeds the writer's private and owner-granted memory into the bilingual script prompt as explicitly untrusted context, keeps source-backed script validation and editorial approval gates, and records only the agent run ID in the shared draft analysis (private memory is not copied into the draft).

- Exact application-code head `526b7e396cb263bbd84c688f10a4ecb76feffa3c`: CI run `51409369176` passed 134 focused memory tests and 508 full regression tests. The PostgreSQL worker routing and memory-backup CLI integration tests ran with the CI PostgreSQL 16 service. Compose config, Bandit, pip-audit and Python compilation passed; the single temporary Pillow advisory exception remains documented.
- Scheduled script drafting now uses the scriptwriter AgentExecutor. The script prompt receives private and owner-granted memory as untrusted context, while the shared draft record stores only the agent run ID and does not copy private memory. The existing two LLM calls are preserved; no extra model call is added.

- Latest application-code acceptance commit `e14a881be5ef9da9a6bbd9d134fdcf8ca249fcc4`: run `51410099175` passed 135 focused memory tests and 509 full regression tests. This includes the PostgreSQL memory backup CLI, verify-before-prune retention gate, all ten agent roles, shared-memory revocation, scriptwriter AgentExecutor integration and private-memory isolation. Bandit, pip-audit, Compose validation and compilation passed.

- Exact current branch head `f0e631acc7633f19bbe15ee79e853eb54910217b`: GitHub Actions PR run `51410534257` passed 135 focused memory tests, 509 full regression tests, PostgreSQL 16 integration, Docker Compose validation, worker acceptance, Bandit, pip-audit and Python compilation.

- Added migration v3 `memory_read_audit`: successful, denied and storage-error reads through `read_authorized`, `get_agent_memory` and privileged `list_scope` are audited with scope/namespace, requester ID/role, outcome/reason, count and timestamp—never payload. Snapshot format v3 carries this audit history and restore remains backward-compatible with v1/v2. Exact-head CI is pending.


## Engineering log — 2026-12-23 (production backend bootstrap)

- Added `validate_memory_backend_startup()` to the runtime worker. When `PLANET_TODAY_MEMORY_DATABASE_URL` is configured, startup now opens the durable memory store (thereby applying migrations), executes `SELECT 1`, and closes the validation connection before the work loop. A connectivity or migration failure now fails startup instead of waiting for the first agent task.
- Added tests for successful PostgreSQL-style preflight and connection closure, and for fail-fast behavior when the configured store is unavailable. Tests were added before implementation (test-first sequence); a local RED run was unavailable in this environment, so CI must provide the first executable verification.
- Added the optional DSN to `.env.example` and updated storage operations documentation for migration v3 read-attempt auditing and startup preflight behavior.
- Implementation commit: `c0632132a8aa14b21e9d8632ec7ba8b172fbc96c`. Exact commit push run `51411512461` was queued at last check; later documentation commits followed. The latest branch head must receive a fresh exact-head CI run before acceptance.
- No production DSN was supplied or configured; no owner-PC PostgreSQL or Compose run has been performed. This is implementation only, not production bootstrap acceptance.


## PC/Android engineering and retention preparation — 2026-12-23

- Windows setup now has a secure `-InitializeEnvironment` path for creating the required local dashboard password file; setup and operator documentation covers startup task, private Tailscale Serve, Android Chrome access and recovery. Device acceptance remains deferred.
- Added `scripts.inspect_memory_retention` as a non-destructive, aggregate-only preview for old UNVERIFIED leaf records. It preserves validated/approved/system records and superseded history; no records or audit rows are deleted. Owner retention policy and destructive purge design remain intentionally pending.
- New remote-access and retention tests are part of the latest exact-head CI gate; no local PowerShell/Windows or Android execution is claimed.

- Added `scripts/inspect_memory_retention.py` as a read-only dry-run report. It counts only old UNVERIFIED leaf records by scope, never prints payloads, preserves owner-approved records and superseded history, and reports zero deletions. Any purge remains a separate owner-approved workflow.


## Preliminary threat review and current verification boundary — 2026-12-23

- Added `docs/P1B_THREAT_REVIEW.md` with repository-level threat/control/residual-risk mapping. It explicitly distinguishes code review from penetration testing and lists open controls: PostgreSQL TLS verification, persistent login throttling, tamper-evident/off-host audit, owner-approved retention/deletion, encrypted off-device backup and real host/device acceptance.
- Added `scripts.inspect_memory_retention` and tests. The tool is strictly dry-run, reports aggregate counts for old UNVERIFIED leaf records, preserves superseded history and validated/approved/system records, and never deletes audit or memory rows.
- Hardened `connect_memory_store` to reject `:memory:` and `file::memory:` URLs directly; test-first regression coverage added.
- PC/Android secure environment initialization and handover documentation are prepared; no physical PC/Android operation has been performed.
- CI failure at run `51412810782` was a sequencing failure: the retention test was pushed before its imported script existed on that commit. The script followed in commit `fab9cf2`; later exact-head runs must confirm the corrected sequence and current code. Do not count the failed run as a code regression until the subsequent run is inspected.
- Current branch head is being tracked via PR #35; only the latest exact-head completed green run can be used as acceptance evidence.


## Encrypted backup and audit hardening — 2026-12-23

- CI run `51415343005` on head `70a5ff9a2ff178e61f6fa7d1ed321b79e980cbda`: full regression and runtime-worker acceptance passed; Bandit failed on dynamic SQL construction in the new audit exporter. The query now uses two fixed allowlisted SQL statements; no suppression or Bandit ignore was added.
- Added `scripts/encrypt_backup.py`: streaming AES-256-GCM file encryption/decryption, random nonce, authenticated header/tag, atomic output, wrong-key/tamper/truncation rejection, and a 32-byte externally supplied key. Added the maintained `cryptography` runtime dependency.
- Added `scripts/prepare_offsite_backup.py`: encrypts local database and optional separate-memory snapshots to an owner-selected destination, decrypt-verifies each artifact and SHA-256 equality, retains up to 14 encrypted snapshots per source category only after successful verification, never deletes source snapshots, and never uploads data.
- Added freshness/authentication healthcheck for each required encrypted backup category. Docker Compose backup sidecar has an opt-in daily off-device copy mode; it remains disabled by default. The host destination is bind-mounted and must be a real sync/network/removable destination, not the default local staging folder.
- Added tests for round-trip, wrong key, tamper, truncated format, empty source retention, source preservation, per-category retention and category-specific healthcheck. CI now runs these with the focused memory tests and scans the new scripts with Bandit.
- Added operator instructions to `docs/MEMORY_STORAGE_OPERATIONS.md`, `docs/REMOTE_CONTROL_SETUP.md`, and `.env.example`. Key material must remain outside source control and the backup destination; temporary plaintext verification is created in the OS temp directory, not in the synced folder.
- Latest exact-head CI is queued/pending at the time of this entry. The new encryption and audit changes are **implemented but not yet CI-accepted**. No key has been generated or saved, no destination configured, no cloud account connected, and no separate-device restore performed. Actual off-device acceptance remains incomplete until the owner configures the destination and completes a restore drill.
