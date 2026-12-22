# Planet Today

**Tagline:** The World. Today. Tomorrow.

**Languages:** Bangla + English — mandatory project-wide across all relevant agents, interfaces, workflows, writing, voice, video, reports, and future platform surfaces.

Planet Today is a bilingual (Bangla and English), worldwide digital news project. The long-term vision is to grow from a YouTube news channel into a broader media platform, including a website, magazine, and global media network.

## Mission

Deliver timely, understandable, carefully verified news content for a global audience.

## Product direction

- Initial product: global Bangla and English YouTube news channel.
- Future expansion: website, digital magazine, and broader media network.
- Editorial principle: accuracy, source transparency, clear separation of fact and commentary, and human approval before publication.

## System architecture

A central **Supervisor** coordinates modular specialist agents and shared services.

Planned capabilities:
1. Research and source collection
2. Fact-checking and evidence tracking
3. Editorial review and story selection
4. Script preparation
5. Visual and voice production
6. Video assembly and quality checks
7. YouTube publishing workflow
8. Analytics and operational monitoring

## Planned technology

- Python for application and agent orchestration
- LLM API integration (provider to be selected/configured)
- RSS feeds and news APIs for source discovery
- PostgreSQL for structured operational data
- FFmpeg for media processing
- Text-to-speech services for narration
- YouTube Data API and YouTube Analytics API
- Google Drive for working files and backups
- GitHub for version control and project documentation

Technology choices are provisional until tested and recorded in the decision log.

## Development and deployment

The initial development workflow is mobile-first, using Google Colab for development/prototypes, Google Drive for files and backups, and GitHub for version control. Colab is not the production 24/7 runtime. The current release candidate includes a Docker Compose architecture for a persistent Linux host; it is not deployed. See `docs/STREAMLIT_DEPLOYMENT.md`.

## Safety and publishing gate

Automation must not publish unverified or unchecked material. A human approval gate is required before public release.

## Repository map

- docs/ — plans, architecture, decisions, and execution records
- [Security policy](SECURITY.md) — responsible vulnerability reporting
- [Contributing](CONTRIBUTING.md) — contribution and review expectations
- [Code of Conduct](CODE_OF_CONDUCT.md) — community standards
- src/ — application source code
- tests/ — automated tests
- data/ — local data placeholder; do not commit secrets or private datasets
- requirements.txt — Python dependencies
- .env.example — names of required environment variables; never put real credentials here

## Getting started

1. Use Python 3.11 or the version specified by the active development environment.
2. Create a virtual environment.
3. For app/runtime use, install dependencies with `pip install -r requirements.txt`. For development and tests, install `pip install -r requirements-dev.txt` (this includes the runtime requirements and pytest).
4. Copy `.env.example` to `.env` and fill values locally. Never commit `.env`.
5. Run tests with `python -m pytest`.

## Current project status — 2026-12-16

