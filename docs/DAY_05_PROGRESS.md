# Day 5 Progress — News Research and Multi-Source Intelligence

Date: 2026-12-13
Status: IMPLEMENTED AND CI-VERIFIED — extended research subsystem.

## Implemented
- Deterministic headline token normalization and Jaccard candidate clustering.
- Unicode NFKC normalization and case-folding for non-English headline tokenization.
- Candidate briefs preserve story/source metadata, source IDs, publisher labels, URLs, and timestamps.
- Separate story, source, and distinct publisher-label counts; deterministic cluster IDs.
- SQLite-backed brief generation from persisted stories and sources.
- New `research_briefs` table stores the brief payload, editorial status, generation time, reviewer, review time, and review notes.
- New `research_subsystem.py` orchestrates supplied RSS XML parsing, reviewed-feed ingestion, database-backed brief generation, retrieval, and human editorial review.
- Feed intake still requires an active, human-reviewed feed.
- Generated briefs remain `REVIEW_REQUIRED`. Human approval/rejection is named and audit-logged; approval does not publish.
- No autonomous truth determination or publisher-independence claim is made.

## Tests and CI evidence
- Original Day 5 CI Run #38: `49161162954` — success, 47 passed.
- Extended Unicode/database-backed test attempt Run #45: `49161413046` — failure, 46 passed / 3 failed.
- Root cause: tokenization regex was double-escaped as `r"[^\\W_]+"` rather than `r"[^\W_]+"`; matching failed for the intended Unicode word-token behavior.
- Correction: regex fixed in commit `11f4606459917d3fec726a636f42708d32cde0ff`.
- Corrected verification Run #46: `49161458969` — success, 49 passed in 0.12s.
- Research subsystem database/schema commit: `ad14543456191f332e1873602709a12056c88558`.
- Research subsystem implementation commit: `7d42fad5377a5034e43ff46985b46ac9bbb500d7`.
- Research subsystem test commit: `7f9a87d08de8b58147eb25bacaa857234523e147`.
- Subsystem CI Run #48: `49161975473` — success, 49 passed in 0.13s.
- Final subsystem regression CI Run #49: `49161978849` — success, 54 passed in 0.20s.
- Run #46 and Runs #48–#49 logs were inspected.

## Research subsystem workflow
1. Register a feed; it starts UNREVIEWED.
2. A named reviewer reviews it and marks it REVIEWED/active.
3. Caller supplies RSS XML; this code does not fetch the URL.
4. RSS is parsed and ingested with story/source provenance.
5. Research briefs are built from SQLite records and persisted.
6. Briefs enter REVIEW_REQUIRED.
7. A named human reviewer may approve/reject; the decision and notes are audit-logged.
8. No publication action exists in this subsystem.

## Resolved Day 5 gaps
- Database-backed brief generation: implemented and tested.
- Unicode-aware token normalization: implemented and tested with Bengali headline fixtures.
- Research cycle orchestration over already-reviewed feeds and caller-supplied RSS: implemented and tested.
- Persistent brief storage and human review lifecycle: implemented and tested.

## Remaining limitations — not falsely marked solved
- Scheduled polling is not implemented. A guarded live RSS fetcher now exists and has been exercised against one real publisher endpoint in an isolated CI probe; this does not make the newsroom a continuously running service.
- Publisher count is a count of publisher labels, not proof of distinct ownership, editorial independence, or independent reporting. That requires a verified publisher identity/ownership registry and documented methodology.
- No LLM research synthesis, article-body extraction, claim extraction, or AI-generated narrative summaries are enabled.
- Similarity clustering can create false positives and false negatives. Editors must confirm same-event grouping and inspect source material.
- No real publisher feed onboarding or real-world editorial case study has been completed; tests use controlled fixtures.
- No publication, scheduling, YouTube integration, production hosting, monitoring, or backup/restore is enabled.

## Completion decision
The Day 5 local research pipeline is implemented and regression-tested. It is not a live autonomous research service or production-ready publishing system.


## Day 5 remaining three capabilities — implementation extension
### Live RSS connector
- Added `live_feed_connector.py` and `run_live_research_cycle`.
- HTTPS-only; active human-reviewed feed required; exact registered URL; DNS answers must be globally routable; socket connects to validated IP with TLS hostname verification; redirects/proxies disabled; bounded timeout and response size.
- Live technical verification: GitHub Actions run #49295107119 / job #151672287242 fetched the BBC News World HTTPS RSS endpoint through the real connector; 23 items parsed and 23 source records inserted into an ephemeral in-memory database. Job logs inspected. This is a CI technical probe, not production onboarding.

### Publisher identity and ownership verification
- Added `publisher_identities` table and `publisher_identity.py`.
- Human-reviewed evidence references and named reviewer are required for VERIFIED identity.
- Ownership-group comparison identifies recorded shared ownership and returns UNVERIFIED when ownership data is missing.
- Different recorded ownership groups do not prove independent editorial decisions or reporting.

### AI Research Analyst
- Added evidence-constrained prompt builder, structured JSON validation, and source-ID allowlist validation.
- Added OpenAI-compatible provider adapter using runtime environment variables; no API key is stored in GitHub.
- Output is marked AI_DRAFT_REQUIRES_HUMAN_REVIEW; factual point citations must match source IDs in the brief.
- No live LLM account/key was supplied; provider adapter and analyst behavior are unit-tested, but a live model call is not verified.

### CI evidence
- Live connector + publisher identity + AI analyst tests: Run `49162452028`, success, 61 passed in 0.22s.
- Research cycle integration: Run `49162448215`, success, 54 passed in 0.19s.
- Provider adapter tests added after those runs; final CI verification is pending and must be checked before closeout.

### Remaining real-world verification
- Configure an LLM API key/model in the deployment secret store before a live AI analysis.
- Onboard and review real publisher identity/ownership evidence.
- Complete legal/source-rights review and onboard approved publisher feeds before any commercial/monetized production use. BBC terms require permission for business use of its RSS feeds; the BBC probe was technical-only and must not be treated as production source approval.
- These are external account/source operations and are not claimed complete by mocked tests.


### Live RSS verification update — 2026-12-14
- Added isolated probe workflow: `.github/workflows/live-rss-probe.yml`, commit `35099f9abf4a2274fa64587347f722ad14ecd49f`.
- Live connector CI run #49295107119 completed SUCCESS; job #151672287242 logs inspected.
- Actual output: 23 parsed items; 23 inserted and verified in ephemeral SQLite; HTTPS pinned-IP/no-redirect mode.
- Full suite on the same implementation commit: run #49295107013 — SUCCESS, 80 passed in 0.31s; logs inspected.
- Documentation-only regression after recording the result: run #49295200345 — SUCCESS, 80 passed in 0.32s.
- Rights boundary: BBC business use requires permission; no commercial feed rights were inferred from technical availability.
- Updated status: live RSS connector technical smoke test completed for one endpoint. Scheduled polling, multiple publisher validation, production storage/monitoring, source-rights clearance and real newsroom editorial review remain open.
