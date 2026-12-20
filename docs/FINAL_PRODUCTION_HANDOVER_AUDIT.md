# Planet Today — Final Production Handover Audit

Audit date: 2026-12-15
Scope: Original 18-stage roadmap, release-candidate integration, CI evidence, and remaining owner/operator actions.

## Executive status

**Release candidate:** consolidated in PR #23; not merged.
**Automated CI:** commit `c1e12a9a0c0455fde74515c72d627d193e593b88` passed PR run #49552786002 (Groq access, full tests, Compose/deployment validation, Docker build, Streamlit startup) and Parallel Audit run #49552786018 (reliability, security/dependencies, deployment, code quality, audit evidence summary). Push audit run #49552782312 also passed all five jobs. The machine-readable audit report artifact was uploaded for PR run #49552786018 (artifact ID `16885113070`). Later channel-preflight changes are on a newer commit and require fresh CI; the earlier green SHA does not verify those changes.
**Production deployment:** NOT DEPLOYED.
**YouTube channel:** NOT AUTHENTICATED / NOT LIVE-VERIFIED.
**Publication:** NOT PUBLISHED.
**Launch decision:** BLOCKED until the manual gates below have evidence.

A green CI result proves repository tests/build checks only. It does not prove real news accuracy, real TTS quality, owner approval, a deployed always-on service, YouTube account ownership, or a successful private upload.

## Original 18-stage status

| Day | Scope | Repository state | Remaining acceptance evidence |
|---|---|---|---|
| 1 | Foundation/repository | Implemented in release candidate | Owner review and merge of release candidate |
| 2 | Environment/configuration | Implemented; CI config checks | Real host secrets and runtime config verification |
| 3 | Database/memory | Implemented | Production backup/restore drill on target host |
| 4 | Supervisor/orchestration | Durable queue, supervised reviewed-feed collection and post-selection bilingual draft worker wired; not full newsroom orchestration | Other newsroom task handlers, centralized scheduling/monitoring, and live restart/retry validation remain |
| 5 | Research/source collection | Reviewed RSS feeds can now be collected automatically every 15 minutes; briefs remain REVIEW_REQUIRED | Real source coverage, source freshness, attribution and failure handling sign-off |
| 6 | Fact-check/evidence | UI for claim creation, same-story evidence attachment, human assessment, and two-distinct-publisher threshold; selection/worker gates require all claims SUPPORTED | Human verification of truth and publisher ownership/independence on real stories |
| 7 | Editorial selection/review | Review gate implemented | Owner/editor must perform real editorial decision |
| 8 | Script writing | Bilingual script generation is queued automatically after human selection; exact language excerpts and human parity review remain | Human fact/script parity approval for each story |
| 9 | Visual assets | Bilingual title cards plus source-traced fact-scene SVG graphics; Bengali Noto fonts included | Licensed editorial footage/photos, advanced animation/data visuals, rights evidence and human visual review |
| 10 | Voice/narration | TTS adapter and approval-triggered review-only production preview exist | Real Maya inference, Bangla/English pronunciation, voice quality and final audio sign-off |
| 11 | Video assembly | FFmpeg multi-scene title+fact slideshow assembly with proportional scene timing and synthetic E2E test | Real-story playback review; confirm visual pacing against narration |
| 12 | Quality control | Technical media QC plus SRT structure/timeline/text parity checks | Forced audio alignment, source truth, visual rights and bilingual human QC |
| 13 | YouTube API | OAuth/API client and tests integrated | Owner OAuth consent, channel identity verification and live read-only API smoke test |
| 14 | YouTube publishing | Approval-bound upload adapter, package fingerprint and post-upload verification implemented | Owner signs exact final video+metadata; private upload test; verify processing and privacy in Studio |
| 15 | Analytics/monetization | Read-only analytics client and evidence checklist implemented | Live Analytics report, Studio eligibility evidence and policy review |
| 16 | Persistent deployment | Docker/Compose, persistent volumes, healthcheck, local backup/restore utility and runbook | Owner/operator provisions host, DNS, TLS, firewall, off-site backups, secrets and 24/7 monitoring |
| 17 | End-to-end reliability | Durable queue, scheduled reviewed-feed handler, retries, leases, failure-aware health and synthetic tests | Additional task handlers, production load/restart/outage/duplicate/recovery drills and alert integration |
| 18 | Controlled launch | Fail-closed evidence gate with exact artifact hash implemented | Collect all evidence; owner approves release; controlled private launch then separate public approval |

## Additional engineering work completed in the release candidate

