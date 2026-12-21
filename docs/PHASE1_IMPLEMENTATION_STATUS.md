# Phase 1 — Implementation Evidence Register

**Branch:** `feat/agent-memory-skill-foundation`  
**Scope:** Foundation & Agent Core  
**Evidence rule:** A source file or specification is not production acceptance. Status is limited to what is implemented and tested.

## Implemented foundations

| Capability | Implementation | Evidence / boundary |
|---|---|---|
| Private control panel foundation | `app.py` | Streamlit dashboard has a password gate and private review/production surfaces; this is not multi-user RBAC or a completed PWA |
| Local CPU worker foundation | `docker-compose.yml`, `scripts/runtime_worker.py`, `docs/PRODUCTION_OPERATIONS_RUNBOOK.md` | Local worker, durable SQLite queue, healthcheck, heartbeat and operator start/stop guidance exist; a real PC restart/soak test remains external |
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
9. Hosted CPU runtime provisioning, quota/sleep/uptime validation, browser access while the owner's PC is off, and local-to-hosted worker relocation acceptance.

## Explicit non-claims

- Ten registered roles are **not** ten autonomous AI agents yet.
- A provider card is not a live provider integration.
- A library entry is not proof that a license was independently verified.
- Metadata-only library registration does not install or execute code.
- SQLite single-node persistence does not prove multi-worker/cloud durability.
- A checksummed JSON snapshot does not provide encryption, off-site storage, signing or disaster recovery by itself.
- No PR merge, production deployment, cloud provisioning, YouTube upload or public publication is implied.
