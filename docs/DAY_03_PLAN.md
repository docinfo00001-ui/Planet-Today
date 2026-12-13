# Day 3 — News Collection and Source Registry

## Objective
Build the first safe, testable news-ingestion foundation: parse supplied RSS 2.0 feed content, normalize article metadata, and persist stories and source records with deterministic identifiers.

## Work packages
1. RSS 2.0 parser that accepts feed XML as input (no unapproved network crawling).
2. Normalize title, summary, publisher, article URL, publication timestamp, and feed metadata.
3. Validate source links as HTTP(S) URLs; reject malformed or unsupported schemes.
4. Deterministic IDs and idempotent persistence to the existing stories and sources tables.
5. Automated tests for parsing, malformed XML, unsafe URLs, missing optional fields, duplicate ingestion, and database relationships.
6. Update the source registry and Day 3 progress report with evidence.

## Safety and editorial constraints
- RSS metadata is a discovery lead, not proof that a story is true.
- Do not assign trust scores or mark claims verified automatically.
- Preserve publisher and source URL provenance.
- Do not scrape arbitrary sites or make external network requests in this phase.
- Public publishing remains disabled; human editorial review is required.

## Acceptance criteria
- Valid RSS 2.0 entries are parsed and normalized.
- Invalid XML and non-HTTP(S) article links are rejected safely.
- Re-ingesting the same item does not create duplicate story/source rows.
- Stored sources retain publisher, URL, and publication time where supplied.
- Tests pass locally and in GitHub Actions, with run ID and log evidence recorded.
