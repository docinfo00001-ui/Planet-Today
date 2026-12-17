# ADR 0001: Versioned extension and provider architecture

- Status: Proposed for owner review
- Date: 2026-12-17
- Scope: Product-first extensibility; no 24/7 hosting or paid infrastructure

## Decision

Introduce a provider-neutral extension contract (contract_version=1.0) with six extension kinds: agent, workflow stage, LLM provider, TTS provider, media provider, and channel integration. Every extension supplies a semantic-versioned manifest, a stable ID, required configuration keys, and declared capabilities. ExtensionRegistry validates the contract, configuration and host-approved capabilities before enabling an extension. Duplicate IDs, incompatible contract versions, missing configuration, undeclared capabilities, disabled extensions and invalid result types fail closed.

A channel integration is a separate adapter boundary. It may only be invoked with a typed PublicationApproval that is approved, names the reviewer and timestamp, and matches both the exact package SHA-256 and target channel ID. The registry does not initiate OAuth, manufacture approvals, or implicitly authorize publication. The existing YouTube upload adapter remains a separate integration and must retain its own exact-package approval checks.

## Dependency direction

    UI (Streamlit)
      -> Application workflows / Supervisor
          -> Domain models and versioned contracts
              <- Provider and channel adapters (implement contracts)
          -> Ports / repositories
              <- SQLite persistence adapter

Rules:
1. Domain contracts do not import Streamlit, provider SDKs, HTTP clients, OAuth libraries, FFmpeg wrappers, or database drivers.
2. UI calls application services; it must not call provider SDKs or SQL directly.
3. Application workflows depend on contracts/ports, not concrete provider adapters.
4. Adapters implement contracts and own external SDK/network details.
5. Runtime workers invoke application services and enforce task leases/retries; they do not own editorial policy.
6. Human source, fact, editorial, bilingual parity, visual-rights, final-artifact and owner-publication approvals remain explicit domain gates. Extensions cannot self-approve.
7. Channel publication is never automatic. No plugin can bypass exact artifact/package/channel approval.

## Configuration and capability policy

- Secrets are passed at runtime from environment/secret managers; never stored in manifests, source files, tests, or logs.
- Manifests declare minimum capabilities; the host supplies an explicit allow-list.
- No capability is granted because an extension asks for it.
- Missing/blank required configuration blocks activation.
- Extensions are registered disabled when intentionally staged for later configuration.
- Disabling an extension prevents invocation without deleting its registration or data.
- Provider selection is explicit; no silent fallback to a paid or unapproved provider.

## Compatibility and schema migration policy

- Extension package versions use semantic versioning. Contract versions are independent of package versions.
- A minor/patch-compatible implementation must preserve the declared contract; breaking interface changes require a new contract major and an explicit migration plan.
- Database changes follow expand -> migrate -> contract:
  1. Add nullable columns/tables or additive indexes first; keep old readers/writers functioning.
  2. Backfill with an idempotent migration and verify row counts/integrity.
  3. Deploy code that can read both old and new representations.
  4. Switch writes only after compatibility checks.
  5. Remove old fields only in a separately reviewed release after a backup and restore drill.
- Migrations are ordered, recorded, idempotent, and tested against both a fresh database and a copy of the previous schema.
- Never silently drop tables, columns, audit history, user data, task records, or publication receipts.
- Preserve current SQLite schema and local/dev startup behavior; PostgreSQL or other storage adapters are future implementations, not prerequisites for this scope.

## Sample and acceptance

The deterministic SampleResearchStage demonstrates registration, configuration validation, invocation, and disablement without changing existing newsroom modules. Contract tests cover duplicate IDs, semver, contract compatibility, capability allow-listing, required configuration, disabled state, and exact owner approval for channel extensions.

## Consequences

This is an additive foundation. Existing AgentRegistry, worker handlers, LLM/TTS/media modules, and YouTube adapters remain operational; migration to the extension registry can be incremental. No hosting, deployment, OAuth consent, upload, merge, or paid service is introduced by this ADR.
