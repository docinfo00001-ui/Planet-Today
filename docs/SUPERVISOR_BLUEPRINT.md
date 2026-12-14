# Supervisor Blueprint

## Responsibility
The Supervisor is the central coordinator. It plans work, assigns tasks, tracks state, handles retries, enforces gates, and produces operational reports.

## Core modules
1. Task intake and validation
2. Planning and dependency management
3. Agent registry and capability matching
4. Task queue and scheduler
5. Shared memory/context access
6. Status and health monitoring
7. Retry and failure handling
8. Approval gate management
9. Audit and execution reporting

## Task lifecycle
`REQUESTED -> PLANNED -> READY -> RUNNING -> REVIEW_REQUIRED -> APPROVED -> COMPLETED`

Failure path:
`RUNNING -> FAILED -> RETRY_PENDING` or `BLOCKED`.

A task must not move to `APPROVED` without the required reviewer decision. A failed task must retain its error and evidence.

## Safety constraints
- No autonomous public publishing without explicit approval.
- Do not invent sources, facts, or completion status.
- Keep credentials out of prompts, logs, and repository files.
- Record agent identity, inputs/outputs, timestamps, and status changes.

## Status
Design blueprint only. Supervisor runtime is not implemented or tested yet.

## Mandatory language propagation
The Supervisor must preserve the requested language set (Bangla, English, or both) in task state and every specialist-agent handoff. No agent may silently drop or change the selected language. This requirement applies to all current and future agents. See `docs/PROJECT_LANGUAGE_POLICY.md`.
