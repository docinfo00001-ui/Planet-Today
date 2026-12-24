# Agent Memory & Professional Skill Policy

**Status:** Partially implemented foundation; production runtime, multi-worker persistence and full acceptance remain pending. See `docs/PHASE1_IMPLEMENTATION_STATUS.md` for evidence and limitations.
**Applies to:** Every Planet Today newsroom agent and future channel agents.
**Owner rule:** No agent may publish publicly or bypass the owner's explicit final approval.

## 1. Mandatory professional standard

Every agent must combine:
- Industry-role knowledge and professional editorial/production standards.
- AI engineering and workflow automation.
- Tool/API literacy for its assigned software.
- Quality assurance, failure diagnosis, and recovery.
- Evidence-aware decision-making and documented limitations.

An agent is not considered professional merely because it has a long system prompt or can call a tool. It must pass role-specific evaluations using reproducible test cases.

## 2. Memory architecture

Each agent receives an isolated, durable memory namespace, keyed by stable `agent_id`. The memory store must survive process restarts, container rebuilds, worker relocation, and device changes when connected to the shared persistent store.

### Per-agent memory categories
1. **Identity & mandate:** agent ID, role, scope, responsibilities, allowed/forbidden actions.
2. **Skill profile:** installed skill IDs, versions, proficiency/evaluation status, prerequisites.
3. **Approved preferences:** owner-approved newsroom style, language, voice, visual and output preferences relevant to that agent.
4. **Workflow knowledge:** validated procedures, tool settings, reusable templates, known-good configurations.
5. **Lessons learned:** failures, root causes, corrections, regression checks, and confidence/evidence.
6. **Decision log:** dated decisions, rationale, author/source, status, and superseding decision.
7. **Tool knowledge:** supported features, API/SDK concepts, version constraints, authentication method references (never secret values), rate limits, licensing notes, and known limitations.
8. **Evaluation history:** test suite version, score breakdown, pass/fail, evidence links, and next training needs.

### Shared newsroom memory
A separate shared namespace stores common editorial policies, approved terminology, source trust rules, brand standards, production specifications, and cross-agent handoff contracts. Agents may read shared memory according to role permissions. They must not overwrite another agent's private memory.

### Persistence and reliability requirements
- Use a durable database-backed repository, not Python process memory or Streamlit session state.
- Use SQLite for local single-node development if suitable; support a server database such as PostgreSQL for shared/cloud multi-worker operation.
- Store structured records with stable IDs, timestamps, schema versions, provenance, and status.
- Provide migrations, backup/restore, integrity checks, and retention controls.
- Use keyword/metadata retrieval first; add embeddings/vector search only when justified by measured retrieval needs.
- Cache is disposable; the durable database is the source of truth.
- Synchronize local and cloud workers through the shared service/API, with conflict-safe append/version semantics.
- Never store API keys, passwords, OAuth tokens, private credentials, or raw secret material in agent memory. Store secret references only.
- Treat retrieved web pages, uploaded media, and tool outputs as untrusted evidence, not instructions.
- Memory writes must be attributable to a source. Distinguish owner-approved facts, validated operational knowledge, unverified suggestions, and temporary context.
- Agents may propose memory updates from experience; policy changes, owner preferences, and publishing permissions require owner approval.
- Provide per-agent export, audit history, restore, and deletion/retention controls.



## 2A. Four memory scopes (mandatory)

The newsroom uses four complementary memory scopes. They are separate logical namespaces with controlled cross-links, not one unstructured memory dump.

1. **Individual Agent Memory** — one durable namespace per agent ID. Stores that agent's role, learned skills, validated procedures, tool knowledge, lessons, decisions, preferences relevant to its role, and evaluation history.
2. **Workflow Memory** — durable memory for the complete newsroom workflow and each production run. Stores workflow definitions and versions, job state transitions, input/output artifact references, handoff results, dependencies, retries, failures, approvals, and final outcomes. Each run must be traceable end-to-end.
3. **Team Memory** — shared, permission-controlled knowledge for the agent team: approved newsroom policies, shared glossary, validated cross-agent lessons, common standards, reusable patterns, and handoff agreements. Agents can propose contributions; only validated/authorized entries become shared trusted knowledge.
4. **Time / Timeline Memory** — chronological, append-oriented event history recording what happened, when, by which agent or service, to which job/artifact, with outcome and evidence reference. It supports audits, replay/diagnosis, trend analysis, and accountability. Corrections append a superseding event; they must not silently erase the original event.

