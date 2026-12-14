# Day 6 Progress — Editorial Selection and Review

Date: 2026-12-14
Status: IMPLEMENTED AND CI-VERIFIED on branch day-06-editorial-review.

## Implemented
- Added a dedicated editorial_decisions table linked by foreign key to research_briefs.
- Added planet_today.editorial_selection with append-only decision recording and history retrieval.
- Supported decisions: SHORTLISTED, SELECTED, DEFERRED, REJECTED.
- A research brief must first be human-reviewed and APPROVED before editorial selection.
- Every decision requires a named reviewer, non-empty rationale, and integer priority 1–5. Boolean values are explicitly rejected as priorities.
- Every decision is audit-logged with reviewer, brief, decision, priority, and rationale.
- Revisions create new decision records; prior editorial decisions remain in history.
- Editorial selection is separate from fact-checking and does not create scripts, schedules, publication jobs, or public posts.
- Added database foreign-key and idempotent schema coverage.
- Updated the Research Subsystem Guide with the human workflow and usage example.

## TDD and correction record
- RED run #66: 49206840724 — failed as expected because the new editorial-selection module did not yet exist; this demonstrated the new acceptance test was active.
- Initial GREEN attempt run #67: 49206908320 — 68 passed, 1 failed. Root cause: test expected lowercase reviewer while the validation error began with uppercase Reviewer; behavior was correct but error contract inconsistent.
- Follow-up run #68: 49206966552 — same assertion failure on the pre-fix commit.
- Correction: normalized the validation message to lowercase reviewer.
- Verification run #70: 49207062111 — success; 70 passed in 0.45s.
- Final regression run #73: 49207269565 — success; 70 passed in 0.41s. Final branch-head commit includes the explicit rejection test for boolean priority values. Job logs inspected.

## Files changed on the Day 6 branch
- src/planet_today/database.py
- src/planet_today/editorial_selection.py (new)
- tests/test_editorial_selection.py (new)
- tests/test_database.py
- docs/DAY_06_PLAN.md (new)
- docs/DAY_06_PROGRESS.md (new)
- docs/EXECUTION_LOG.md
- docs/RESEARCH_SUBSYSTEM_GUIDE.md
- README.md

## Safety and completion boundary
- The decision history is append-only through the provided service API; no update/delete function is exposed.
- Priority is an editorial ranking aid, not a confidence score.
- Human editorial selection does not certify truth; it consumes the prior research-review gate and claim-level evidence workflow.
- No real-world story was selected in production; the workflow was verified using controlled test fixtures.
- No publication, scheduling, production deployment, or external YouTube integration was enabled.
- GitHub Actions evidence verifies the code and tests only, not live newsroom operations.

## Final verification
- Workflow: Python tests
- Run ID: 49207269565 (Run #73)
- Job: test — completed / success
- Test output: 70 passed in 0.41s
- Verified branch-head commit: 71d084da1c8f6d14cb52b6b56500954e175e68f2
- Pull request: https://github.com/docinfo00001-ui/Planet-Today/pull/1
