# System Architecture

## High-level model

A central **Supervisor** coordinates specialist agents, shared services, task state, and approval gates.

```text
User / Operator
      |
      v
Supervisor
  |-- Planning and task control
  |-- Shared memory and task state
  |-- Scheduling and monitoring
  |-- Approval gate
      |
      +--> Research Agent
      +--> Fact-check Agent
      +--> Editorial Agent
      +--> Script Agent
      +--> Visual Agent
      +--> Voice Agent
      +--> Video Agent
      +--> Quality-control Agent
      +--> YouTube Operations Agent
      +--> Analytics Agent

Shared services:
- Source/evidence registry
- PostgreSQL (planned)
- File storage (Google Drive planned)
- Logs and audit trail
- External APIs (to be configured and verified)
```

## Core design principles
1. Modular agents with narrow responsibilities.
2. Supervisor-controlled task assignment and status transitions.
3. Traceable sources and evidence for factual claims.
4. Human approval before public publication.
5. Secrets stored outside source control.
6. Observable execution: logs, errors, retries, and test evidence.
7. External services are considered unverified until an integration test succeeds.

## Proposed technology
Python, an LLM API, RSS/news APIs, PostgreSQL, FFmpeg, a TTS service, YouTube APIs, Google Drive, and a persistent runtime. These are planned components, not claims of completed integration.

## Initial workflow
Collect sources -> normalize stories -> verify claims -> editorial review -> draft script -> prepare media -> assemble video -> quality checks -> human approval -> YouTube publishing.

## Open architecture decisions
- LLM provider and model
- News/RSS provider selection
- Database hosting and backup policy
- TTS provider and voice licensing
- Persistent 24/7 runtime
- Credential and access management

## Project-wide language invariant
Bangla and English are mandatory across every agent and product surface. Task contracts and agent handoffs must preserve explicit language selection. Script, voice, captions, graphics, video, user-facing UI, reports, notifications, YouTube metadata, and future platform surfaces must support both. See `docs/PROJECT_LANGUAGE_POLICY.md` for the authoritative policy and acceptance gates.


## Implemented extension boundary (contract v1.0)

The additive extension contract is implemented in:
- `src/planet_today/extension_contracts.py`: versioned protocols for agents, workflow stages, LLM, TTS, media, and channel integrations.
- `src/planet_today/extension_registry.py`: manifest/version validation, required configuration checks, host capability allow-list, duplicate protection, runtime enable/disable and fail-closed invocation.
- `src/planet_today/sample_extensions.py`: deterministic sample workflow stage.
- `docs/EXTENSION_MODULE_BOUNDARIES.md` and `docs/adr/0001-extension-architecture.md`: dependency direction, compatibility and schema migration policy.

The extension layer is additive; existing modules remain the current production adapters. A channel extension requires a typed owner approval matching the exact package fingerprint and target channel. This contract does not enable OAuth, upload or publication.
