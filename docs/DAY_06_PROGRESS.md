# Day 6 Progress — Editorial Selection and Review

Date: 2026-12-14
Status: IMPLEMENTED AND CI-VERIFIED on branch day-06-editorial-review.

## Implemented
- Added a dedicated editorial_decisions table linked by foreign key to research_briefs.
- Added planet_today.editorial_selection with append-only decision recording and history retrieval.
- Supported decisions: SHORTLISTED, SELECTED, DEFERRED, REJECTED.
- A research brief must first be human-reviewed and APPROVED before editorial selection.
- Every decision requires a named reviewer, non-empty rationale, and integer priority 1–5.
- Every decision is audit-logged with reviewer, brief, decision, priority, and rationale.
- Revisions create new decision records; prior editorial decisions remain in history.
- Editorial selection is separate from fact-checking and does not create scripts, schedules, publication jobs, or public posts.
- Added database foreign-key and idempotent schema coverage.
- Updated the Research Subsystem Guide with the human workflow and usage example.

## TDD and correction record
- RED run #66: 49206840724 — failed as expected because the new editorial-selection module did not yet exist; this demonstrated the new acceptance test was active.
- Initial GREEN attempt run #67: 49206908320 — 68 passed, 1 failed. Root cause: the test expected lowercase reviewer, while the validation error began with uppercase Reviewer; validation behavior was correct but the error contract was inconsistent.
- Follow-up run #68: 49206966552 — same assertion failure on the pre-fix commit.
- Correction: normalized the validation message to lowercase reviewer.
- GREEN verification run #70: 49207062111 — completed / success; 70 passed in 0.45s. Job logs inspected.

## Files changed on the Day 6 branch
- src/planet_today/database.py
- src/planet_today/editorial_selection.py (new)
- tests/test_editorial_selection.py (new)
- tests/test_database.py
- docs/DAY_06_PLAN.md (new)
- docs/RESEARCH_SUBSYSTEM_GUIDE.md

## Safety and completion boundary
- The decision history is append-only through the provided service API; no update/delete function is exposed.
- Priority is an editorial ranking aid, not a confidence score.
- Human editorial selection does not certify truth; it consumes the prior research-review gate and claim-level evidence workflow.
- No real-world story was selected in production; the workflow was verified using controlled test fixtures.
- No publication, scheduling, production deployment, or external YouTube integration was enabled.
- GitHub Actions evidence verifies the code and tests only, not live newsroom operations.

## Final verification
- Workflow: Python tests
- Run ID: 49207062111 (Run #70)
- Job: test — completed / success
- Test output: 70 passed in 0.45s
- Verified commit: 5020461d1b0b2462a3f4ed30eb4bdef4f3ef8b98
- Pull request: https://github.com/docinfo00001-ui/Planet-Today/pull/1
