# Phase 1 — Implementation Evidence Register

**Branch:** `feat/agent-memory-skill-foundation`  
**Scope:** Foundation & Agent Core  
**Evidence rule:** A source file or specification is not production acceptance. Status is limited to what is implemented and tested.

## Implemented foundations

| Capability | Implementation | Evidence / boundary |
|---|---|---|
| Private control panel foundation | `app.py` | Streamlit dashboard has a password gate and private review/production surfaces; this is not multi-user RBAC or a completed PWA |
| Local PC-powered worker foundation | `docker-compose.yml`, `scripts/runtime_worker.py`, `docs/PRODUCTION_OPERATIONS_RUNBOOK.md` | Local worker, durable SQLite queue, healthcheck, heartbeat and operator start/stop guidance exist; actual host sleep policy, restart/resume and long-run soak tests remain external |
| Runtime observability foundation | `runtime_queue.py`, worker healthcheck and runbook | Queue status, failed/expired lease counts, worker heartbeat, container health and operational logs exist; central metrics/tracing/alert delivery are not complete |
| Core database migration ledger | `src/planet_today/database.py` | Baseline schema migration has a version, SHA-256 checksum and applied timestamp; changed migration content is rejected |
| Ten canonical newsroom roles | `src/planet_today/agent_catalog.py` | Stable IDs, mandates and canonical definitions for all ten roles |
| Durable role registration | Existing Supervisor + `agent_catalog.py` | Persists through the existing SQLite `agents` table; registration is idempotent and rejects role drift |
| Ten execution contracts | `agent_contracts` table | Versioned JSON contracts define input/output expectations, allowed tool capability names, forbidden actions, memory scopes and mandatory gates |
| Bounded agent executor | `src/planet_today/agent_runtime.py` | Validates contract inputs/outputs, enforces tool allow-lists and a bounded single tool round, blocks external/publication side effects, and records hashes/status rather than raw prompts/results |
| Evidence-based proficiency evaluation | `src/planet_today/agent_evaluation.py` | Appends versioned case-level evidence, score breakdown, next training needs and earned Foundation/Professional/Expert levels; deterministic contract fixtures now cover all ten roles, while professional role-specific suites and repeated proficiency gates remain pending |
| Agent private memory | `src/planet_today/memory_store.py` | Namespace bound to agent ID; agent-facing write/read methods bind identity to its own namespace |
| Workflow/team/timeline memory | `memory_store.py` | Separate durable SQLite namespaces; shared reads require explicit owner-granted role access; administrative scope listing requires owner/service identity |
| Memory provenance and history | `memory_records` | Stable IDs, UTC timestamps, creator, provenance, trust status, schema version and append-only superseding records |
| Memory secret safeguards | `memory_store.py` | Rejects sensitive field names and common token/private-key-shaped values; this is defense-in-depth, not a substitute for secret scanning |
| Memory snapshot | `export_snapshot` / `restore_snapshot` | Canonical JSON checksum detects accidental corruption; it is not a cryptographic signature or identity proof |
| Separate Skill Library | `src/planet_today/library_catalog.py` | Searchable metadata-only SKILL registry, version, source, license state/evidence, role compatibility, prerequisites, dependencies, review/security/test status |
| Separate Tool Library | `library_catalog.py` | Separate TOOL kind with platform/runtime, permission scope, network/data behavior and fallback fields |
| Activation gate | `LibraryCatalog.activate` | Requires open-source status, license evidence, security review and passed tests; catalogue never downloads or executes packages |
| Provider cards | `src/planet_today/provider_catalog.py` | Hosted/commercial providers are separate from open-source tools; records official docs, auth reference, schemas, languages, limits, pricing/quota, licensing, retry/timeout/idempotency, privacy and test evidence |

## Remaining before Phase 1 acceptance

