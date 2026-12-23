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
9. Secure remote Android/browser access from an external network, remote newsroom job control and review, private PC administration, real-device authentication/security checks, PC sleep prevention while enabled, and safe job recovery after PC restart. Hosted CPU runtime while the PC is off is explicitly NOT required by the owner's approved operating model.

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


## P1-A incremental implementation — supervised pipeline orchestration (2026-12-22)

A new `src/planet_today/agent_orchestrator.py` module now provides an explicit bounded sequence runner over the existing canonical AgentExecutor and Supervisor:
- Validates the complete step list and all agent identities/enabled states before task creation.
- Creates and advances a durable task through `REQUESTED → PLANNED → READY → RUNNING`.
- Executes each step only through its persisted agent contract and existing executor.
- Creates, accepts and completes durable handoffs between consecutive agents, with idempotency keys and input/output hashes.
- On an accepted handoff failure, records the failure and marks the task FAILED; on a first-stage failure, marks the task FAILED.
- Successful pipelines stop at `REVIEW_REQUIRED`, explicitly require owner review, and return `publication_permitted: false`.

Acceptance tests were added in `tests/test_agent_orchestrator.py` for successful two-agent execution, durable handoff and review stop, failure propagation, and invalid input rejection.

**Verification boundary:** source and tests are committed on `feat/p1a-supervisor-orchestration`. The GitHub Actions API currently returns no workflow runs for this branch's exact head, so the new tests have NOT been executed in CI and this increment is NOT verified/accepted. Do not mark P1-A complete. The existing base branch's prior Python Tests and Parallel Audit Team PASS do not verify this new commit. The P1-A PR remains draft and unmerged pending exact-head tests, parallel audit, review of any findings, and end-to-end acceptance.

## P1-A verification update — dependency audit remediation (2026-12-22)

- Exact source head `41c9ce295cd0436f44f2564dc35316d713e4e95a`: Python Tests workflow passed (including the full automated test suite, deployment manifest/image checks, and Streamlit startup smoke test). Parallel Audit Team reliability, deployment, and code-quality lanes passed; the security lane failed because the resolved transitive Pillow 13.0.0 was affected by CVE-2026-137940.
- Remediation committed on this branch: `requirements.txt` now explicitly requires `Pillow>=13.1.0,<14.0`, the first upstream fixed version for CVE-2026-137940.
- Remediation head: `277131754eb5f818c07eb0e5248bd673fc3af61b`. Exact-head CI and parallel audit rerun are pending; do not mark the remediation verified until they complete.
- PR #33 remains Draft and unmerged. No production deployment or external publishing is authorized by this work.

## Security audit correction — Pillow upstream patch unavailable (2026-12-22)

The first remediation attempt added `Pillow>=13.1.0`, based on the advisory's stated fixed version. Exact-head CI then proved that the configured package index currently exposes Pillow only through 13.0.0, so the dependency cannot be installed. The pin was reverted; no un-installable dependency constraint is retained.

The Parallel Audit Team's prior security finding remains open: the transitive Pillow 13.0.0 package is flagged for CVE-2026-137940. The advisory describes a crash path involving ImageMath integer divide/modulo operations; the repository's current production pipeline does not intentionally use Pillow ImageMath. This is a compensating-control observation, not a patch or a clean audit. Do not suppress/ignore the finding or mark security PASS until an installable upstream fix is available and verified, or the owner explicitly accepts a documented exception.

The failed remediation attempt also showed Python Tests, Reliability and Deployment cannot install the unavailable version constraint; the constraint has now been removed. Re-run exact-head checks after this correction. P1-A remains IN PROGRESS / acceptance incomplete until CI evidence and end-to-end integration are complete.

## P1-A orchestration hardening update (2026-12-22)

- The pipeline now supports explicit `input_from_previous` mappings: selected fields from a completed agent's validated output are copied into the next agent's input. The final input hash is recorded in the step result and durable handoff payload; raw prompt/output content is not copied into the handoff record.
- Added an acceptance test for actual prior-agent output transfer between Research and Scriptwriter, plus a full ten-role pipeline test that requires nine completed durable handoffs and stops at `REVIEW_REQUIRED`.
- Existing evaluation coverage includes all ten canonical roles earning FOUNDATION only from three passing contract fixtures each; higher tiers require repeated independent suites. This is fixture-based proficiency evidence, not proof of live production skill.
- Current integration boundary: the orchestrator is a tested Python service module; a user-facing Streamlit control to launch arbitrary agent pipelines has not yet been wired. Do not claim the newsroom UI invokes the new pipeline until that integration is implemented and verified.
- Exact-current-head CI is required for the latest changes. The Pillow CVE finding remains an open upstream dependency blocker; do not suppress it or mark the parallel security audit PASS without an installable upstream fix or owner-accepted exception.

