# Planet Today — 2026-12-15 Verification Update

## Current repository state

- Repository: `docinfo00001-ui/Planet-Today`
- Integration branch: `integration/production-readiness-all-stages`
- Consolidated release candidate: PR #23
- Exact verified head: `343256681695b154681abebf8ba118f6dc19cc29`
- PR state: Draft / Open / Unmerged
- Production deployment: NOT DEPLOYED
- YouTube OAuth/channel verification: NOT LIVE-VERIFIED
- Upload/publication: NOT PUBLISHED

The original 18-stage roadmap remains unchanged. This record updates verification evidence only; it does not mark external or human acceptance gates complete.

## Exact CI evidence for this head

### Python test workflow

- Workflow run: `49598240218`
- Test job: `152734027921`
- Result: PASS
- Test output: `199 passed in 5.86s`
- Deployment manifest / Compose validation: PASS
- Production Docker image build: PASS
- Streamlit startup and health-endpoint smoke test: PASS
- Groq credential/model-list preflight: PASS, without running inference

### Parallel Audit Team

- Workflow run: `49598240200`
- Overall result: PASS
- Reliability auditor: PASS (runtime queue/worker regression and full suite)
- Security/dependency auditor: PASS
- Code quality auditor: PASS
- Deployment auditor: PASS (Compose, deployment security invariants and Docker build)
- Audit evidence summary: PASS; machine-readable report uploaded

These checks verify the exact repository head above. They do not prove live Maya inference, real-world news truth, rights clearance, owner approval, a persistent production host, live YouTube OAuth, or publication.

## Findings, reproduction and corrections

### PT-VIS-20261215-001 — Fact-card footer clearance

- Finding: six wrapped fact lines leave insufficient clearance above the provenance footer.
- RED evidence: run `49597187950`; `test_fact_scene_rejects_text_that_would_overlap_provenance_footer` failed with `DID NOT RAISE ValueError`; 194 other tests passed.
- Correction: fact cards now reject more than five wrapped lines. The SVG layout uses 48px line spacing; limiting the card to five lines leaves a clear gap before the footer.
- Regression: the six-line boundary test is retained.

### PT-VIS-20261215-002 — Silent title truncation

- Finding: title cards previously sliced long headlines to four lines, silently omitting the remaining text from the visible graphic.
- RED evidence: run `49597315254`; the title-card regression failed with `DID NOT RAISE ValueError`.
- Correction: title cards now reject headlines that exceed four wrapped lines rather than silently truncating them.
- Regression: long-headline rejection test is retained.

### PT-MEDIA-20261215-001 — FFmpeg assembly regression coverage

- Added `tests/test_video_assembly.py` to exercise actual FFmpeg/FFprobe MP4 output for English and Bangla subtitle-language metadata, required video/audio/subtitle streams, duration, and the NOT_PUBLISHED status.
- First test attempt exposed malformed fixture escaping (literal backslash sequences instead of actual SRT/WAV/PPM bytes) and a test assertion typo. The fixtures and assertion were corrected; no production media code was weakened.
- Existing `tests/test_newsroom_workflow.py` also exercises the complete bilingual synthetic-TTS path through SVG rendering, multi-scene FFmpeg assembly, SRT generation, FFprobe QC and hash-bound review manifest.
- The exact-head CI suite passed all 199 tests.

## Day 9–12 acceptance boundary

| Stage | Repository evidence | Still not accepted |
|---|---|---|
| 9 — Visual assets | Original bilingual SVG title/fact cards, source/fact IDs, SHA-256 provenance, overflow/truncation guards | Licensed editorial footage/photos, rights evidence, real-story visual review |
| 10 — Voice | Maya 2 Native adapter and bilingual WAV validation; synthetic test engine exercises orchestration | Real Maya model loading/inference, Bangladesh Bangla pronunciation, English voice quality, human listening sign-off |
| 11 — Video | Multi-scene FFmpeg slideshow and bilingual MP4 container tests pass with synthetic audio | Real-story playback and visual pacing review against actual speech |
| 12 — QC | FFprobe stream/codec/dimension/duration checks; SRT structure, bounds and exact script-text parity | Forced audio alignment, subtitle synchronization review, editorial/rights and human bilingual QC |

Caption timestamps are proportional estimates. The system explicitly reports that forced alignment is not verified and human synchronization review is required.

## Stages 13–18 — code versus live evidence

- 13 YouTube API: API/OAuth client code and tests exist; owner OAuth consent, channel identity and live read-only API smoke test remain unverified.
- 14 Publishing: exact-artifact/package fingerprint, approval-bound adapter and pre-upload channel identity check exist; no owner-approved private upload has been performed.
- 15 Analytics: read-only client and normalized reporting exist; no live channel report or Studio monetization evidence has been inspected.
- 16 Deployment: Compose security validation, persistent-volume structure, Docker build and local app health test pass; no 24/7 host, DNS/TLS, off-site backup, or production restore drill exists.
- 17 Reliability: durable queue, leases/retries, worker and failure-aware health tests pass; production soak, outage/restart, alert-delivery and rollback drills remain.
- 18 Launch: fail-closed evidence gate is implemented; human review, owner approval, exact final artifact approval and separate public-release authorization remain mandatory.

## Next engineering actions

1. Continue reviewing the integrated workflow and stage acceptance tests for any P1/P2 correctness or safety defects.
2. Keep all fixes regression-tested and verify the exact new PR head before updating this checkpoint.
3. Do not mark Maya inference, rights review, live OAuth, private upload, production deployment, or public launch as complete without their corresponding real evidence.
4. Do not merge PR #23, authorize OAuth, deploy, upload, or publish without the owner's explicit approval.

## Final status

**Repository-integrated and CI-verified on SHA `343256681695b154681abebf8ba118f6dc19cc29`. Not production-deployed. Not launch-ready. Not published.**


## Superseding exact-head verification — 2026-12-15 (fb43e44)

- Live integration branch head: `fb43e44cb92730d75528c6dd5e0c5c33ea9983c1`.
- Python Tests pull_request run `49601154496`: completed SUCCESS. The Groq credential/model access preflight, automated test suite, media-tools installation, Compose/deployment validation, production Docker image build, and Streamlit startup/health smoke test all completed successfully.
- Parallel Audit Team pull_request run `49601154500`: completed SUCCESS. Reliability, Security and Dependencies, Deployment, Code Quality, and Audit Evidence Summary jobs all completed successfully.
- The exact head corrects SRT regex/newline parsing. The caption validator checks structure, bounds, and approved-script text parity; it explicitly reports proportional timing and `forced_alignment_verified: false`.
- PR #23 remains Draft/Open/unmerged. No production deployment, OAuth consent, upload, or publication occurred.
- This exact-head CI result supersedes the earlier `343256...` checkpoint. It does not prove real Maya inference, human bilingual voice review, audio-caption synchronization, visual rights clearance, live channel identity, production hosting, off-site backup/restore, monitoring/rollback, or owner launch approval.
