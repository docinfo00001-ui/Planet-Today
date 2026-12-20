# Module boundaries and extension contract

## Dependency direction

    Streamlit UI
      -> Application services (newsroom workflow, Supervisor, production use cases)
          -> Domain models, approval policies, versioned extension contracts
              <- Infrastructure adapters (RSS, LLM, Maya TTS, FFmpeg, YouTube)
          -> Persistence ports
              <- SQLite adapter (current implementation)

- UI: presentation and operator input only.
- Application: use-case orchestration, workflow sequencing, queue scheduling and policy coordination.
- Domain: source provenance, claim/evidence rules, bilingual parity, approval state machines and stable contracts.
- Adapters: network clients, provider SDKs, filesystem/media tools, OAuth and channel APIs.
- Runtime: supervised worker lifecycle, leases, retries, heartbeat and health.
- Persistence: database connection/schema/repositories and audit records.

src/planet_today/extension_contracts.py defines provider-neutral interfaces. extension_registry.py validates manifest versions, configuration and host-approved capabilities. sample_extensions.py is a deterministic example. Extensions must not import the UI or reach around the application/domain approval gates.

See docs/adr/0001-extension-architecture.md for compatibility, schema migration and publication rules.


## Integration synchronization — 2026-12-20

This extension-registry change set is synchronized with the current `integration/production-readiness-all-stages` head through merge commit `cfbda025326b69adb71394b217cb520ec57afdea`. The integration branch was the second parent; all 11 extension-related changed paths from the feature branch were retained. The merge base comparison now reports 27 commits ahead and 0 behind. CI must pass on the resulting exact head before this draft is considered review-ready.


## Final integration sync — 2026-12-20

The extension branch now also contains the latest main-synchronized production-readiness integration head `ed483042cd94f21a6762561a9cd9e88867523e49`, merged by `118912885a9694f0375bad376f4847b1ff61bbb6`. The two main-branch reports and the updated P1 evidence record were preserved. Fresh CI on this updated exact head is required before marking the branch review-ready.


### P1 status record correction — 2026-12-20

The latest integration head is now `0258cc96737991f554969f7aaefad9983a46266f`. It was merged into this branch by `0585531c2a246c0b41eee3266d7a5a40c7182be5`; the branch comparison remains 30 commits ahead and 0 behind. CI on this final synchronized state is required before review readiness.
