# Agent Memory & Professional Skill Policy

**Status:** Architecture specification; runtime implementation and acceptance tests are pending.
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