- Added a supervised background worker that schedules 15-minute collection jobs only for feeds explicitly marked REVIEWED and active. It re-checks feed approval at execution time, uses the durable idempotent queue, and records generated briefs as human-review-required.
- Added automatic bilingual AI analysis/script drafting after a human approves a research brief and selects it; this requires the configured Groq-compatible key and leaves output in DRAFT_REVIEW_REQUIRED with no parity sign-off or publication. The worker does not approve stories or publish.
- Approving a parity-reviewed script for production now triggers the review-only audio/video workflow automatically; if the Maya runtime is unavailable, the workflow returns a blocker and can be retried after runtime setup.
- Added worker tests for reviewed-feed filtering, idempotent schedule slots, restricted-feed re-check, and safe task execution.
- Integrated structural SRT validation into media QC: sequential cues, valid timing, no overlaps, media-duration bounds, and exact caption/script text parity. QC explicitly reports proportional timing and that forced alignment remains unverified.
- Added bilingual fact-scene SVG generation with canonical fact IDs/source provenance and multi-scene FFmpeg slideshow assembly; visual scene timing is explicitly estimated.
- Hardened Compose ingress by binding Streamlit to host loopback only. Worker and backup containers use read-only root filesystems and no-new-privileges.
- Added a deployment validator and CI gate for loopback ingress, persistent volumes, worker/backup services, and container hardening; the runtime worker now has its own process healthcheck.
- Queue health now degrades when terminal failures or expired leases exist; the newsroom sidebar surfaces failed task and lease counts.

## Verified automated evidence

- PR #23 run #49552786002 on code SHA `c1e12a9a0c0455fde74515c72d627d193e593b88`: Groq auth/model-access, automated test suite, Compose/deployment validation, Docker image build, and Streamlit startup smoke all completed successfully.
- Parallel Audit PR run #49552786018 on the same SHA: Reliability auditor, Security/dependency auditor, Deployment auditor (including Compose and production image build), Code quality auditor, and Audit evidence summary all completed successfully. The summary uploaded `audit-report.json` as artifact ID `16885113070`.
- Parallel Audit push run #49552782312 also completed all five jobs successfully on the same SHA.
- A new safety regression test and pre-upload channel identity check were subsequently committed as `ef666e76f82a1ce8c4b9bd2bdd1d786b65321f02` and `01935f50c77997d06ba6513380a55b196eb7dbbc`. These commits are not covered by the above CI evidence until fresh workflows finish.
- This run resolves the previously observed two SRT caption-validation failures and one end-to-end newsroom QC assertion failure. No test assertions were removed or weakened to obtain the pass.
- The workflow run is repository CI evidence only; it does not certify live provider inference, a deployed host, YouTube OAuth, or publication.

- Day 15 dependency-alignment PR and push runs: test and Groq authentication jobs passed.
- Day 16–18 dependency-alignment PR and push runs: test and Groq authentication jobs passed.
- The earlier Day 16–18 run also passed test, Docker/Compose validation/build and Streamlit startup smoke test.
- PR #23 creates a single release candidate based on the Day 1–12 integration and includes Days 13–18.
- The consolidated candidate at SHA `c1e12a9a0c0455fde74515c72d627d193e593b88` is CI-verified. The current branch head has advanced to `01935f50c77997d06ba6513380a55b196eb7dbbc`; re-verify CI on that exact head before treating the current candidate as CI-green.

## Consolidation finding

Earlier PRs #18–#22 were parallel stage branches. They have been marked as superseded by PR #23 and left open for traceability; do not merge them individually. PR #22 already contained the Day 1–12 integration and Day 15–18 changes, but not the Day 13 and Day 14 source/tests. PR #23 is the consolidated branch targeting `main`, and adds the missing Day 13/14 implementation, tests and plans. Original PRs remain open/unmerged as historical review branches. Do not merge the parallel PRs individually; review the consolidated PR #23 as the single release candidate.

Owner-only manual actions are also listed in `docs/OWNER_OPERATOR_MANUAL_HANDOVER.md`.

## Owner/operator handover — only genuinely external actions

1. **GitHub release approval:** review and merge PR #23 when its checks pass and the owner is satisfied. No merge has been performed.
2. **Google/YouTube credentials:** create/provide OAuth client credentials securely, configure the host secret/file paths, and personally complete Google consent. Never commit client secrets or tokens.
3. **Channel verification:** verify the authenticated channel ID/name is the intended Planet Today channel; retain evidence.
4. **Real production story review:** choose a real story and approve source evidence, factual claims, editorial selection, bilingual scripts, voice, visuals, rights and subtitles.
5. **Real media validation:** run actual Maya/TTS inference and inspect both Bangla and English narration; confirm subtitle synchronization and final MP4 playback.
6. **Infrastructure:** provision and secure the 24/7 host; configure DNS/TLS/reverse proxy/firewall, access password, secrets, disk monitoring and off-site backup destination.
7. **Operational drills:** perform restore-to-separate-database, restart/recovery, provider outage, queue retry, duplicate request and rollback tests on the real host.
8. **Private upload acceptance:** approve the exact artifact and metadata package fingerprint; perform a private upload only after approval; confirm channel, visibility, processing and playback in YouTube Studio.
9. **Analytics/monetization:** run read-only Analytics queries and inspect current monetization requirements/status in YouTube Studio. Do not infer eligibility from checklist completion.
10. **Launch authorization:** review the complete evidence bundle and explicitly authorize any public release. Public publishing is a separate approval from private upload.

## Release blockers that code cannot honestly self-certify

- Human editorial judgment, factual correctness, rights/licensing and bilingual voice/subtitle quality.
- Google account ownership and OAuth consent.
- A paid/free host choice, credentials, DNS/TLS and off-site backup destination.
- Live service monitoring, restore/rollback drills and real-world reliability.
- Explicit owner approval of the exact final artifact and metadata; explicit separate public-release approval.