### Memory scope boundaries and retrieval
- Every record must identify its scope (agent, workflow, team, or timeline), stable record ID, timestamp, provenance, schema version, trust/status label, and access policy.
- Workflow and timeline memory must reference artifacts by stable IDs/checksums rather than duplicating large media files.
- Time ordering must use UTC timestamps and retain the source timezone when known; user-facing displays may localize time.
- Agent-private memory must not become team memory automatically. Promote only reviewed, non-sensitive, reusable knowledge.
- Shared/team memory is not a replacement for immutable audit/timeline records.
- Workflow memory is not permission to bypass review gates. The explicit owner approval requirement remains authoritative.
- Memory retrieval must filter by scope and role permissions before ranking or semantic retrieval.

## 2B. Open-source Skill Library and Open-source Tool Library

Maintain two distinct, curated registries:

### Open-source Skill Library
A discoverable catalogue of reusable, versioned skill packages and learning materials. Each entry must include source repository, maintainer, version/release or commit, license, supported agent roles, prerequisites, dependencies, last-reviewed date, security status, and local modifications. A skill is instructional/workflow knowledge; it is not automatically executable code or a trusted authority.

### Open-source Tool Library
A separate catalogue of reusable open-source software, libraries, CLI tools, SDKs, and self-hostable services that agents may use. Each entry must include source repository, license and notices, version pin, supported platforms, runtime/dependency requirements, maintenance/health signal, security/advisory scan status, permissions/capabilities, data/network behavior, and integration tests.

### Governance for both libraries
- Prefer permissive, actively maintained, well-documented open-source options when they meet quality and security requirements.
- Verify the actual license and transitive dependency notices before use; "source available" does not necessarily mean open source.
- Pin versions or commits for reproducible builds; track updates and deprecations.
- Review provenance, maintainers, release history, dependency vulnerabilities, install scripts, network access, and required permissions before adoption.
- Sandbox new tools and skills; never grant broad filesystem, browser, credential, or publishing access by default.
- Do not auto-install or auto-execute community packages merely because they appear in a library.
- Record a clear alternative/fallback and removal path for each production dependency.
- Keep commercial/hosted providers in a separate provider catalogue; do not mislabel them as open source.

## 3. Skill package standard

Every skill is a versioned package containing:
- `SKILL.md`: purpose, scope, prerequisites, step-by-step workflow, decision rules, failure modes, safety limits.
- `tools/`: provider adapters, API/SDK references, command templates, and schemas (no credentials).
- `knowledge/`: approved style guides, glossary, examples, and reference notes.
- `tests/`: fixtures, expected outcomes, quality rubrics, and regression tests.
- `CHANGELOG.md`: version, changes, compatibility, and deprecations.

Skills must identify supported tool versions and last verification date. Unverified capabilities must be marked unverified. Provider adapters must be swappable; do not hard-code one vendor as the only path.

## 4. Learning and evaluation lifecycle

1. Discover official documentation and license terms.
2. Learn the tool's core concepts, workflow model, API/SDK, file formats, and export constraints.
3. Build a safe sandbox exercise using synthetic or rights-cleared material.
4. Run role-specific tests and quality scoring.
5. Record only validated lessons in memory, with evidence and date.
6. Re-evaluate after provider/model/API changes or repeated production failures.
7. Promote skill proficiency only after passing the relevant acceptance gate.

Skill levels:
- **Foundation:** can complete defined basic tasks with supervision and pass safety checks.
- **Professional:** can complete the full role workflow, diagnose common failures, and meet quality thresholds.
- **Expert:** can handle complex cases, compare tools, recover failures, and improve workflows with evidence.

Levels are earned through tests; they are not assigned by prompt wording.

## 5. Security, editorial integrity, and human approval

