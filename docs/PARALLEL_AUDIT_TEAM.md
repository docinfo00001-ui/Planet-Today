# Parallel Audit & Repair Team

## Purpose
Provide independent, repeatable audit lanes for the Planet Today 18-stage release candidate. This is an automated CI audit team, not a set of autonomous production agents. Findings must be reviewed, fixed on the integration branch, and re-tested before they are marked resolved.

## Audit lanes
| Lane | Scope | Required evidence |
|---|---|---|
| Reliability | Runtime queue, leases, retries, worker ownership, recovery | Focused regression tests and full pytest run |
| Security & dependencies | Dependency advisories and repository security posture | pip-audit output; no secrets printed |
| Deployment | Compose topology, persistent volumes, container build | Compose validation and Docker build |
| Code quality | Python syntax/import compilation and maintainability signals | compileall/py_compile result |
| Product & editorial safety | 18-stage acceptance, fact-check gates, human review, rights, bilingual parity, publish controls | Acceptance matrix and explicit evidence; no automation may bypass human approval |
| Release auditor | PR head SHA, CI state, owner-only gates, exact artifact identity | Signed-off handover record with PASS/FAIL/BLOCKED per gate |

## Finding lifecycle
1. Record each finding with a stable ID, severity (P0/P1/P2/P3), affected stage, file/line, evidence, and reproduction.
2. Add a regression test before or with the correction.
3. Apply fixes only on the integration branch; do not merge or deploy automatically.
4. Re-run the affected lane and the full required CI suite.
5. Close only when the test evidence references the exact commit SHA.
6. Escalate credentials, OAuth, host provisioning, human editorial review, rights review, final artifact approval, and public release to the owner.

## Severity and response
- P0: safety, secret exposure, unauthorized publishing, data loss, or critical security issue. Stop release path immediately.
- P1: core workflow/runtime failure or material correctness issue. Fix before any launch.
- P2: degraded or incomplete feature. Fix before production if launch-critical; otherwise track with owner and mitigation.
- P3: cosmetic/documentation issue. Track without blocking critical safety gates.

## Non-negotiable release gates
No merge, OAuth consent, cloud deployment, upload, or public publishing is performed by this workflow. Human fact-checking, editorial approval, voice/media/rights QC, exact-package approval, private-upload verification, backup/restore, monitoring, and rollback evidence remain mandatory.