## P1-A Supervisor UI integration (2026-12-22)

- Added a fifth Streamlit tab, **Supervisor**, with the ten canonical roles, an explicit JSON pipeline editor, validated input_from_previous mappings, and persisted Supervisor task/handoff records.
- The console attaches an empty tool registry; unconfigured tool capabilities fail closed. It cannot publish or perform external writes.
- A model run requires the operator to confirm the configured provider is within its free allowance. No model call is made merely by opening the tab.
- Latest UI code commit: 52967927c69cef3f32e84474f3ad963fb051ef02.
- Added parser tests before the helper implementation. Exact-head Python Tests and production startup smoke checks must pass before UI integration is marked verified.
- P1-A acceptance excludes the independent Pillow CVE issue from the P1-A implementation gate; that security finding remains tracked under P1-D and must not be described as resolved.
- Supervisor UI default pipeline intentionally runs Research only. Adding scriptwriting or later roles requires the operator to supply the relevant approval evidence and contract-valid input; the UI does not pre-fill a false editorial approval.

## Pillow advisory status correction (2026-12-22)

GitHub Advisory Database now lists CVE-2026-137940 as affected Pillow <=13.0.0 with **no patched package versions** published. Upstream has merged source fix commit f1d7ae17507a9131ee5f7599dd045a6ef4d40e08, but no fixed PyPI release is listed yet. A source-control pin would still report the vulnerable upstream package version and would require a custom build/release process, so no such unverified override was added. Keep this finding open under P1-D until a fixed upstream package is published and CI verifies it.
- Expanded proficiency verification: a contract-fixture acceptance test now exercises all ten canonical roles through Foundation, Professional, and Expert using three independent 20-case suites per role. Exact-head CI must confirm this test before P1-A is marked complete.


## P1-A final automated acceptance — 2026-12-22

**Status: COMPLETE — repository implementation and automated CI acceptance.** This supersedes earlier P1-A notes above that say exact-head checks, the Supervisor UI, or production-image smoke tests are pending.

- Accepted implementation/test source commit: `75e21831d1273a4b9dd6b260b6c690c7b5851512`. The current PR head `66c1915192d30e8880cd43d9fb578c2fa1841516` adds documentation-only updates after that tested code commit.
- Python Tests run `51156516015`: job **SUCCESS**. Automated tests, production deployment manifest/image build, installed-package import smoke test, and Streamlit app startup smoke test all completed successfully.
- Parallel Audit Team run `51156515954`: reliability/full regression **PASS**; Python compile/code-quality **PASS**; deployment Compose/security-invariant validation and production image build **PASS**.
- The all-ten-role Foundation/Professional/Expert proficiency fixture test is included in the accepted automated test run. Ten-role orchestration exercises nine durable handoffs and ends at `REVIEW_REQUIRED`; owner review remains mandatory and publication permission remains false.
- Supervisor Streamlit tab and pipeline JSON validation are included in the tested source. The UI does not invoke a model on tab open; it requires a free-allowance confirmation before model inference and fails closed when tool adapters are unavailable.
- No live provider inference was run in this acceptance cycle, to avoid any possibility of unapproved paid usage. Therefore this is code/automated acceptance, not evidence of a live external provider session.
- **Separate P1-D issue remains OPEN:** Parallel Audit security/dependency lane failed on transitive Pillow 13.0.0 / CVE-2026-137940. The advisory has no patched package release at this time. This finding is not suppressed and does not change the P1-A orchestration test results.
- PR #33 remains Draft/open/unmerged and stacked on PR #32. No merge, production deployment, external publishing, or YouTube upload was performed.

Evidence:
- Python Tests: https://github.com/docinfo00001-ui/Planet-Today/actions/runs/51156516015
- Parallel Audit Team: https://github.com/docinfo00001-ui/Planet-Today/actions/runs/51156515954
- PR #33: https://github.com/docinfo00001-ui/Planet-Today/pull/33
