# Day 3 — News Collection, Source Registry, and Evidence Review

## Implemented and committed
- RSS 2.0 parser for caller-supplied XML; no arbitrary network fetching or crawling.
- Article title, summary, publisher, URL, and publication timestamp normalization.
- HTTP(S)-only URL validation; malformed/unsafe item links are skipped.
- Deterministic story/source identifiers and idempotent database ingestion.
- Manual feed registry with UNREVIEWED, REVIEWED, and RESTRICTED states.
- New feeds default to UNREVIEWED; restricted feeds are deactivated.
- Ingestion now requires a registered, active, human-reviewed feed.
- Every ingested source row retains its feed_id provenance.
- Claim-evidence records link an excerpt to a specific claim and collected source.
- Human evidence assessments: SUPPORTS, CONTRADICTS, CONTEXT.
- Claim decisions require at least one reviewed evidence item.
- Feed reviews, evidence reviews, and claim decisions are audit-logged.
- No automatic credibility score or automatic truth determination is implemented.

## Automated verification — GitHub Actions
- Workflow: Python tests
- Run: #28
- Run ID: 49160285870
- Commit: 45496b4f5d7e22ce95155519653e4f11c6787a96
- Job: test — completed / success
- GitHub-hosted test log: `31 passed in 0.19s`
- Run URL: https://github.com/docinfo00001-ui/Planet-Today/actions/runs/49160285870

## Completion boundary
Day 3 scope is implemented and CI-verified. The feed registry and evidence review workflow are code foundations; actual feed onboarding, human publisher review, and editorial evidence decisions still require an authorized editor to perform them on real stories. Live feed polling, external publisher integrations, automated claim research, production deployment, and public publishing are not enabled.
