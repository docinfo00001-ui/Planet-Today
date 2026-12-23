# Supervisor Pipeline Checkpoint and Recovery

## Persistence model

The Supervisor creates `agent_pipeline_checkpoints` in the same SQLite database as tasks and handoffs. Each row records:

- Canonical JSON pipeline manifest and SHA-256 digest.
- Next step index and all completed step outputs, run IDs, input/output hashes and statuses.
- A write-ahead `in_progress_index` marker.
- Checkpoint lifecycle: RUNNING, PAUSED, REVIEW_REQUIRED or FAILED.

The checkpoint is committed before a step begins and again after its output and handoff completion have been committed. The completed-step output is retained so downstream input mappings can be reconstructed without re-running prior agents.

## Resume rules

- `resume_pipeline(task_id)` loads the persisted manifest; callers cannot replace it.
- A changed manifest or checksum mismatch is rejected.
- A PAUSED/RUNNING task with no in-flight marker resumes from `next_step_index`.
- A non-null `in_progress_index` blocks automatic replay. A crash during handoff/agent execution may have left an uncertain side effect, so an operator must inspect the task and execution/handoff audit before deciding how to recover.
- Completed pipelines always stop at `REVIEW_REQUIRED`; `publication_permitted` remains false.
- `max_steps` provides bounded worker batches and a deterministic pause boundary for recovery testing.

This is deliberately an at-most-once safety policy for uncertain in-flight steps, not a claim of exactly-once execution. Tool handlers that perform internal writes must still implement their own idempotency. External writes and publication remain separately approval-gated.

## Deployment requirement

The database file must be on persistent storage. The repository's Docker Compose configuration mounts `/data` as the named `newsroom_data` volume and sets `PLANET_TODAY_DB_PATH=/data/planet_today.sqlite3`; recreating the container preserves the checkpoint database as long as that named volume is retained. Deleting the volume or using ephemeral host storage defeats crash recovery.

## Verification

`tests/test_agent_pipeline_recovery.py` simulates a process restart by closing the first SQLite connection, constructing a fresh Supervisor/AgentExecutor/AgentOrchestrator against the same database file, and resuming from the committed checkpoint. It asserts the completed agent is not invoked twice and the resumed pipeline stops at owner review. A second test verifies that callers cannot substitute a changed pipeline definition.