1. Independent verification of every library license, maintainer, version/commit and security status; populate curated entries.
2. Sandboxed dependency installation, malware/dependency scanning, runtime permissions and rollback for tool activation.
3. Production tool-handler adapters with explicit permission scopes, bounded timeouts, retries, idempotency, cancellation, inter-agent handoffs and owner-gated write actions.
4. Role-specific training fixtures, proficiency evaluations, score history and fail-closed deployment gates.
5. PostgreSQL-backed multi-worker memory/queue service, migrations, local/cloud synchronization and conflict recovery.
6. Operational backup/restore drills, retention/deletion administration, audit export and recovery after worker relocation.
7. Clean-install, authentication/authorization, Android/browser UI, local CPU worker and hosted CPU worker acceptance.
8. Full per-user authentication/RBAC, TLS/reverse-proxy verification, secret-manager integration, security review, central metrics/tracing/alerting, and linked acceptance evidence for every P1 work package.
9. **Remote-access engineering:** Windows setup/stop/start/verify script, private Tailscale Serve design, loopback-only Compose ingress, secure `.env` initialization with owner/SYSTEM-only ACL, owner-logon startup task, Android Chrome workflow and recovery/runbook are implemented and have repository tests. **Real-device acceptance remains pending:** install/sign-in, actual tailnet URL, mobile-data test, password/access checks, restart/recovery, and Android disconnect behavior. Do not enable automatic sleep-prevention; owner chooses Windows power settings when needed. Hosted CPU runtime while the PC is off is explicitly NOT required by the owner's approved operating model.

## Explicit non-claims

- Ten registered roles are **not** ten autonomous AI agents yet.
- A provider card is not a live provider integration.
- A library entry is not proof that a license was independently verified.
- Metadata-only library registration does not install or execute code.
- SQLite single-node persistence does not prove multi-worker/cloud durability.
- A checksummed JSON snapshot does not provide encryption, off-site storage, signing or disaster recovery by itself.
- No PR merge, production deployment, cloud provisioning, YouTube upload or public publication is implied.


## New owner requirement recorded — personal kits + universal library discovery

**Requirement:** Every agent must have its own role-specific Personal Skill Kit and Personal Tool Kit sufficient for routine end-to-end responsibilities. Every agent must additionally be able to discover/search the full shared Open-source Skill Library and Open-source Tool Library, request compatible capabilities as needed, and compose multiple approved skills/tools to complete advanced multi-step work. The central policy broker—not a permanent role-name allow-list—governs execution using least privilege, risk, data/network scope, sandbox/test/license/security gates, quotas, timeouts, retries, idempotency, cancellation, audit, revocation and rollback.

**Implementation status: NOT YET IMPLEMENTED / acceptance pending.** The current LibraryCatalog is metadata-only and the current AgentExecutor enforces static role-contract tool-name allow-lists. This does not yet satisfy universal shared-library discovery, per-agent executable kits, dynamic capability requests, sandbox installation/execution, or advanced multi-step composition. The new policy and curriculum requirements are documented; do not mark them complete until implementation and tests prove each gate.

Acceptance tests must prove:
1. Each of the ten agents has a distinct versioned personal skill kit and tool kit with role-specific validated fixtures.
2. All ten agents can search all shared catalogue entries, including entries outside their initial role mapping.
3. Agents can request an otherwise unlisted compatible capability; the broker makes an auditable allow/deny decision using task and risk policy.
4. Unreviewed, unlicensed, vulnerable, incompatible, or untested entries cannot execute.
5. Approved tools run sandboxed with least privilege, resource limits, timeouts, retry/idempotency/cancellation behavior and revocation.
6. Multi-skill/tool plans complete representative advanced role scenarios with intermediate artifact validation and evidence-backed handoffs.
7. Owner approval remains exact-artifact-bound for external writes and publication; no agent can self-approve or elevate privileges.


## Incremental engineering update — 2026-12-21

The following implementation foundations have now been added on
`feat/agent-memory-skill-foundation`:

- `src/planet_today/capability_broker.py`: shared Tool Library discovery across role boundaries, owner-granted permission scopes, fail-closed checks for inactive/unregistered tools, secret-shaped input/output rejection, and task-linked allow/deny audit events.
- `src/planet_today/agent_runtime.py`: optional broker integration for model-requested tools outside the static role contract list. Existing role-contract tools remain supported.
- `src/planet_today/library_catalog.py`: per-agent Personal Skill/Tool Kit records with pinned library versions and owner-only assignment.
- Tests added for cross-role shared discovery, scoped grants, self-elevation denial, revoked tool denial, publication side-effect blocking, personal-kit version pinning, and runtime broker routing.

