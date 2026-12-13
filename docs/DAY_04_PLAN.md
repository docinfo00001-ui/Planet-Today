# Day 4 — Fact-Checking and Verification Engine

## Objective
Create a conservative, auditable workflow that turns reviewed source excerpts into a structured claim assessment. The engine summarizes human assessments; it does not autonomously establish truth.

## Work packages
1. Create explicit, traceable claims linked to a story.
2. Link claim evidence to source records and preserve excerpts.
3. Record reviewer assessments: SUPPORTS, CONTRADICTS, CONTEXT.
4. Evaluate evidence using distinct source IDs, not excerpt count.
5. Require at least two distinct supporting sources for a SUPPORTED status.
6. Mark a claim DISPUTED if any reviewed evidence contradicts it.
7. Keep claims UNVERIFIED / INSUFFICIENT_EVIDENCE when the threshold is not met.
8. Audit-log each evaluation and test thresholds, edge cases, and failure paths.

## Editorial and safety rules
- Multiple excerpts from one publisher count as one source.
- A supporting result requires two distinct source records and no contradicting evidence.
- Any contradicting evidence results in DISPUTED, not an automated selection of which side is true.
- Insufficient evidence remains UNVERIFIED.
- Evaluations require a named human reviewer.
- No live web research, source independence verification, AI truth scoring, legal conclusions, or automatic publication in this phase.
- The result is an editorial evidence summary, not a guarantee of truth.

## Acceptance criteria
- Claims must reference an existing story.
- Evidence must reference existing claims and source records.
- Human evidence assessments are required before evaluation.
- Distinct source count is used for support threshold.
- Contradictory evidence is visible as DISPUTED.
- Insufficient evidence remains UNVERIFIED.
- Each evaluation is audit logged.
- GitHub Actions test suite passes and logs are inspected.
