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