**Status remains PARTIAL / NOT PRODUCTION READY.** Personal kits are not yet populated with a curated, verified baseline for all ten agents. Shared discovery currently exposes active tools with trusted registered adapters; the broker is not yet a complete policy decision service. Outstanding work includes exact immutable library-entry/version binding in grants, data-classification and task-risk evaluation, quotas/resource budgets, sandbox isolation, timeout/retry/idempotency/cancellation, formal grant/revocation APIs, durable migration integration, production identity/RBAC, signed audit integrity, and end-to-end multi-agent handoff tests.

The CI run for the preceding broker/personal-kit revision reported the automated test step successful; deployment image validation and smoke tests were still running at the time of this update. The subsequent runtime-routing test change is awaiting its own full CI evidence. Do not promote any P1 package to COMPLETE until the full acceptance matrix passes.


## New owner-approved operating requirement — Android full remote control + PC-powered newsroom

**Owner instruction (2026-12-21):** The owner must be able to fully operate and remotely control the newsroom PC/server from an Android phone or any supported browser from anywhere, without sitting in front of the PC. The PC itself runs the newsroom continuously while powered on, awake and connected. When the PC is shut down, 24/7 processing is not required; jobs must remain durable and recover safely when the PC starts again. No hosted/cloud 24/7 worker is required for this acceptance target.

Required production behavior:
- Mobile-first secure browser control panel, with optional PWA install and no separate mobile backend.
- Remote login and owner controls for agent/workflow status, queue, start/pause/resume/stop/retry, settings, logs, health, output packages, review and exact-artifact approve/reject.
- Closing the phone browser or losing the phone session must not stop jobs running on the PC.
- Secure external-network access via a private authenticated tunnel/network; no public unauthenticated admin endpoints and no exposed raw RDP/VNC/SSH ports.
- A least-privilege remote PC administration route for maintenance, diagnostics and recovery when app-level controls are insufficient.
- PC power policy must keep the host awake while newsroom operation is enabled, while respecting explicit owner shutdown/stop commands.
- Durable queue and state must survive worker/service/PC restart; jobs resume idempotently without duplicate publishing or lost approval state.
- Verify on the actual owner Android phone and PC, including mobile browser, external-network access, authentication, session expiry, remote controls, PC restart, and security exposure checks.

**Status: REQUIREMENT ACCEPTED; implementation and real-device deployment NOT YET VERIFIED.** This replaces the previous assumption that PC-off 24/7 hosted operation is required for Phase 1. Hosted/cloud failover is optional future expansion, not a blocker for this owner-approved target.

## Owner authorization for implementation and merge

The owner explicitly authorized MAC to create and implement the complete system, perform the required engineering and production-readiness work, and merge project changes where appropriate. This authorizes repository changes and merge after engineering checks; it does not grant permission to spend money, purchase subscriptions/hardware, expose services publicly, or publish content to YouTube. Keep all external side effects least-privilege and ask only when a genuinely owner-controlled manual action or new cost/account authorization is required.

Manual actions must be listed precisely with the exact device, screen/setting, action, and verification evidence required. Do not ask the owner to perform engineering work that can be completed through the repository or automation.


## Incremental engineering update — repeated proficiency evidence gate

- Agent proficiency promotion now requires repeated evidence from distinct, versioned suites at the same tier threshold: Professional requires at least two qualifying suites (each at least 10 cases and 90%); Expert requires at least three qualifying suites (each at least 20 cases and 95%).
- A regression test covers Foundation → Professional → Expert promotion across separate suite versions.
- Source and test changes are committed on `feat/agent-memory-skill-foundation`; the branch contents were re-fetched and confirmed.
- **Verification status: PENDING.** No workflow run was returned for the newest commit during this check. Do not mark this change complete until the focused and full test workflows report success.


## Incremental engineering update — owner-reviewed Personal Kit requests (2026-12-21)

`src/planet_today/library_catalog.py` now includes a durable request queue for the two separate shared catalogues:

- Any agent can submit a SKILL or TOOL request with a query and rationale; this creates a persisted `REQUESTED` record and does not grant execution.
- The owner can inspect requests, fulfill one only with an active catalogue entry compatible with the requesting role, and pin the exact entry version into that agent's Personal Skill/Tool Kit.
- The owner can reject a request while retaining its rationale and review history.
- Request states are `REQUESTED`, `FULFILLED` and `REJECTED`; duplicate fulfillment is rejected.
- Fulfillment writes the pinned kit record and request decision in one SQLite savepoint/transaction.

