# Day 3 — News Collection, Source Registry, and Evidence Review

## Objective
Build a safe news-ingestion and editorial evidence foundation. RSS metadata is a discovery lead, never proof of truth.

## Work packages
1. Parse supplied RSS 2.0 content and normalize article metadata.
2. Validate article links as HTTP(S); create deterministic IDs and idempotent persistence.
3. Maintain a manual feed registry with UNREVIEWED, REVIEWED, and RESTRICTED states.
4. Permit ingestion only from active, human-reviewed feeds; retain feed provenance on each source record.
5. Link claim records to source excerpts as evidence.
6. Record human evidence assessments and auditable claim decisions.
7. Verify behavior with automated tests and GitHub Actions.

## Safety and editorial constraints
- No automatic source credibility scores.
- New feeds start UNREVIEWED; RESTRICTED feeds are deactivated.
- Ingestion requires a registered, active, REVIEWED feed.
- Claim decisions require at least one human-reviewed evidence item.
- Human assessments and decisions are audit-logged; they are not an automated truth guarantee.
- No arbitrary crawling, live feed polling, or public publishing in this phase.

## Acceptance criteria
- Valid RSS entries parse and persist idempotently.
- Malformed XML and unsafe URLs are handled safely.
- Feed registration is idempotent and defaults to UNREVIEWED.
- Feed review and restriction are manual and auditable.
- Sources retain feed, publisher, URL, and publication provenance.
- Claims can link to evidence excerpts and cannot be decided before evidence review.
- Full test suite passes in GitHub Actions with run ID and logs inspected.