## Remaining engineering work (not owner/manual actions)

- Integrated CI is green for code SHA `c1e12a9a0c0455fde74515c72d627d193e593b88`; retain this as the last fully verified code baseline. Re-run full checks after the later channel-preflight changes on current head `01935f50c77997d06ba6513380a55b196eb7dbbc`.
- Run a production-like E2E on a real source only after an operator has provisioned the host and enabled a reviewed feed; inspect resulting briefs and media.
- Implement additional task handlers only where the workflow can safely automate without bypassing editorial/owner approval.
- Validate worker supervision, lease heartbeat/long-running task behavior, metrics/alerts, and off-host backup integration in a real host environment.

## Final release rule

The project may be called **repository-integrated and CI-verified** only after PR #23's latest checks pass. It may be called **production-deployed** only after the real host and operational evidence exist. It may be called **launch-ready** only after every applicable evidence gate passes. It may be called **launched/published** only after the owner explicitly approves and the platform confirms the corresponding publication state.

No OAuth consent, upload, public publication, deployment, or PR merge is performed by this audit.


## New safety finding — YouTube upload channel preflight

- Finding: `PT-AUDIT-20261215-001` · Severity: P1 · State: FIXED_UNVERIFIED.
- Observation: the upload adapter previously checked the target channel only after the upload call. A mismatched authenticated OAuth channel could therefore receive the video before the post-upload check detected the mismatch.
- Correction: the adapter now fetches the authenticated channel identity and compares it with the approved target channel before calling the upload endpoint.
- Regression coverage: test `test_upload_adapter_blocks_wrong_authenticated_channel_before_upload` asserts the upload endpoint is never called when the authenticated channel differs.
- Commits: regression test `ef666e76f82a1ce8c4b9bd2bdd1d786b65321f02`; correction `01935f50c77997d06ba6513380a55b196eb7dbbc`.
- Verification: pending fresh CI on the exact current head. Do not close this finding until the regression test and full suite pass on that SHA.


## Latest verified release-candidate evidence — 2026-12-15

- Exact candidate SHA: `6297e61bf7bb502863b465cc91f93e865b1cf618` on `integration/production-readiness-all-stages`, PR #23.
- Python tests workflow run `49554608028`: all jobs passed, including the full automated test suite, Groq credential/model-access preflight (no inference), persistent deployment manifest validation, production Docker image build, and Streamlit startup/health-endpoint smoke test.
- Parallel Audit Team workflow run `49554608267`: reliability, security/dependency, code quality, deployment/Compose/security/Docker-build, and audit evidence summary jobs all passed.
- Machine-readable audit artifact: `planet-today-audit-report-49554608267`, artifact ID `16885882547`, SHA-256 `b9c8fa928075461ff9cbb972be549bb81505d9eea628203a0fc0d0d9bd3f0592`.
- Review manifest implementation: every newsroom workflow outcome writes a JSON integrity inventory with available English/Bangla video, caption, audio, title visual and fact-visual artifact paths, byte sizes and SHA-256 hashes. Hashing streams files in 1 MiB chunks. The manifest explicitly remains `NOT_PUBLISHED` and requires owner approval; a hash is not an editorial, rights or publication approval.
- Regression test verifies both generated MP4 hashes match the manifest and that caption hashes exist. The end-to-end media test ran with FFmpeg/ffprobe in CI as part of the successful test job.
- YouTube upload channel-preflight finding `PT-AUDIT-20261215-001`: pre-upload identity check and regression test are covered by the passing full test suite; state CLOSED for repository-level behavior. Live OAuth/channel verification remains untested and owner-only.
- PR #23 remains Draft/Open and unmerged. CI verifies this exact repository commit only; it does not establish a deployed host, live Maya inference, source truth, rights clearance, human bilingual media acceptance, YouTube OAuth/private upload, operational restore/rollback or public launch.


## Superseding verification update — 2026-12-15 (latest head)

This section supersedes older CI-status statements above wherever they describe a prior SHA as the latest verified head.

- Current verified branch head at audit time: `1b7b89dd87b32b250575c655fadafe477be2518f` on `integration/production-readiness-all-stages`, PR #23.
- PR test workflow run `49556604072`: test job PASS. The full regression suite, persistent deployment manifest validation, production Docker image build, and Streamlit startup smoke test all completed successfully. Groq API key/model-access preflight also passed without inference.
- Parallel audit workflow run `49556604478`: reliability auditor PASS (runtime queue/worker regression plus full suite); security/dependency auditor PASS; deployment auditor PASS (Compose validation, deployment security invariants and production image build); code-quality auditor PASS (Python compilation); audit evidence summary PASS and machine-readable report uploaded.
- Maya runtime preflight helper `scripts/verify_maya_runtime.py` and tests are implemented. Dependency-only preflight does not load model weights. Actual Maya model loading and bilingual inference remain NOT VERIFIED against a real compatible CUDA/GPU runtime. Current app adapter is in-process; no separate GPU service is connected.
- Production UI retry behavior is now status-aware: completed `REVIEW_REQUIRED` packages do not offer a retry; retries are offered for blocked statuses. Existing review manifest, English/Bangla MP4/SRT and WAV artifacts are exposed through download controls when present. Regression tests cover these behaviors.
- PR #23 remains Draft/Open and unmerged. No production host deployment, OAuth consent, live channel verification, upload, or publication occurred.
- CI PASS is repository evidence only. Stages 10–12 still require real bilingual voice/media playback, forced-alignment/subtitle synchronization, rights review and human QC. Stages 13–18 retain the external gates listed above.