Tests in `tests/test_library_catalog.py` cover fulfillment, version pinning, non-owner rejection, role mismatch, inactive entries, repeat fulfillment, owner rejection, history retention and input validation.

**Status: IMPLEMENTED; CI acceptance for latest commit `0bf1256f43306ada0ce633b9151b368f9ce99db9` is pending.** This request queue does not populate the ten agents' kits, independently verify library entries, or execute skills/tools. Those remain separate acceptance items.


## Incremental engineering update — agent-originated Personal Kit requests (2026-12-21)

`src/planet_today/agent_runtime.py` now exposes the owner-reviewed Personal Kit request queue to model-driven agents through `shared_library.request`:

- An agent submits exactly `kind`, `query` and `rationale`; the runtime binds the request to the executing canonical agent identity.
- The runtime records a durable `REQUESTED` item in the existing LibraryCatalog request queue and returns the request ID.
- A request is not an activation, capability grant, kit assignment, or permission to execute. Only the owner can later fulfill/reject it using the catalog's existing owner-only methods.
- The request tool rejects unexpected arguments, requires the capability broker, and applies the runtime secret-shaped-value guard before persistence.
- Regression tests cover request creation, identity binding, no automatic kit assignment, missing-broker denial and strict argument validation.

**Verification status: IMPLEMENTED IN SOURCE; CI for runtime-request commit `79f763a80b580579bb4795a6c8d5020aed9c3e30` has not yet returned a workflow run in the current check.** Do not mark this incremental change CI-accepted until the exact-head Python Tests and Parallel Audit Team checks complete.


## P1-B professional memory implementation — branch evidence (not merged)

Working branch: `feat/p1b-professional-memory-system`, based on `feat/agent-memory-skill-foundation`.

Implemented on the P1-B branch:
- SQLite local memory and PostgreSQL shared-memory connection adapter; PostgreSQL can be injected separately into `AgentExecutor` while newsroom task state remains SQLite.
- Ordered, checksum-pinned memory migrations v1 (four scopes) and v2 (shared-access audit); PostgreSQL schema initialization is serialized with an advisory lock.
- Agent runtime private-memory recall/write, capped to the latest ten records in model context; recalled memory is explicitly untrusted context.
- TEAM/TIMELINE context is passed only when the owner has granted the canonical agent role; owner revocation is checked on each execution.
- Ten-agent private namespace isolation matrix, shared grant/revocation tests, cross-connection visibility, parallel worker append, snapshot restore/idempotency, legacy v1 snapshot compatibility and PostgreSQL runtime integration tests.
- Snapshot v2 includes access grants and grant/revocation audit events. Checksum is for corruption detection, not a signature or encryption.

Verified CI evidence (P1-B branch):
- Commit `bdb30d873acb0d5509c40879e5e3671c58812502`: focused memory tests 123 passed; full suite 486 passed, 4 skipped; Python compilation passed, using an ephemeral PostgreSQL 16 service.
- GitHub Actions run `51401761480` on code commit `1db52aa08d31326efe7dc897ec27906ac7cfb2f6` also passed: focused memory tests 123 passed; full suite 486 passed, 4 skipped; compilation passed. This includes runtime verification that owner revocation removes TEAM context on the next agent execution. Documentation-only commits followed; final branch-head CI remains a separate check.

Still incomplete / not accepted:
- P1-B branch is not merged; no production PostgreSQL DSN has been configured or verified.
- The existing production runtime worker does not yet instantiate `AgentExecutor`; current evidence validates the memory-aware AgentExecutor path, not full newsroom worker activation.

- Added an atomic local snapshot/restore CLI at `scripts/backup_memory.py`; local backups are git-ignored and owner-only on POSIX. The OS schedule is not installed; off-device backup and disaster-recovery drills remain pending.
- Security workflow: Bandit passed; pip-audit passed with a single documented temporary allowlist for Pillow `GHSA-rr9w-vmjp-9cg9` because the fixed 13.1.0 release is not yet published. CI prevents direct ImageMath calls; remove the exception after the upstream release.
- Scheduled/off-device backup, encryption-at-rest, retention scheduling, disaster-recovery drills, multi-host network soak and production restart/recovery remain unverified.
- Full Phase 1 acceptance remains separate and is not implied by these P1-B branch tests.

