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

The initial development workflow is mobile-first, using Google Colab for development/prototypes, Google Drive for files and backups, and GitHub for version control. Colab is not the production 24/7 runtime. A persistent production host will be selected and tested in a later deployment phase.

## Safety and publishing gate

Automation must not publish unverified or unchecked material. A human approval gate is required before public release.

## Repository map

- docs/ — plans, architecture, decisions, and execution records
- src/ — application source code
- tests/ — automated tests
- data/ — local data placeholder; do not commit secrets or private datasets
- requirements.txt — Python dependencies
- .env.example — names of required environment variables; never put real credentials here

## Getting started

1. Use Python 3.11 or the version specified by the active development environment.
2. Create a virtual environment.
3. Install dependencies with pip install -r requirements.txt.
4. Copy .env.example to .env and fill values locally. Never commit .env.
5. Run tests with python -m pytest.

## Project status

**Development Days 1–7:** implemented and CI-verified. On 2026-12-14, Groq Free-tier inference and a live RSS-to-AI-analyst component path were verified in GitHub Actions. The AI analyst remains an evidence-referenced draft and does not independently verify truth.

**Private-beta newsroom dashboard:** a Streamlit app is now included at `app.py`. It supports human-reviewed RSS source registration, live feed collection, research briefs, Groq analysis, bilingual English/Bangla script drafts with source-ID validation, editorial review, and JSON export. Scripts remain unpublished until later production steps; a human approval gate is mandatory. Deployment instructions: `docs/STREAMLIT_DEPLOYMENT.md`.

**Not included / not verified:** TTS/audio, video assembly, YouTube API publishing, channel analytics, durable database storage, automated scheduling, and 24/7 production reliability. Streamlit Community Cloud free storage is ephemeral; this beta is not a durable newsroom archive or a fully automated broadcast system.

- Development Master Archive — Days 1–4: docs/DAY_01_TO_04_MASTER_ARCHIVE.md
- Research Subsystem Guide: docs/RESEARCH_SUBSYSTEM_GUIDE.md
- Day 5 Plan: docs/DAY_05_PLAN.md
- Day 5 Progress: docs/DAY_05_PROGRESS.md
- Day 6 Plan: docs/DAY_06_PLAN.md
- Day 6 Progress: docs/DAY_06_PROGRESS.md
- Day 1 Final Summary: docs/DAY_01_FINAL_SUMMARY.md
- Day 2 Progress: docs/DAY_02_PROGRESS.md
- Day 3 Progress: docs/DAY_03_PROGRESS.md
- Day 4 Progress: docs/DAY_04_PROGRESS.md
- Master Plan: docs/MASTER_PLAN.md
- Architecture: docs/ARCHITECTURE.md

## Private-beta dashboard\nSee `docs/STREAMLIT_DEPLOYMENT.md` for free hosting setup and required deployment secrets.\n\n## Script drafting milestone
Day 7 adds an editorially gated, source-traceable script draft stage. Drafts
are deterministic templates based on approved and selected research briefs;
they are not yet LLM-generated. Each draft remains pending human review.
See `docs/DAY_07_PROGRESS.md`. Day 7 CI: 75 tests passed in 0.33s.

## Bilingual requirement
Both Bangla and English are core production languages. Writing, narration/voiceover, captions, and video workflows must support both. See `docs/BILINGUAL_REQUIREMENTS.md` for acceptance criteria and verified status.

## Project-wide language policy
Bangla and English are first-class mandatory languages throughout Planet Today, not only for scripts and voice. All relevant agents, task handoffs, user-facing interfaces, reports, content, media, YouTube operations, and future website/magazine experiences must preserve both language capabilities. See `docs/PROJECT_LANGUAGE_POLICY.md`.