**Release candidate:** Days 1–18 are consolidated in [PR #23](https://github.com/docinfo00001-ui/Planet-Today/pull/23), which remains open, Draft, and unmerged. P1 (#26) and P2 (#28) runtime integration are merged into the integration branch. Exact integrated head `40b395f27d252b6c1394a4f8aed4727884cb6edd` passed Python Tests run [50689623592](https://github.com/docinfo00001-ui/Planet-Today/actions/runs/50689623592): **277 tests passed**, Docker Compose validation, production image build, package/worker import smoke tests, and Streamlit health smoke test. Parallel Audit Team run [50689623560](https://github.com/docinfo00001-ui/Planet-Today/actions/runs/50689623560) passed all five lanes. A separate security-hardening PR [#29](https://github.com/docinfo00001-ui/Planet-Today/pull/29) is open as Draft; its exact-head CI is running and its Groq secret-auth job was correctly skipped on the pull-request event. These CI checks do not establish live newsroom editorial acceptance, production deployment, YouTube authorization, or launch approval.

**P1 newsroom integration:** The review-gated application path connects reviewed feed collection, research briefs, human claim/evidence assessment, editorial selection, bilingual AI script drafting, parity attestation, production preview, captions, MP4 assembly and technical QC. Automated tests exercise the bilingual media path with deterministic test TTS and FFmpeg/ffprobe. The live AI workflow separately verifies HTTPS feed ingestion and source-traced model analysis; AI output remains an unverified draft. No automated test may manufacture editorial approval or treat RSS metadata as proof of truth.

**Not yet production-verified:** real Maya inference and listening review; licensed editorial footage and visual-rights approval; forced audio-caption alignment; real YouTube OAuth/channel identity, private upload, live Analytics and monetization eligibility; provisioned 24/7 host, DNS/TLS, off-site backup, monitoring, restore and rollback drills. These are later-stage production/owner gates. No upload or publication is authorized by CI.

**Implemented in the release candidate**
- Human-reviewed HTTPS RSS source registry and live collection, research briefs, claim-level evidence UI (same-story sources, distinct-publisher threshold, contradiction handling and audited withdrawal), fact-check-gated editorial selection, bilingual script drafting and fact-parity gates.
- Scheduled background collection every 15 minutes for feeds explicitly reviewed and enabled by a human. Briefs remain in `REVIEW_REQUIRED`; the worker never approves or publishes.
- After a human approves a research brief and selects it, the background worker can automatically generate English/Bangla analysis and script drafts when the configured Groq-compatible key is present. Drafts remain `DRAFT_REVIEW_REQUIRED` until human review.
- Maya 2 Native local TTS adapter, bilingual title and fact-scene SVG generation, proportional-timing SRT sidecars, multi-scene FFmpeg MP4 previews, technical QC and fail-closed owner-review status.
- YouTube OAuth/API foundation, approval-bound upload adapter and post-upload verification logic; read-only Analytics client and monetization evidence checklist.
- Docker/Compose deployment package with loopback-only ingress, persistent volumes, daily local backup sidecar with freshness/integrity healthcheck, restore utility, queue worker, and security validation.
- Durable SQLite task queue with idempotency, leases, bounded retries and failure-aware queue health.
- Supervisor rehydrates persisted agent definitions from SQLite after restart.

**Not yet production-verified**
- Real Maya inference and listening review in Bangla/English; licensed footage/photo assets and visual rights review; forced audio-caption alignment (caption and scene timings are estimates).
- Real channel OAuth consent/identity, private upload, live Analytics, monetization eligibility and YouTube Studio verification.
- A provisioned 24/7 host, DNS/TLS/reverse proxy, encrypted off-host backup, monitoring alerts, restore/rollback drills and production reliability.
- Full supervisor automation beyond the reviewed-feed worker and current registered task handler.

**Deployment is not live.** No video has been uploaded or published. The workflow remains review-only until the exact final artifact and metadata are approved; public release requires a separate explicit owner approval.

## Release and handover references

- Consolidated release candidate: [PR #23](https://github.com/docinfo00001-ui/Planet-Today/pull/23)
- Final 18-stage production audit: `docs/FINAL_PRODUCTION_HANDOVER_AUDIT.md`
- Owner/operator manual handover: `docs/OWNER_OPERATOR_MANUAL_HANDOVER.md`
- Production operations runbook: `docs/PRODUCTION_OPERATIONS_RUNBOOK.md`
- Bilingual voice generation workflow: `docs/VOICE_GENERATION_WORKFLOW.md`
- Bilingual voice implementation PR: [PR #31](https://github.com/docinfo00001-ui/Planet-Today/pull/31) — Draft, pending exact-head CI.
- Days 8–10 integration limits: `docs/DAY_08_10_INTEGRATION_PLAN.md`
- Day 15–18 acceptance matrix: `docs/DAY_15_18_ACCEPTANCE_MATRIX.md`
- Deployment guide: `docs/STREAMLIT_DEPLOYMENT.md`

## Bilingual requirement

Both Bangla and English are core production languages. Writing, narration/voiceover, captions, and video workflows must support both. See `docs/BILINGUAL_REQUIREMENTS.md` for acceptance criteria and verified status.

## Project-wide language policy

Bangla and English are first-class mandatory languages throughout Planet Today, not only for scripts and voice. All relevant agents, task handoffs, user-facing interfaces, reports, content, media, YouTube operations, and future website/magazine experiences must preserve both language capabilities. See `docs/PROJECT_LANGUAGE_POLICY.md`.
