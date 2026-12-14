# Day 6 Plan — Editorial Selection and Review

## Objective
Add a separate, auditable editorial decision layer after a research brief has passed human source review. Research clustering and fact-checking do not themselves choose what Planet Today should cover.

## Work packages
1. Require a research brief to have an explicit APPROVED review state before editorial selection.
2. Support SHORTLISTED, SELECTED, DEFERRED, and REJECTED decisions.
3. Require a named editor, a non-empty editorial rationale, and a priority from 1 (lowest) to 5 (highest).
4. Store decisions as append-only history rather than overwriting earlier editorial judgments.
5. Record each decision in the shared audit log.
6. Provide a read path for decision history, including reviewer, priority, rationale, and timestamp.
7. Keep editorial selection separate from publication: no scheduling, script generation, or publishing action is added.
8. Add schema, unit, integration, and regression tests; document the human workflow and limitations.

## Editorial safeguards
- A brief must first be approved by a human reviewer.
- A selection decision does not certify truth; it relies on the existing evidence and review records.
- Priority is an editorial ordering aid, not a factual-confidence score.
- Revisions create new history entries; earlier decisions are retained.
- No AI model may autonomously select or publish a story.

## Acceptance criteria
- Unreviewed/rejected briefs cannot enter editorial selection.
- Valid decisions persist with required reviewer, rationale, and priority.
- Invalid decisions, missing reviewer/rationale, invalid priority, and unknown briefs are rejected.
- Decision history is append-only and auditable.
- Database initialization is idempotent and foreign keys are enforced.
- The complete GitHub Actions test suite passes and the run logs are inspected.
- Day 6 plan, progress, and execution evidence are stored in GitHub before closeout.
