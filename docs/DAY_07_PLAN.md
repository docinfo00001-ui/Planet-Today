# Day 7 Plan — Script Writing

## Objective
Create a traceable news-script drafting stage after a research brief is human-approved and explicitly selected by the editor.

## Work packages
1. Require an APPROVED research brief and latest editorial decision SELECTED.
2. Build a structured English-language script draft from the stored research brief.
3. Preserve source IDs, publisher names, and HTTPS source URLs alongside the draft.
4. Refuse to draft when summaries or source traceability are missing.
5. Persist each draft as a new version; never overwrite earlier drafts.
6. Record draft creation in the shared audit log.
7. Keep every draft in DRAFT_REVIEW_REQUIRED; do not approve, schedule, or publish automatically.
8. Add schema, unit, and regression tests plus usage and limitation documentation.

## Editorial safeguards
- Drafting is downstream of human research approval and editorial selection.
- The initial implementation uses a deterministic source-grounded template. It is not represented as an LLM-generated script.
- No facts may be added beyond the supplied research summaries.
- A human editor must review wording, accuracy, context, and source links before media production.
- No public publishing or scheduling behavior is added.

## Acceptance criteria
- Unapproved or not-selected briefs cannot be drafted.
- Missing summaries, source records, or valid HTTPS source URLs are rejected.
- Valid drafts persist with linked editorial decision, writer, sources, and review status.
- Repeated drafts create append-only versions.
- Every draft is audit-logged.
- Database initialization remains idempotent.
- Full GitHub Actions suite passes and job logs are inspected.
- Day 7 plan, progress, and execution evidence are stored in GitHub.
