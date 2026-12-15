# Day 15–18 Acceptance Matrix

| Stage | Implementation | Automated verification | External/owner evidence | Release status |
|---|---|---|---|---|
| 15 Analytics & monetization | Read-only Analytics API client/query, scope validation, normalized metrics, evidence checklist | CI PASS on stage-15 latest commit | Real channel OAuth/report and monetization status not verified | Code foundation complete; account verification pending |
| 16 Persistent deployment | Non-root Docker image, loopback-only ingress, named volumes, read-only hardened services, restart/health checks, daily SQLite backup sidecar, restore utility and Compose security validator | Unit/integration tests and Docker/Compose build/security checks run in integrated CI | No host, TLS, DNS, off-site backup or cloud service deployed | Deployment package prepared; live 24/7 service not active |
| 17 Reliability | Durable SQLite queue, idempotency, atomic claim, leases, retry cap, scheduled reviewed-feed and post-selection script-drafting worker handlers, failure-aware health display | Queue, retry, lease, worker scheduling/execution, persistence, queue-health and cross-stage tests in CI | No production worker host/load/failure drill | Reliability foundation implemented; production soak test pending |
| 18 Controlled launch | Fail-closed evidence checklist and exact artifact SHA-256 match | Missing-evidence and changed-artifact tests PASS | Human reviews, rights, voice/caption QC, owner approval, YouTube private upload, monitoring and rollback evidence pending | BLOCKED; no release or publication |

## Acceptance rule
A stage is not called live or production-verified solely because code and CI pass. External account, host, human-review, and owner-approval evidence must be recorded separately. No PR is merged and no content is uploaded or published by this change.
