# Planet Today — Master Project Plan

## Vision
Build a bilingual (Bangla and English) global news operation, beginning with a YouTube channel and designed for later expansion into a website, magazine, and wider media network.

**Brand:** Planet Today  
**Tagline:** The World. Today. Tomorrow.

## Delivery sequence

1. Foundation and repository
2. Development environment and configuration
3. Data, database, and memory design
4. Central Supervisor and task orchestration
5. Research and source collection
6. Fact-checking and evidence management
7. Editorial selection and review
8. Script writing
9. Visual asset preparation
10. Voice and narration
11. Video assembly
12. Quality control
13. YouTube API foundation
14. YouTube channel operations and publishing workflow
15. Analytics and monetization readiness
16. Persistent 24/7 deployment
17. End-to-end testing and reliability
18. Controlled launch and improvement

The sequence is a planning baseline. Changes must be recorded in the decision log with date, reason, impact, and status.

## Fixed product requirements — 2026-12-21

These requirements are mandatory design constraints for all future architecture, implementation, deployment, and acceptance decisions. They do not replace or skip the existing 18-step delivery sequence.

### 1. Fully automated AI newsroom; owner review is the only routine human production gate
- Automatically discover news and topic candidates from configured sources (e.g. RSS, news providers, and trend signals), rank candidates, research them, and prepare source-backed evidence and fact-check assessments.
- Automatically prepare editorially structured scripts in both Bangla and English, preserving factual parity.
- Automatically produce narration/voice, graphics and other visual assets, captions/subtitles, assembled video, and technical/editorial QC.
- Deliver a complete final content package to the owner for review.
- The owner's routine production responsibility is limited to reviewing the completed package and explicitly choosing Approve or Reject. The owner is not expected to manually write scripts, create voice, edit video, or assemble production assets.
- Rejection returns the package to an automated revision/rework path where possible.
- **Hard publishing gate:** no public YouTube upload or publication may occur without explicit owner approval of the exact final package. Approval must be recorded and bound to that package; changes after approval require a new review and approval. No inferred, standing, or automatic approval.

### 2. Device-independent access and hybrid runtime
- Provide one secure, responsive web control panel/account that can be accessed from Android, laptop, desktop PC, and any supported browser. A mobile-installable PWA may be provided as a convenience; it must use the same account and backend.
- Android is a control/review device. While the user actively has the app/browser open, session-based work may run where supported, but Android/browser lifecycle limits mean it must not be represented as a reliable 24/7 background server.
- A local CPU-first worker must be runnable on a laptop/PC. It can continue working while that computer is powered on and connected; local execution stops when the computer is off or disconnected.
- A cloud-hosted CPU worker/runtime option must allow the user to log in and operate the newsroom from any browser without owning or keeping a PC powered on. Continuous automation in this mode requires an active backend runtime somewhere; a browser-only dashboard cannot execute background jobs after it closes.
- Prefer free tiers and low-cost CPU hosting first. Document sleep policies, quotas, storage persistence, and availability limits honestly. Do not promise guaranteed 24/7 operation from a free tier unless it is actually verified.
- Use a portable worker/runtime design so the same job definitions and approval state can run in local-PC or cloud-CPU mode. Keep persistent queue/state and media storage independent of a single device where feasible.
- Dedicated GPU hardware or an expensive GPU/server purchase is **not a prerequisite** for the newsroom's baseline workflow. Use CPU execution and external hosted AI/TTS services where appropriate; GPU acceleration is optional only when measured workload needs justify it. Provider costs, rate limits, and free-tier limits must be visible before activation.
- Remote access to a local PC must use authenticated, encrypted access (e.g. a properly configured secure tunnel/reverse proxy); never expose an unauthenticated app or raw Streamlit port to the public internet.


## Fixed agent intelligence, open-source libraries, and memory requirements — 2026-12-21

These three requirements are mandatory across the newsroom workflow and all future channel agents. They extend the existing delivery sequence; they do not replace it.

### 1. Open-source Skill Library
- Maintain a central, searchable, curated library of reusable open-source skill packages and learning materials.
- Every skill entry must record its source repository, maintainer, exact version/release or commit, verified license, compatible agent roles, prerequisites, dependencies, tests, security/review status, and last-reviewed date.
- Skills teach agents how to perform tasks. Keep skill instructions distinct from executable tools.
- Review provenance, license, dependencies, security, and compatibility before enabling a skill. Do not blindly install or execute community skills.

