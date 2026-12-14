# Planet Today Research Subsystem

## Purpose
Create traceable, database-backed research candidate briefs from RSS records supplied by the caller and ingested from active, human-reviewed feeds.

## Current workflow
```python
from planet_today.database import connect_database, initialize_database
from planet_today.source_registry import register_feed, review_feed
from planet_today.research_subsystem import run_research_cycle, list_research_briefs, review_research_brief
from planet_today.editorial_selection import record_editorial_decision, list_editorial_decisions

db = connect_database("planet_today_dev.sqlite3")
initialize_database(db)

feed_id = register_feed(db, "Example Publisher", "https://publisher.example/rss")
review_feed(db, feed_id, "REVIEWED", reviewer="editor", notes="Feed reviewed")

# rss_xml must be supplied by the caller; the subsystem can also use the
# guarded live connector after a feed is reviewed and activated.
result = run_research_cycle(db, feed_id, rss_xml, threshold=0.45)
pending = list_research_briefs(db, status="REVIEW_REQUIRED")

# A human editor must inspect the original source material and approve the brief.
review_research_brief(db, pending[0]["cluster_id"], "APPROVED",
                      reviewer="research_editor", notes="Sources and context inspected")

# Editorial selection is a separate decision, not an automatic consequence of brief approval.
record_editorial_decision(
    db, pending[0]["cluster_id"], "SELECTED", reviewer="chief_editor",
    priority=5, rationale="High public impact, urgency, and sufficient source coverage"
)
history = list_editorial_decisions(db, pending[0]["cluster_id"])
```

## Data and controls
- `research_briefs` stores serialized brief data and research review state.
- `editorial_decisions` stores append-only editorial decisions with priority, rationale, reviewer, and timestamp.
- A brief must have an explicit APPROVED research-review state before editorial selection.
- Editorial decisions are SHORTLISTED, SELECTED, DEFERRED, or REJECTED.
- Priority is an editorial ordering aid from 1 (lowest) to 5 (highest), not a confidence score.
- Each editorial decision writes a shared audit event.
- A new decision creates a new history record; it does not overwrite previous judgments.
- Editorial selection never schedules, scripts, or publishes a story.
- Feed ingestion is blocked unless the feed is active and human-reviewed.
- Research briefs start at REVIEW_REQUIRED.
- Human approval/rejection is recorded with reviewer identity and an audit event.
- Unicode headline tokenization uses NFKC normalization and case folding.
- Publisher counts are descriptive labels only, not verified independent ownership.
- Similarity is a candidate grouping signal, not event verification or fact-checking.

## Editorial safeguards
- Research approval and editorial selection are distinct gates.
- A selected story remains subject to later script, visual, narration, video, and final quality-control stages.
- No AI model may autonomously select or publish a story.
- The editorial rationale must explain why a candidate is selected, deferred, shortlisted, or rejected.

## Explicit operational boundaries
- The caller supplies RSS XML, or an explicitly reviewed feed can be fetched through the guarded connector.
- No article-body crawler, automatic claim extraction, or source credibility score exists.
- Similarity clustering is not a substitute for claim-level fact-checking.
- SQLite remains a local development database, not a production service.
- Production deployment, secrets, backups, monitoring, and YouTube integration are separate work.
- Public publishing remains disabled pending end-to-end verification and explicit owner approval.

## Verification
See `docs/DAY_05_PROGRESS.md` for research subsystem CI evidence and limitations.
See `docs/DAY_06_PROGRESS.md` for editorial selection implementation and CI evidence.

## Live RSS connector
Use `run_live_research_cycle(connection, feed_id)` from `planet_today.research_subsystem`.
It requires an active, reviewed feed with an HTTPS URL. The connector resolves the
hostname, rejects non-global IPs, pins the socket to a validated public address,
keeps TLS hostname verification, disables redirects/proxies, and enforces timeout
and response-size limits. Only the exact registered feed URL is fetched. Tests
mock network responses; no real publisher feed has yet been fetched in production.

## Publisher identity and ownership
Use `register_publisher` and `review_publisher_identity`. Verification requires
a named reviewer and evidence references. `compare_publisher_independence`
returns UNVERIFIED until every publisher has reviewed identity and an ownership
group. It detects recorded shared ownership. Different recorded ownership groups
are not proof of independent editorial decisions or independent reporting.

## AI research analyst
`analyze_research_brief(brief, model_callable)` builds an evidence-constrained
prompt, validates the model's JSON shape, and rejects source IDs not present in
the brief. Output is explicitly marked AI_DRAFT_REQUIRES_HUMAN_REVIEW.
The OpenAI-compatible adapter is `planet_today.llm_provider.call_configured_model`.
Configure `PLANET_TODAY_LLM_API_KEY`, `PLANET_TODAY_LLM_MODEL`, and optionally
`PLANET_TODAY_LLM_BASE_URL` as runtime environment secrets. No key is committed.
A real model account/key has not been connected or live-call verified.

## Script writing
Use `create_script_draft(connection, brief_id, writer)` from
`planet_today.script_writing`. The brief must be APPROVED and its latest
editorial decision must be SELECTED. The initial writer creates a deterministic
English-language draft from stored story summaries and retains source IDs,
publishers, and HTTPS URLs. Each version is append-only and remains
DRAFT_REVIEW_REQUIRED. This is not a live LLM-generated script and does not
independently verify facts. Human review is required before any later media work.
See `docs/DAY_07_PLAN.md` and `docs/DAY_07_PROGRESS.md`.


## Live RSS verification record (2026-12-14)
The isolated GitHub Actions probe in `.github/workflows/live-rss-probe.yml`
completed successfully (run #49295107119, job #151672287242, commit
`35099f9abf4a2274fa64587347f722ad14ecd49f`). It fetched the BBC News World
HTTPS RSS endpoint through the actual guarded connector, parsed 23 items, and
inserted 23 source records into an ephemeral in-memory SQLite database. Decoded
job logs confirmed the result and the `HTTPS_PINNED_IP_NO_REDIRECT` fetch mode.
This is a technical smoke test only, not an endorsement or production feed
onboarding. The probe does not persist data into a project database.

**Rights gate:** BBC's published terms say business use of BBC RSS feeds requires
permission and may incur a fee. Planet Today must not reuse BBC feed metadata in
commercial/monetized production unless permission/licensing is confirmed.
See https://downloads.bbc.co.uk/usingthebbc/bbc_terms_of_use.pdf (section 15).
