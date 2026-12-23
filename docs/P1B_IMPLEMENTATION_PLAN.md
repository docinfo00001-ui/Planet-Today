# P1-B — Professional Memory System Implementation

**Working branch:** `feat/p1b-professional-memory-system`  
**Baseline:** `feat/agent-memory-skill-foundation` at `d214c0139c7d2dcafb46e7876a2261792dc692a1`  
**Status:** IN PROGRESS — kickoff and implementation sequencing recorded; engineering changes and acceptance remain pending.  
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
| P1-B-02 PostgreSQL | NOT STARTED | Adapter, migrations and PostgreSQL integration evidence |
| P1-B-03 Isolation | IMPLEMENTED; TEST VERIFICATION PENDING | Owner-only shared grant revocation API and tests added; ten-agent identity matrix still required |
| P1-B-04 Synchronization | NOT STARTED | Multi-connection consistency/conflict tests |
| P1-B-05 Backup/restore | BASELINE EXISTS; DRILLS PENDING | Clean-target restore and corruption/recovery tests |
| P1-B-06 Security/reliability | NOT STARTED | Threat-focused tests and audit evidence |
| P1-B-07 Acceptance/integration | NOT STARTED | Full green CI and evidence report |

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
