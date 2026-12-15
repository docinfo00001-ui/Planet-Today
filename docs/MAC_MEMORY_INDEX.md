# MAC Project Memory Index — Planet Today

**Purpose:** Preserve Planet Today project context in the repository while Google Drive is unavailable.
**Storage status:** GitHub repository documentation only. This is not a Google Drive backup and does not provide Colab mounting/sync.
**Last reviewed:** 2026-12-15

## Project identity
- Working channel/brand: Planet Today
- Working tagline: “The World. Today. Tomorrow.”
- Brand, handle, domain, and trademark availability: not yet verified.
- Repository: `docinfo00001-ui/Planet-Today`
- Default branch: `main`

## Operating rules
- Evidence-based reporting only; do not claim completion without verifiable evidence.
- Keep plans, implementation, tests, production operation, and end-to-end verification distinct.
- Require human fact-check/review/approval before public news release.
- Treat AI research output as a draft, not publish-ready content.
- Publisher ownership identity alone does not prove editorial independence.
- Record failures with root cause, evidence, correction, and regression/preflight checks.
- Do not introduce paid APIs, subscriptions, hosting, or services without explicit approval.

## Current verified project baseline
- Days 1–6 are recorded as completed in project history; Day 6 editorial selection/review changes were merged to `main`.
- Day 6 merge commit: `1191e7a0733f010d6812a14062013ae81c8a558d`.
- Latest previously verified main head: `9ff5fe56aba81a141bbcae71e268606558ab50e3`.
- Post-merge CI evidence: run `49207436801`, success, 70 tests passed.
- Subsequent push CI evidence: run `49207565161`, success, 70 tests passed.
- These CI results verify the tested code state only; they do not establish production deployment or live integrations.

## Not yet verified as operational
- Live publisher RSS/feed ingestion against real publishers.
- Live LLM/API research calls.
- Production hosting, uptime monitoring, backup/restore.
- YouTube channel publishing integration.
- Google Drive backup and Colab integration.

## Sequential work protocol
Complete one Day at a time. Save code and docs, test, verify, and provide a closeout. Stop after the Day and wait for the user's explicit instruction before starting the next Day.

## Storage boundary
This file is a project-specific continuity record. General MAC preferences and other project histories belong in their own memory domains/files, not in this Planet Today repository.

## 2026-12-15 — Current integrated release candidate

- Consolidated candidate: PR #23, `integration/production-readiness-all-stages`.
- Latest verified code SHA before this documentation update: `343256681695b154681abebf8ba118f6dc19cc29`.
- Python CI run `49598240218`: 199 passed in 5.86s; Compose/deployment validation, Docker image build, Streamlit startup/health smoke test, and Groq credential/model-list preflight (no inference) all passed.
- Parallel Audit Team run `49598240200`: reliability, security/dependencies, code quality, deployment and audit evidence summary all passed.
- Visual regression fixes: fact card now rejects more than five wrapped lines; title card rejects headlines over four lines instead of silently truncating. RED evidence was captured before both fixes.
- FFmpeg/FFprobe media integration tests verify MP4 video/audio/subtitle streams and English/Bangla subtitle language tags. Existing full newsroom test verifies bilingual multi-scene synthetic-audio assembly and technical QC.
- Detailed evidence and limitations: `docs/DEC_15_2026_VERIFICATION_UPDATE.md`.
- PR #23 remains Draft/Open/unmerged. No production deployment, OAuth consent, YouTube upload or public publication has occurred.
- Real Maya inference, human bilingual voice review, visual rights/real-story review, forced subtitle alignment, live OAuth/channel verification, private upload, persistent host/backup/monitoring and owner launch approval remain unverified.
