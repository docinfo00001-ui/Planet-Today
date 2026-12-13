# Planet Today

**Tagline:** The World. Today. Tomorrow.

Planet Today is an English-language, worldwide digital news project. The long-term vision is to grow from a YouTube news channel into a broader media platform, including a website, magazine, and global media network.

## Mission

Deliver timely, understandable, carefully verified news content for a global audience.

## Product direction

- Initial product: global English-language YouTube news channel.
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

- `docs/` — plans, architecture, decisions, and execution records
- `src/` — application source code
- `tests/` — automated tests
- `data/` — local data placeholder; do not commit secrets or private datasets
- `requirements.txt` — Python dependencies
- `.env.example` — names of required environment variables; never put real credentials here

## Getting started

1. Use Python 3.11 or the version specified by the active development environment.
2. Create a virtual environment.
3. Install dependencies with `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and fill values locally. Never commit `.env`.
5. Run tests with `python -m pytest` after the test suite is implemented.

## Project status

Repository foundation created. Architecture and planning documents are being established. External integrations, credentials, deployment, and live publishing are not yet verified.

See [Day 1](docs/DAY_01.md), [Master Plan](docs/MASTER_PLAN.md), and [Architecture](docs/ARCHITECTURE.md).
