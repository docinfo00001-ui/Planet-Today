# Planet Today — Official Day 1–12 Stage Map and Integration Contract

This document maps the unchanged 18-stage master roadmap to the actual repository implementation. It does not renumber, merge, remove, or replace any roadmap stage.

| Official day | Master roadmap stage | Current implementation evidence | Integration acceptance |
|---|---|---|---|
| 1 | Foundation and repository | Repository, project configuration, README and CI foundation | Clean checkout and CI |
| 2 | Development environment and configuration | Python environment, SQLite development foundation, GitHub Actions | Dependency install, compile, tests |
| 3 | Data, database, and memory design | SQLite schema, provenance, evidence and audit tables | Schema/idempotency/FK tests; backup/restore test still required |
| 4 | Central Supervisor and task orchestration | Agent registry, task lifecycle and SQLite Supervisor service | Persisted task lifecycle and audit tests; full queue/scheduler/retry/health runtime still required |
| 5 | Research and source collection | Reviewed-feed registry, guarded RSS connector, research briefs, AI analyst adapter | Real permitted feed ingestion and analyst run; editorial review |
| 6 | Fact-checking and evidence management | Claims, source-linked evidence, human assessments and conservative verdicts | Claim-level evidence review; no automated truth claims |
| 7 | Editorial selection and review | Append-only editorial decisions with reviewer, rationale and priority | Approved research brief plus selected editorial decision |
| 8 | Script writing | Bilingual script drafts, fact ledger, source/entity/quantity coverage and editor parity attestation | Both languages, same facts and provenance, editor sign-off |
| 9 | Visual asset preparation | Attributed SVG title-card generation | Asset provenance/rights and visual review; full multi-scene graphics/footage pipeline is a separate acceptance item |
| 10 | Voice and narration | Maya 2 Native adapter | Real compatible-runtime inference and human listening review in both languages; synthetic test audio is not acceptance |
| 11 | Video assembly | FFmpeg MP4 assembly with audio and subtitle stream | Real bilingual assets produce playable MP4s |
| 12 | Quality control | ffprobe technical media checks and review gates | Technical QC plus human checks for facts, voice, visuals, subtitle timing and final owner approval |

## Cross-stage contract
1. One story/brief and one selected editorial decision are the common parent for both language outputs.
2. Source IDs, names, dates, quantities, uncertainty and factual claims must remain traceable in both languages.
3. Every approval is explicit, attributable to a reviewer, and auditable.
4. Any missing dependency or failed gate must stop downstream release and return a clear BLOCKED state.
5. QC PASS is not editorial approval or owner release approval.
6. The exact final package remains NOT_PUBLISHED until the owner explicitly approves that package.
7. No roadmap day may be marked complete from a plan, mocked service, isolated unit test, or synthetic TTS alone.
8. Day 1–12 is production-ready only after one real, permitted news story traverses the complete connected path with real bilingual narration, reviewed visuals, synchronized captions, technical QC, editorial sign-off and owner review.

## Known environment boundary
GitHub Actions currently verifies the software integration using deterministic test TTS and FFmpeg/ffprobe. This is valuable regression evidence, but it does not provide a production GPU for Maya inference, legal rights to third-party footage, a continuously running host, or a real newsroom editorial decision. These external capabilities must be verified in their actual runtime before launch.