## Superseding verification update — 2026-12-15 (commit 4737d4d5)

This is the latest repository verification baseline and supersedes all earlier SHA/run references above.

- Exact PR #23 head: `4737d4d5c4c40a9c53158747d0f14d3dd1836376` on `integration/production-readiness-all-stages`.
- Python Tests workflow run `49559029698`: test job PASS, including full automated regression suite, FFmpeg/ffprobe media verification, Compose/deployment manifest validation, production Docker image build, and Streamlit startup/health smoke test. Groq credential/model-access preflight also PASS without running inference.
- Parallel Audit Team workflow run `49559029709`: reliability, security/dependency, deployment/Compose/security/Docker-build, code-quality, and audit evidence summary jobs all PASS.
- Latest changes add exact approved-script SHA-256 binding to bilingual audio metadata, WAV-byte SHA-256 checksums, and SHA-256 provenance for generated bilingual title/fact SVG assets. Regression tests verify audio-to-script/editorial binding and visual file hashes in the bilingual production output.
- Finding `PT-AUDIT-20261215-001` (pre-upload authenticated-channel identity check) remains covered by the full passing suite; repository-level regression is verified. Live OAuth/channel identity remains untested and owner-only.
- PR #23 remains Draft/Open and unmerged. No production deployment, OAuth consent, upload, or publication occurred.
- Remaining non-CI gates are unchanged: real Maya GPU inference and bilingual voice review; real-story factual/editorial and visual-rights review; actual audio/video playback and forced-alignment subtitle sync; owner OAuth/channel verification; persistent host, off-site backup, monitoring, restore/rollback drills; exact-package owner approval and separate public-release authorization.

CI PASS certifies this repository SHA and the listed automated checks only. It does not mean production-deployed, launch-ready, or published.


## Superseding verification update — 2026-12-15 (exact current PR head)

This section supersedes all older statements above about the latest branch head or pending CI for the release candidate.

- Exact PR #23 head: `424db50635a845675653f40f7b5cf3c95a2b9c2e` on `integration/production-readiness-all-stages`.
- Python Tests workflow run `49560278352`: PASS. Both `groq-auth-check` and `test` jobs completed successfully. The test job completed the full automated test suite, persistent deployment manifest validation, production Docker image build, and Streamlit startup smoke test. Groq key/model-access preflight passed without model inference.
- Parallel Audit Team workflow run `49560287269`: PASS. Reliability, Security and Dependency, Deployment, Code Quality, and Audit Evidence Summary jobs all completed successfully. Deployment checks included Compose validation, deployment security invariants, and production image build; reliability included runtime queue/worker regressions and the full test suite.
- Machine-readable audit artifact: `planet-today-audit-report-49560287269`, artifact ID `16891455230`, SHA-256 `9db60a650f67c1904f2c4a73360b7d1c6e8bb846ed473b2fd6bd41b7d2c355f5`.
- The latest code behavior at parent source commit `4737d4d5c4c40a9c53158747d0f14d3dd1836376` includes approved-script/audio SHA-256 traceability, WAV-byte checksums, visual asset hashes, and the pre-upload authenticated-channel identity guard. The current head adds evidence documentation only; both CI workflows passed against the exact current head.
- Finding `PT-AUDIT-20261215-001` is CLOSED for repository-level behavior: the regression test proving that a mismatched authenticated channel blocks upload passed in the full test suite. Live OAuth and real channel identity remain unverified and owner-only.
- PR #23 remains Draft/Open and unmerged. No production host deployment, OAuth consent, live channel verification, upload, or publication occurred.
- Remaining external acceptance gates remain: live Maya GPU inference and bilingual voice review; real-story factual/editorial and visual-rights review; actual MP4 playback and forced-alignment subtitle sync; owner OAuth/channel verification; persistent host, off-site backup, monitoring, restore/rollback drills; exact-package owner approval and separate public-release authorization.

CI PASS certifies this exact repository head and the listed automated checks only. It does not mean production-deployed, launch-ready, or published.


## Supervisor persistence finding and verified correction — 2026-12-15

