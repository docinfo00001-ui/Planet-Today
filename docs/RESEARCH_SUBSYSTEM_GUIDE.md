# Planet Today Research Subsystem

## Purpose
Create traceable, database-backed research candidate briefs from RSS records supplied by the caller and ingested from active, human-reviewed feeds.

## Current workflow
```python
from planet_today.database import connect_database, initialize_database
from planet_today.source_registry import register_feed, review_feed
from planet_today.research_subsystem import run_research_cycle, list_research_briefs, review_research_brief

db = connect_database("planet_today_dev.sqlite3")
initialize_database(db)

feed_id = register_feed(db, "Example Publisher", "https://publisher.example/rss")
review_feed(db, feed_id, "REVIEWED", reviewer="editor", notes="Feed reviewed")

# rss_xml must be supplied by the caller; this subsystem does not fetch it.
result = run_research_cycle(db, feed_id, rss_xml, threshold=0.45)
pending = list_research_briefs(db, status="REVIEW_REQUIRED")

# Only after a human inspects the original source material:
review_research_brief(db, pending[0]["cluster_id"], "APPROVED",
                      reviewer="chief_editor", notes="Editorial review completed")
```

## Data and controls
- `research_briefs` stores serialized brief data and editorial review state.
- Each brief preserves the story/source records and source URLs, publisher labels, and timestamps.
- Feed ingestion is blocked unless the feed is active and human-reviewed.
- Briefs start at REVIEW_REQUIRED.
- Human approval/rejection is recorded with reviewer identity and an audit event.
- Approval is not publication; this subsystem has no publishing action.
- Unicode headline tokenization uses NFKC normalization and case folding.
- Publisher counts are descriptive labels only, not verified independent ownership.
- Similarity is a candidate grouping signal, not event verification or fact-checking.

## Explicit operational boundaries
- The caller supplies RSS XML. No network fetcher or scheduler exists.
- No article-body crawler, LLM synthesis, automatic claim extraction, or source credibility score exists.
- Use real publisher material only after feed onboarding and editorial source review.
- SQLite remains a local development database, not a production service.
- Production deployment, secrets, backups, monitoring, and YouTube integration are separate work.

## Verification
See `docs/DAY_05_PROGRESS.md` for exact CI run IDs, test counts, the regex failure root cause, and correction evidence.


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