- P1-B Draft PR #35: https://github.com/docinfo00001-ui/Planet-Today/pull/35 (base `feat/agent-memory-skill-foundation`, head `c844eed702d824a6db51e16d342b53486368e3ef`). Both push and pull-request CI runs passed: 130 focused tests, 494 full regression tests, compilation, PostgreSQL 16 integration, Bandit, and pip-audit with the one documented Pillow advisory exception. PR remains Draft and unmerged.

- The P1-B branch now adds a reserved `agent.execute` task type to `scripts/runtime_worker.py`. It initializes canonical role contracts and invokes `AgentExecutor` with private/shared memory and the capability broker. The default adapter registry is empty and fail-closed; trusted handlers must be explicitly injected. Agent results are marked `NOT_PUBLISHED` and retain owner approval requirements.
- The worker defaults to the durable newsroom SQLite database for memory, or accepts optional `PLANET_TODAY_MEMORY_DATABASE_URL` for a separate durable SQLite/PostgreSQL store. Queue and newsroom state remain SQLite. The focused worker-memory CI gate passed on commit `ce0f64613ae277942109c94d14f75e92ce86d5fb`; exact-head PostgreSQL routing and full regression are pending.
- The existing `draft_selected_brief` production stage now runs the canonical `scriptwriter` role through AgentExecutor. It feeds the writer's private and owner-granted memory into the bilingual script prompt as explicitly untrusted context, keeps source-backed script validation and editorial approval gates, and records only the agent run ID in the shared draft analysis (private memory is not copied into the draft).

- Exact application-code head `526b7e396cb263bbd84c688f10a4ecb76feffa3c`: GitHub Actions passed 134 focused memory tests and 508 full regression tests, PostgreSQL 16 integration (including worker memory routing and memory backup CLI), Compose validation, Bandit, pip-audit with one documented temporary Pillow exception, and Python compilation.
- The scheduled scriptwriter workflow now executes through AgentExecutor and receives private/shared memory as untrusted context. Private memory is not copied into the shared script draft; the existing LLM call count remains unchanged.

- Latest P1-B code acceptance commit `e14a881be5ef9da9a6bbd9d134fdcf8ca249fcc4`: GitHub Actions run `51410099175` passed 135 focused tests and 509 full regression tests, including PostgreSQL memory backup CLI and verify-before-prune retention. Compose validation, Bandit, pip-audit and compilation also passed. Current branch has documentation-only follow-up after this code commit.

- Exact current P1-B branch head `f0e631acc7633f19bbe15ee79e853eb54910217b`: GitHub Actions PR run `51410534257` passed 135 focused memory tests, 509 full regression tests, PostgreSQL 16 integration, Compose validation, Bandit, pip-audit and compilation.

- Memory schema migration v3 adds payload-free read-attempt audit for authorized, denied and storage-error reads through the supported private/shared/admin read APIs. Snapshot v3 carries the read ledger; restore remains compatible with v1/v2. Read-audit and snapshot-v3 acceptance tests are included.
- Runtime worker startup now validates the configured memory backend and applies/checks migrations before polling tasks; an unavailable configured backend fails fast rather than silently falling back.


## Remote PC/Android engineering checkpoint — 2026-12-23

- Windows remote setup script now includes `-InitializeEnvironment`: creates `.env` only when absent, prompts using SecureString for a 20+ character dashboard password, does not print/log the password, and restricts `.env` ACL to the current Windows identity and SYSTEM.
- `.env.example` now declares the required `PLANET_TODAY_ACCESS_PASSWORD` and optional separate memory DSN. Optional LLM key can remain blank for infrastructure-only validation.
- `docs/REMOTE_CONTROL_SETUP.md` and `docs/OWNER_OPERATOR_MANUAL_HANDOVER.md` now contain the complete future PC + Android setup/recovery sequence and explicitly defer live-device acceptance.
- Added static regression tests for secure environment initialization, loopback-only ingress, prohibited public remote access, and deferred device acceptance. These tests are awaiting the current exact-head GitHub Actions run; no Windows PowerShell execution or Android test has been performed in this environment.
