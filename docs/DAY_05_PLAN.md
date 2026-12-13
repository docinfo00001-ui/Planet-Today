# Day 5 Plan — News Research and Multi-Source Intelligence

## Objective
Turn already-ingested, human-reviewed RSS records into traceable candidate research briefs that help editors compare coverage of a developing story.

## Scope
1. Read story/source metadata already stored by the Day 3 ingestion workflow.
2. Normalize headline tokens and compare headlines with a deterministic Jaccard similarity score.
3. Group likely related story records into candidate coverage clusters without deleting, merging, or rewriting the underlying stories.
4. Preserve each source URL, publisher, source ID, and publication timestamp.
5. Report story count, source count, and distinct publisher count separately.
6. Mark every generated brief REVIEW_REQUIRED and explain that similarity is not verification.
7. Add deterministic unit tests for related/unrelated headlines, source deduplication, metadata validation, threshold validation, and stable cluster IDs.

## Explicit non-goals
- No network fetching, crawling, scraping, or live news polling.
- No automatic publisher credibility or source-independence score.
- No claim truth determination or replacement of Day 4 fact-checking.
- No LLM-generated summaries or editorial recommendations.
- No publication, scheduling, or external API integration.

## Acceptance criteria
- Related headlines can be grouped using a configurable threshold.
- Unrelated headlines remain separate in the test cases.
- Every source record remains traceable and distinct.
- Publisher diversity is counted by distinct publisher labels, not inferred independence.
- Results are deterministic for the same records.
- All automated tests pass in GitHub Actions before Day 5 is marked complete.