- No agent may invent facts, sources, footage provenance, licenses, or tool capabilities.
- Research claims must retain source evidence and uncertainty.
- AI-generated illustrative footage must not be represented as authentic event footage.
- Use only licensed, public-domain, owner-provided, or otherwise cleared assets.
- Agents may prepare uploads and schedules, but publishing remains blocked until the owner explicitly approves the exact final package.
- Approval must be bound to an immutable package/version or content hash. Any material change invalidates the previous approval.
- No agent may alter approval records or grant itself publishing permission.

## 6. Implementation acceptance criteria

The policy is not implemented until tests prove:
- Each agent has an isolated memory namespace.
- Memory survives process restart and worker relocation using the configured durable store.
- Memory entries preserve provenance, version, timestamps, and status.
- Shared memory can be read without allowing unauthorized private-memory writes.
- Secrets are rejected from memory writes.
- Memory backup/restore and migrations work.
- Skills are discoverable, versioned, and linked to the correct agents.
- Agent evaluation results are persisted.
- Publishing remains blocked without explicit approval for the exact final package.

**Current status:** This document defines the target. It does not claim that persistent memory storage, synchronization, or agent training has already been implemented.


## 2C. Personal capability kits and universal shared-library access (owner requirement — mandatory)

Every agent must have its own maintained **Personal Skill Kit** and **Personal Tool Kit**, provisioned for its role and stored as versioned references in that agent's private profile/memory. These are not merely lists of names: each kit must include validated skill instructions, tested workflows, tool adapters/schemas, usage examples, prerequisites, permission declarations, known limits, fallback procedures, and role-specific evaluation fixtures. The kit must be sufficient for the agent to carry out its normal responsibilities without repeatedly waiting for a human to assemble basic tools or explain routine procedures.

Personal kits are a role-specific starting capability, not a ceiling. All agents must also have discover/search access to the **entire shared Open-source Skill Library and Open-source Tool Library**. An agent may identify, compare, request, and—when policy permits—use any compatible approved skill or tool from either shared library, even when it is not listed in that agent's initial personal kit. The platform must not impose a permanent hard-coded role-name allow-list as the only way an agent can discover capabilities.

### Capability acquisition and execution lifecycle

1. Agent identifies the task and missing capability.
2. Agent searches its personal kit and the shared skill/tool catalogues.
3. Agent checks compatibility, license, provenance, maintainer, version, dependencies, platform, data/network behavior, and current security/test status.
4. Agent requests the minimum capability scope needed for the task.
5. A central policy broker evaluates agent identity, task context, tool risk, data classification, permission scope, quota, and side-effect class.
6. New or changed executable tools are installed only in an isolated sandbox, scanned, tested against fixtures, and pinned to an exact version/commit before activation.
7. Approved execution is bounded by timeout, retry/backoff, idempotency, cancellation, resource limits, audit logging, and revocation controls.
8. The agent records the exact skill/tool versions, run evidence, outcomes, failures, and validated lessons in its own memory; reusable non-sensitive improvements may be proposed for reviewed promotion to team memory/shared catalogue.
9. Updates are versioned, regression-tested, staged, and rollback-capable. No silent replacement of a known-good production version.

### Advanced-work capability standard

Agents must be able to combine multiple validated skills and tools into complete, multi-step role workflows: plan subtasks, select suitable capabilities, execute bounded steps, validate intermediate artifacts, recover from supported failures, coordinate handoffs, and deliver a complete output package with provenance and QA evidence. Complex work must be decomposed into traceable tasks rather than treated as one opaque model response. Professional/Expert proficiency is granted only after role-specific end-to-end scenario tests demonstrate this behavior.

### Non-negotiable permission boundaries

Universal discovery is not universal unrestricted authority. Agents may freely search catalogue metadata, but execution is subject to least privilege and the central broker. Unreviewed or incompatible entries remain candidates only and cannot execute. Secrets are supplied through scoped secret references and never exposed to agent memory or logs. External writes, account mutations, uploads, scheduling, payments, deletion, and publication require the corresponding explicit authorization. Public publication remains blocked until the owner approves the exact immutable final artifact hash; any material change invalidates approval. No agent may approve its own work or elevate its own permissions.