### 2. Open-source Tool Library
- Maintain a separate searchable catalogue of open-source software, libraries, SDKs, CLI tools, and self-hostable services that agents may use.
- Track source repository, exact version pin, license/notices, supported platforms, runtime/dependencies, maintenance status, security advisories, permissions, network/data behavior, integration-test status, and fallback/removal path.
- Distinguish true open-source software from source-available, freeware, and hosted commercial APIs. Commercial/hosted providers belong in a separate provider catalogue.
- New tools must be reviewed and sandbox-tested before production use; do not grant broad filesystem, browser, credential, or publishing permissions by default.

### 3. Four-scope persistent memory system
- **Individual Agent Memory:** a durable, isolated namespace for every agent, retaining its identity, role, approved preferences, learned skills, validated workflows, tool knowledge, lessons, decisions, and evaluation history.
- **Workflow Memory:** durable records for the entire newsroom workflow and each production run, including workflow version, job states, dependencies, handoffs, artifacts, retries, failures, approvals, and outcomes.
- **Team Memory:** permission-controlled shared knowledge for approved newsroom policies, terminology, standards, reusable validated lessons, and cross-agent handoff agreements.
- **Time / Timeline Memory:** chronological, append-oriented event history recording what happened, when, by which agent/service, for which job/artifact, with outcome and evidence reference. Corrections append superseding events rather than silently erasing history.
- All memory records must include stable IDs, timestamps, provenance, schema/version and trust/status labels. Memory must persist across process restarts and supported runtime/device changes through durable database storage and synchronization.
- Keep agent-private memory separate from shared/team memory. Promote knowledge only after validation and permission checks. Never store passwords, API keys, OAuth tokens, or raw credentials in memory.
- Provide migrations, backup/restore, integrity checks, auditability, retention controls, and tested recovery. Timeline records support accountability and diagnosis but cannot bypass owner approval.

### Implementation and acceptance gates
- Both libraries are populated with reviewed, license-verified, version-pinned entries and searchable/filterable metadata.
- Each agent can retrieve its own memory while access controls prevent unauthorized cross-agent writes.
- Workflow memory can reconstruct a production run and timeline events can establish a chronological audit trail.
- Shared team knowledge is promoted only after validation; provenance and trust status remain visible.
- Memory survives restart and worker relocation; backup/restore and migrations pass tests.
- Secrets are rejected from memory writes; publishing remains blocked without explicit owner approval of the exact final package.

**Status:** Requirements are recorded in the master plan. Library services, persistent memory runtime, synchronization, and acceptance tests remain implementation work until independently verified.

## Project-wide language policy

Bangla and English are mandatory first-class languages across the entire Planet Today project: every relevant agent, user-facing surface, task handoff, content workflow, writing output, voice/narration, captions, video, YouTube operations, and future website/magazine/media expansion. Language choice must propagate across agent handoffs and preserve factual parity. This is a cross-cutting system invariant, not a Script/Voice-only feature. See `docs/PROJECT_LANGUAGE_POLICY.md` and `docs/BILINGUAL_REQUIREMENTS.md`.

## MVP

Produce one complete, fact-checked, publish-ready news video package with traceable sources and a human approval gate. Public publishing remains disabled until the workflow passes end-to-end checks and receives explicit approval.

## Working constraints

- Mobile-first development and operation; the phone is a control surface, not a required 24/7 compute host.
- Google Colab is for development and prototypes, not a guaranteed 24/7 production server.
- Prefer free-first and low-cost options; do not require a dedicated GPU or expensive server.
- Support both local CPU runtime (while the PC is on) and hosted CPU runtime (for PC-independent access/automation).
- Google Drive is the preferred working file and backup store where supported; GitHub is the version-control and project documentation source.
- A browser dashboard alone is not a background runtime; always identify where workers execute and where durable state/media are stored.

## Completion evidence

A phase is complete only when its deliverables exist, relevant checks have been run, results are recorded, and any external integrations are verified. A plan, code draft, or successful isolated run is not proof of production readiness.

## Change record

- **2026-12-21 — Fixed newsroom automation and device-independent operation requirements.** Reason: owner clarified that production from topic discovery through final QC must be automated, with owner review/approval as the only routine manual production step; the same system must be accessible from Android, PC/laptop, and any browser, with local-PC and cloud-CPU runtime modes and no mandatory GPU/server purchase. Impact: architecture, worker runtime, access/security, deployment, and end-to-end acceptance must satisfy the fixed requirements above. Status: **recorded as mandatory plan requirements; implementation and production verification remain pending.**

- **2026-12-21 — Added open-source skill/tool libraries and four-scope memory requirements.** Reason: owner requires reusable open-source skills and tools, plus persistent memory for each agent, the complete workflow, the agent team, and chronological timeline. Impact: skill/tool governance, agent runtime, database schema, access controls, audit events, synchronization, backup/restore, and acceptance tests must implement these requirements. Status: **recorded as mandatory plan requirements; runtime implementation and verification remain pending.**