- Finding: `PT-AUDIT-20261215-002` · Severity: P2 · State: FIXED_AND_CI_VERIFIED.
- Root cause: `Supervisor.__init__` created a new empty in-memory `AgentRegistry` on every process start, even though agent definitions were persisted in SQLite. After a restart, valid previously registered agents appeared unknown and could not be assigned to new tasks.
- Reproduction: test-only commit `068025128c367f64069d0cc7b001dceb6f138ca3`; Python Tests run `49584589526` failed exactly the new restart/rehydration test (188 passed, 1 failed). The failure showed `KeyError: Unknown agent: research` after reopening the same SQLite database.
- Correction: commit `7e9ba791a7bd071d5192f3185e7e349e0bf617a1` reloads persisted agent ID, name, role and enabled state into the registry during Supervisor initialization.
- Regression verification: Python Tests run `49584849624` passed, with `189 passed in 4.78s`; deployment manifest validation, production Docker image build, and Streamlit startup smoke test also passed.
- Parallel Audit Team run `49584849620` passed all five jobs: Reliability, Security/Dependencies, Deployment, Code Quality and Audit Evidence Summary. Audit artifact ID `16901468321`, SHA-256 `239f78e0f237952d20313cae6cf90ce2efd1982d9b60115b3aaaf61747f2d5b7`.
- This closes the registry rehydration defect for repository behavior. It does not turn the Supervisor into a full autonomous newsroom orchestrator: current worker handlers remain scoped to reviewed-feed collection and selected-brief draft generation. Additional task handlers and live host restart/lease/monitoring drills remain outstanding.
- PR #23 remains Draft/Open/unmerged. No production deployment, OAuth, upload or publication occurred.


## Backup reliability finding and verified correction — 2026-12-15

- Finding: `PT-AUDIT-20261215-003` · Severity: P1 · State: FIXED_AND_CI_VERIFIED.
- Root cause: the backup sidecar loop continued sleeping after a failed backup command and had no freshness/integrity healthcheck. The container could remain running while the newest backup was missing, stale or corrupt.
- Reproduction: test-only commit `9112bc780dbef18435ee8d0f0fb949c0f1db0855`; Python Tests run `49585839889` failed four new tests (189 passed, 4 failed), covering missing freshness function, missing backup healthcheck and missing fail-fast behavior.
- Correction:
  - Added `verify_recent_backup`, which checks that a retained SQLite backup exists, is within the configured maximum age, and passes SQLite integrity validation.
  - Backup sidecar now runs with `set -e`, so a backup error exits the process and allows Docker's `restart: unless-stopped` policy to retry rather than silently sleeping.
  - Added a Compose healthcheck that verifies the newest backup is integrity-valid and no older than 30 hours; healthcheck interval is 30 minutes.
  - Deployment validator now rejects a backup service without a healthcheck or fail-fast command.
- Exact integrated head: `a0ba2a21027cda339e7373d8ba04322882a387ab`.
- Verification: Parallel Audit Team run `49586159741` PASS on that exact SHA. Reliability auditor (runtime regression and full suite), security/dependency auditor, code-quality auditor, deployment auditor (Compose validation, security invariants and production Docker image build), and audit evidence summary all passed. Audit artifact ID `16901743384`, SHA-256 `e99e906cb1da956d6d0cb82d0e11eaea562e0396c97cdd0152d9ef60abe32229`.
- This verifies repository behavior and container build only. No live host backup has run; off-site replication, alert delivery and restore drills remain unverified and require the real host.
- PR #23 remains Draft/Open/unmerged. No deployment, OAuth, upload or publication occurred.

## Superseding exact-head verification — 2026-12-15 (commit 3d61f8a5)

This section supersedes earlier statements in this document that identify older commits as the latest CI-verified baseline.

- Exact PR #23 head verified: `3d61f8a5074e4144ef12313cac07b4fd03e388b6`.
- Python Tests pull_request run `49587558645`: completed SUCCESS; `groq-auth-check` and `test` jobs both succeeded.
- Parallel Audit Team push run `49587541265`: completed SUCCESS; Reliability, Code Quality, Deployment, Security and Dependency, and Audit Evidence Summary jobs all succeeded.
- Parallel Audit Team pull_request run `49587558643`: completed SUCCESS; the same five audit jobs all succeeded.
- The README development-install instructions now distinguish runtime dependencies from development/test dependencies; pytest is installed through `requirements-dev.txt`.
- PR #23 remains OPEN and DRAFT; it has not been merged. Production deployment remains NOT DEPLOYED. No Google OAuth consent, YouTube upload, or publication has been performed.
- These green workflows verify the repository state at the exact SHA above. They do not certify real Maya inference, bilingual human audio review, factual/editorial approval, visual rights, forced caption alignment, persistent host deployment, off-site backup/restore, monitoring, rollback, live OAuth/channel identity, Analytics, or owner launch approval.

## Remaining acceptance status

The original 18-stage roadmap remains unchanged. Repository implementation and automated verification have advanced, but the project is not launch-ready until the outstanding real-world and owner-controlled acceptance evidence listed above is collected. Keep PR #23 unmerged and all publishing gates closed until explicit owner authorization.


## Superseding exact-head audit — 2026-12-16 (commit a14eaddf)

This entry supersedes earlier statements in this document that name an older PR #23 head or CI run as current.

