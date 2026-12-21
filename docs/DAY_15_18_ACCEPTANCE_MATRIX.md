# Day 15–18 Acceptance Matrix

| Stage | Implementation | Automated verification | External/owner evidence | Release status |
|---|---|---|---|---|
| 15 Analytics & monetization | Read-only Analytics API client/query, scope validation, normalized metrics, evidence checklist | CI PASS on stage-15 latest commit | Real channel OAuth/report and monetization status not verified | Code foundation complete; account verification pending |
| 16 Persistent deployment | Non-root Docker image, loopback-only ingress, named volumes, read-only hardened services, restart/health checks, daily SQLite backup sidecar, restore utility and Compose security validator | Unit/integration tests and Docker/Compose build/security checks run in integrated CI | No host, TLS, DNS, off-site backup or cloud service deployed | Deployment package prepared; live 24/7 service not active |
| 17 Reliability | Durable SQLite queue, idempotency, atomic claim, leases, retry cap, scheduled reviewed-feed and post-selection script-drafting worker handlers, failure-aware health display | Queue, retry, lease, worker scheduling/execution, persistence, queue-health and cross-stage tests in CI | No production worker host/load/failure drill | Reliability foundation implemented; production soak test pending |
| 18 Controlled launch | Fail-closed evidence checklist and exact artifact SHA-256 match | Missing-evidence and changed-artifact tests PASS | Human reviews, rights, voice/caption QC, owner approval, YouTube private upload, monitoring and rollback evidence pending | BLOCKED; no release or publication |

## Acceptance rule
A stage is not called live or production-verified solely because code and CI pass. External account, host, human-review, and owner-approval evidence must be recorded separately. No PR is merged and no content is uploaded or published by this change.


## Latest CI evidence — 2026-12-15

- Exact integrated candidate SHA: `1b7b89dd87b32b250575c655fadafe477be2518f`.
- PR workflow run `49556604072`: automated tests, deployment manifest validation, Docker image build, Streamlit startup smoke test, and Groq access preflight all PASS.
- Parallel audit run `49556604478`: reliability, security/dependency, deployment, code-quality, and audit-summary jobs all PASS.
- These results supersede older stage-specific CI references as the latest integrated repository verification. They do not certify live Maya inference, actual newsroom content quality, host deployment, OAuth/channel identity, upload, monitoring, backup restore or public launch.
- Maya 2 Native dependency/inference preflight tooling is implemented, but live model loading and Bangla/English audio review remain pending.
- Production UI now suppresses retry for completed `REVIEW_REQUIRED` packages and exposes available review artifacts for download; tests cover the retry decision and artifact collection.


## Superseding integrated verification — 2026-12-15 (commit 4737d4d5)

- Exact PR #23 candidate SHA: `4737d4d5c4c40a9c53158747d0f14d3dd1836376`.
- Python Tests run `49559029698`: PASS (full regression suite, FFmpeg/ffprobe media checks, deployment manifest/Compose validation, Docker image build, Streamlit smoke test, Groq access preflight without inference).
- Parallel Audit Team run `49559029709`: PASS (reliability, security/dependency, deployment, code-quality and evidence-summary jobs).
- Stages 15–18 repository code remains integrated and automated checks pass on this SHA. External acceptance remains pending: live read-only Analytics and Studio review; real persistent host/DNS/TLS/off-site backup; production worker soak/recovery/alert drills; and all Stage 18 human, owner and launch evidence.
- Additional traceability regression coverage now checks exact approved-script hash and WAV hash on audio metadata, plus generated title/fact visual asset hashes in bilingual production output.
- PR #23 remains Draft/Open/unmerged. No OAuth, deployment, upload, or publication has been performed.


## Superseding integrated verification — 2026-12-15 (exact current PR head)

- Exact PR #23 head: `424db50635a845675653f40f7b5cf3c95a2b9c2e`.
- Python Tests run `49560278352`: PASS, including full regression suite, deployment manifest validation, production Docker image build, Streamlit startup smoke test, and Groq access preflight without inference.
- Parallel Audit Team run `49560287269`: PASS; reliability, security/dependency, deployment, code-quality, and audit evidence summary jobs all passed.
- Audit artifact `16891455230` has SHA-256 `9db60a650f67c1904f2c4a73360b7d1c6e8bb846ed473b2fd6bd41b7d2c355f5`.
- Stages 15–18 repository implementation and automated checks are verified on this exact head. External acceptance remains pending: live Analytics/Studio review; real persistent host/DNS/TLS/off-site backup; production worker soak/recovery/alert drills; and all Stage 18 human, owner, and launch evidence.
- PR #23 remains Draft/Open/unmerged. No OAuth, deployment, upload, or publication has been performed.


## Backup monitoring hardening — 2026-12-15

- Stage 16 backup sidecar now fails fast on backup errors and has a 30-hour freshness/integrity healthcheck; the deployment validator enforces both properties.
- Stage 17/16 automated verification is covered by Parallel Audit Team run `49586159741` on exact integrated head `a0ba2a21027cda339e7373d8ba04322882a387ab`: reliability, security/dependency, code quality, Compose/deployment security, and Docker image build all PASS.
- Live off-site backup replication, alert delivery and restore drills remain external host acceptance evidence. No production host is deployed.
