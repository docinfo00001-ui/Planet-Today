# Day 2 — Core System Architecture and Database Foundation

## Objective
Implement and test the first local, inspectable core services without claiming production deployment.

## Work packages
1. SQLite persistence layer using Python standard library.
2. Initial relational schema for agents, tasks, stories, sources, claims, approvals, and audit events.
3. Supervisor-facing agent registry.
4. Task lifecycle model with explicit allowed transitions.
5. Unit tests for schema creation, persistence, registry uniqueness, and task transitions.
6. GitHub Actions verification on the committed repository.

## Design constraints
- SQLite is a development foundation only; production database hosting is a later decision.
- No external API credentials or real user data in tests.
- No autonomous public publishing.
- Task and approval status changes must be auditable.
- A commit is not complete evidence until CI runs against the repository checkout and the result is inspected.

## Acceptance criteria
- Database initializes idempotently.
- Required tables and indexes exist.
- Agent registry rejects duplicate IDs.
- Task transitions reject invalid state changes.
- Tests pass in GitHub Actions.
- Day 2 status is updated with run ID, commit, and test result.