- Exact PR #23 head checked: `a14eaddf414ed21baa52fa7a998d5cd27ff3effb` on `integration/production-readiness-all-stages`.
- Python Tests pull_request run `49631413061` (#454): SUCCESS. The test job, Groq credential/model-access preflight (no inference), FFmpeg installation, full pytest suite, Compose validation, Docker image build, and Streamlit startup/health smoke test all succeeded.
- Parallel Audit Team pull_request run `49631413014` (#196): SUCCESS. Reliability (focused queue/worker tests and full suite), Security/Dependency, Deployment (Compose/security validation and image build), Code Quality, and Audit Evidence Summary all succeeded.
- PR #23 is OPEN, DRAFT, UNMERGED; base is `main`; head is `a14eaddf`. No deployment, OAuth consent, YouTube upload, or publication was performed.
- This is repository-level CI evidence only. The live Maya GPU inference, human bilingual voice/media/rights review, real host provisioning, off-site backup and restore, monitoring/alert delivery, rollback drills, Google OAuth/channel identity, Analytics evidence, and owner launch approval remain unverified/external.
- The stage audit still identifies incomplete orchestration: additional newsroom task handlers, centralized scheduling/monitoring, and live restart/retry validation remain. Do not mark Stage 4 or Gate 1 complete on the basis of CI alone.
- A stale-evidence defect was found in this handover: previous superseding sections named earlier commits as latest. This entry is the current exact-head record; future commits must append a new exact-SHA verification only after their own workflows complete.

## Current disposition

Repository CI: PASS on exact head `a14eaddf`. Production deployment: NOT DEPLOYED. Launch readiness: BLOCKED pending the evidence above and the owner-only actions in the handover checklist. Publishing remains disabled without explicit owner approval.


## Latest engineering continuation — 2026-12-16

- Latest release-candidate head: `840cbfd7b22433e8e3a6cd834d9ae10227f6c57f` (PR #23, open/draft/unmerged).
- Verified on the immediately preceding head `21ba5dfb63da7d38c5f8086f1e62f56f6d23e6b3`: Python automated tests, Streamlit startup smoke test, Docker image build, Groq authentication/model listing, and the reliability, security/dependency, deployment and code-quality audit lanes passed.
- The audit-evidence-summary job failed on that head. The report-generation job had no explicit Python setup. Updated `.github/workflows/parallel-audit.yml` to install Python 3.11 and validate the generated JSON evidence report before upload (commit `d37a41ad6de6ba65fd8686b30f9837b12e87810d`). Exact-head verification of this workflow correction is pending.
- Added a regression test for two blocked production retries occurring within the same second. It reproduced a collision in timestamp-based idempotency keys. Fixed retry idempotency to key off the previous task ID (test commit `dbd5410f0568587f17f1dce9ed43020c06ee7391`; fix/current head `840cbfd7b22433e8e3a6cd834d9ae10227f6c57f`).
- GitHub Actions runs triggered for `d37a41a` and `840cbfd` returned failed job states with no step records/logs available through the connected GitHub interface, including after retrying failed jobs. Treat this as **CI execution unverified / infrastructure-level failure suspected**, not as a code pass and not as a diagnosed root cause. Do not close any finding based on these runs.
- The result-persistence migration, worker result retrieval in Production Studio, and retry-after-blocked workflow are implemented; their initial exact-head reliability regression suite passed on `21ba5df`. The additional same-second retry-collision test/fix on `840cbfd` still requires a valid CI run.
- No merge, deployment, OAuth consent, YouTube upload, or publication has occurred. Gate 1 remains open. Human voice/media review, live-host recovery drills, off-site backup, alerting and owner approvals remain external acceptance gates.


## Worker health hardening — 2026-12-16

- Added a dedicated runtime-worker health probe that checks a fresh heartbeat, repeated loop errors, SQLite-backed queue health, terminal task failures, and expired leases.
- Replaced the Compose worker's process-exists-only probe with the queue-aware health probe. The worker now atomically writes a heartbeat after each scheduler/worker loop; three consecutive loop errors make the probe unhealthy.
- Added regression coverage for fresh/stale heartbeat, repeated loop errors, terminal queue failures, and atomic heartbeat publication.
- Implementation commits: `71ec876a` (tests), `7694a4c5` (probe), `59b798e1` (heartbeat), `0d02f255` (Compose), `88384ff9` (heartbeat test).
- Exact latest head at this entry: `88384ff9be27bb3d39fdf9060dac978d467aa358`. The Python Tests push run `49833320776` failed in 3 seconds; both jobs report no steps and no log URLs. Earlier latest-head push and pull_request runs likewise failed in 3–5 seconds with no job steps/logs. The evidence does not identify a source-code failure or a runner/platform root cause. Treat all new changes as **CI-unverified** until a run exposes actual execution steps and passes.
- Gate 1 remains OPEN. Do not mark the worker-health finding closed until exact-head tests, Compose validation and Docker healthcheck behavior are verified.
- No merge, deployment, OAuth consent, YouTube upload, or publication has occurred.


## Supervisor and worker-health findings — 2026-12-16

- Added Supervisor regression tests and guards: a new task must enter through `REQUESTED`, and disabled agents cannot receive new assignments. This closes two lifecycle/assignment bypasses found during Gate 1 review (test commit `c481d157`; fix `70f0e14d`).
- Worker-health hardening now includes a missing-database fail-closed check and a regression test ensuring the probe does not create an empty database while checking health (test `f6b4844e`; fix `ce214310`).
- The health probe checks heartbeat age, consecutive scheduler-loop errors, queue terminal failures and expired leases. Compose no longer treats a surviving Python process as proof that the worker is healthy.
- Latest tested code head before this audit note: `ce214310b0415d7d929e501c4b78af5548012100`. Both push and pull_request Python Tests and Parallel Audit Team runs are failed. Earlier exact run inspection shows jobs finishing within seconds with no step records and no job log URLs. No evidence yet identifies a failing source-code step or confirms a GitHub runner/platform cause. New changes remain CI-UNVERIFIED.
- Gate 1 remains OPEN. No merge, deployment, OAuth consent, YouTube upload, or publication has occurred.


## Read-only health probe and Actions runner diagnosis — 2026-12-16

- Added regression tests proving the worker health probe must reject an existing but empty SQLite file without creating the queue schema, and must fail closed for a corrupt database.
- Reworked `scripts/runtime_worker_healthcheck.py` to open SQLite in explicit read-only mode, run `PRAGMA quick_check`, require the existing `runtime_tasks` table, and inspect terminal failures/expired leases without invoking the mutating queue-store initializer. Code commit: `4489e7d9`; tests commit: `8e966641`.
- Inspected raw GitHub Actions job payloads for runs `49833695347` and `49833695075`. Every job has `runner_id: 0`, blank `runner_name`, and an empty `steps` array. The workflow job log endpoint returns 404 BlobNotFound. Both workflows start and fail within seconds without any runner executing a step. This is evidence of a runner allocation/execution-start failure, not evidence of failing application tests. The available GitHub connection cannot inspect repository Actions permissions or runner administration endpoints, so the external runner cause cannot be corrected from this session.
- The source changes and newly added tests remain CI-UNVERIFIED until a GitHub-hosted runner actually executes them. Do not rerun blindly or mark tests green.
- Gate 1 remains OPEN; no merge, deployment, OAuth consent, YouTube upload, or publication has occurred.


## Production image import-path correction — 2026-12-16

- Gate 1 image inspection found a concrete deployment defect: the project uses a `src/planet_today` package layout, but the production Dockerfile installed only `requirements.txt` and never installed the project package. Pytest's configured `pythonpath = ["src"]` masks this in CI tests, but it does not configure the runtime container. The Streamlit app, runtime worker and worker health probe import `planet_today`, so the image could build successfully and still fail at process startup with `ModuleNotFoundError`.
- Fixed the image build by installing the local project after copying source (`python -m pip install .`). Added a Docker-image smoke test to import the runtime package, worker and health probe and execute `python -m scripts.runtime_worker --help`.
- Commits: `cb5941f8` (Dockerfile package install), `08bff118` (container import smoke test).
- Exact head `08bff11895e085bffb877ffe5a35025fc91925ab` still has GitHub Actions jobs failing before runner assignment: raw job records show `runner_id: 0`, blank runner name, and empty steps for every job. The new Docker smoke test has therefore not executed. Treat the package-install correction as implemented but CI-unverified.
- The worker health probe is now read-only and fail-closed; regression tests cover empty/corrupt DB cases, but those tests are likewise CI-unverified.
- Gate 1 remains OPEN. No merge, deployment, OAuth consent, YouTube upload, or publication has occurred.


## Task and agent input validation — 2026-12-16

- Added Task model validation for non-empty task identifiers/titles and valid initial lifecycle states. Added AgentRegistry validation requiring non-empty agent names and roles.
- Regression tests were added first, followed by implementation commits `550ce21b` + `a079665a` for Task validation and `88218355` + `fc3c77df` for AgentRegistry validation.
- Latest exact source head at this audit note: `fc3c77df7550835ebe27e38d2c0dec5ce2bc148d`. The latest Python Tests run `49834981255` again ended before any runner was assigned; raw job records show `runner_id: 0`, blank runner name and empty steps. Thus the newly added tests and fixes are still CI-unverified.
- Docker packaging correction, read-only worker health probe, Supervisor lifecycle guards and queue retry idempotency changes are implemented but not certified by a successful test run on the current branch head.
- Gate 1 remains OPEN. No merge, deployment, OAuth consent, YouTube upload, or publication has occurred.


## Supervisor registry transaction consistency — 2026-12-16

- Added a regression test simulating an SQLite trigger failure during agent registration. The prior implementation mutated the in-memory registry before the database write; a failed write could leave the Supervisor believing an agent existed when no durable row existed.
- Fixed registration to validate first, persist agent and audit event in one guarded transaction, roll back on storage failure, and update the in-memory registry only after commit.
- Test commit `7db13905`; implementation commit `f0a14387`. Exact current head at this note: `f0a14387ad5382a302221fb1764b121b1ff3ea11`. Awaiting a new hosted-runner execution; prior runs on this branch family failed with runner_id 0 and no executed steps.
- Gate 1 remains OPEN. No merge, deployment, OAuth consent, YouTube upload, or publication has occurred.


## Follow-up Gate 1 finding — supervisor transition rollback (2026-12-16)

- Added a regression test that simulates an audit-event insert failure during a task status transition.
- Fixed `Supervisor.transition_task` so any persistence or audit failure rolls back the SQLite transaction and restores the in-memory task status to its prior value.
- Regression test commit: `3b043ecf67af3b9ef0ea3db61e1e5073dd1ff0dd`.
- Fix commit / current branch head at this update: `b8afb83c8ecf99d574546ce73328b406e37af09f`.
- Verification status: CI-UNVERIFIED. On this exact head, GitHub Actions jobs again failed before execution: runner IDs were `0`, runner names empty, and step arrays empty. No code/test conclusion can be drawn from those runs.
- Owner-side infrastructure check required: inspect repository Settings → Actions → General for Actions/hosted-runner availability and any organization policy restrictions. No setting change or runner configuration change has been made by this audit.


## Exact-head CI and access diagnostic — 2026-12-16 (supersedes prior owner-settings note)

- Current branch head before this audit update: `0ebc32a8a4399eec1c1ab224c2e2b4631c5ef342`. Python Tests run `49836336685` (attempt 2) and Parallel Audit Team run `49836336672` both completed FAILURE.
- Raw GitHub job payloads for all seven jobs show `labels: ["ubuntu-latest"]`, `runner_id: 0`, blank `runner_name`, and `steps: []`. Each job failed within seconds. This confirms that no workflow step ran; it does not identify why the hosted runner was not assigned.
- Fetching the job logs for all seven jobs returned `404 BlobNotFound`. There are no executable test results or code-level failure messages available from these runs.
- The workflow files specify GitHub-hosted `ubuntu-latest` runners. A self-hosted runner is not a prerequisite for these workflow definitions; do not instruct the owner to create one based on this evidence.
- A read-only cloud-browser inspection of repository Actions settings and account billing was attempted, but GitHub was signed out and the secure sign-in card expired. Repository, Actions, settings and billing pages returned “Page not found” in that unauthenticated session. Actions permissions, billing usage, payment status, account runner restrictions and repository hosted-runner policy remain NOT OBSERVABLE. No settings were changed and no credentials were viewed.
- A blind failed-job retry was already performed; it reproduced the same pre-step failure. Further blind retries are not a fix.
- Required owner-side manual diagnostic: open the [Python Tests run](https://github.com/docinfo00001-ui/Planet-Today/actions/runs/49836336685) or [Parallel Audit Team run](https://github.com/docinfo00001-ui/Planet-Today/actions/runs/49836336672) while signed into GitHub, open one failed job, and read the top-level annotation/reason. Also inspect personal Settings → Billing and plans → Usage and payment status, plus repository Settings → Actions → General for hosted-runner availability/policies. Share only the exact non-secret error text; never share passwords, tokens, or secret values. This is the minimum manual gate needed because the current GitHub connector does not expose the check-run annotations or account billing settings, and the cloud browser was unauthenticated.
- README project-status paragraph corrected in commit `01f2ecaecb48a06f52ab7b3cb92d59590ffb4a61` so historical green CI on `fb43e44` is not incorrectly presented as current-head verification.
- All code changes after the last verified green commit remain CI-UNVERIFIED. Gate 1 remains OPEN. PR #23 remains open/draft/unmerged. No merge, deployment, OAuth consent, YouTube upload, or publication has occurred.


## Superseding Day 10 voice-engineering update — 2026-12-20

The original Day 10 row above described the TTS adapter as code-only and required a separate GPU runtime to be connected. The current voice-engineering branch adds that missing repository-side integration:

- Dedicated Dockerfile.voice builds the runtime-worker with the pinned Maya 2 Native CUDA inference engine; the Streamlit newsroom remains CPU-only.
- Compose reserves an NVIDIA GPU for runtime-worker and persists the Hugging Face model cache across restarts.
- The existing approval-triggered bilingual production preview now resolves validated English/Bangla voice profiles from configuration and calls the in-process Maya engine inside that GPU worker.
- Technical audio validation now rejects invalid, silent, too-short or out-of-range WAV output, writes atomically and records script/audio hashes plus duration/RMS/peak measurements.
- Runtime preflight checks model dependencies, CUDA and VRAM without downloading/loading weights unless inference is explicitly requested.
- A 12-clip bilingual voice audition tool compares six candidate voices in each language and emits a manifest plus ZIP bundle for owner listening review.
- The engine is pinned to an upstream commit; its model weights are downloaded only on first explicit inference and stored in a persistent cache. No paid hosted TTS or eSpeak fallback is introduced.

**Updated Day 10 status:** repository-side voice integration and automated technical gates are implemented on the voice feature branch; exact-head CI, CUDA image build on the target host, real GPU inference, accent/naturalness/script-fidelity listening review, and final owner voice selection remain NOT VERIFIED. The upstream roster confirms Bengali and English training for the shortlisted voices, but does not guarantee standard Bangladeshi pronunciation or Modern RP/BBC-style English.

See docs/VOICE_OPERATIONS.md and docs/VOICE_MODEL_RESEARCH.md for the full implementation and owner acceptance procedure. This is a feature-branch engineering update only; it does not merge the release candidate, deploy production, upload audio/video, or authorize publication.
