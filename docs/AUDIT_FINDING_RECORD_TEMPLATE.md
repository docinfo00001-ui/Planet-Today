# Audit Finding Record — required format

Every audit run must produce one record per finding. Do not silently suppress, auto-dismiss, or downgrade findings to make a workflow green.

## Required fields
- Finding ID: `PT-AUDIT-YYYYMMDD-NNN`
- First seen / last verified (UTC):
- Auditor lane: Reliability / Security / Deployment / Code Quality / Product & Editorial Safety
- Severity: P0 / P1 / P2 / P3
- State: OPEN / INVESTIGATING / FIXED_UNVERIFIED / VERIFIED_FIXED / ACCEPTED_RISK / BLOCKED
- Affected stage(s): one or more of the original 18 stages
- Exact commit SHA and workflow run/job URL:
- Affected file and line(s):
- Observed behavior:
- Expected behavior:
- Root cause (evidence-based):
- Reproduction command / test:
- Impact and exploitability / operational risk:
- Proposed correction:
- Regression test added:
- Verification evidence (must name exact commit SHA and successful job):
- Residual risk / owner-only action:
- Closure reviewer and date:

## Closure policy
- A finding cannot be VERIFIED_FIXED without a regression test or a documented reason a test is not applicable, plus a passing CI result on the exact fix commit.
- A CI failure is a finding, not a successful audit.
- ACCEPTED_RISK requires an explicit owner decision; auditors cannot accept risk on the owner's behalf.
- A blocked external gate remains BLOCKED and must identify the exact owner action and what evidence will close it.
- Do not call a branch or project production-ready solely because code-quality or unit tests pass.

## Run summary
Each audit run must summarize: commit SHA, workflow run ID, each lane's PASS/FAIL/BLOCKED state, finding counts by severity, new/reopened/closed IDs, and launch-gate status. Distinguish code CI from real-host, live-provider, and human-review evidence.
