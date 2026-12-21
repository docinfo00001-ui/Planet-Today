# Planet Today — A-to-Z Master Plan v2.0

**Plan version:** 2.0  
**Plan date:** 2026-12-21  
**Repository:** `docinfo00001-ui/Planet-Today`  
**Working branch:** `feat/agent-memory-skill-foundation`  
**Status legend:** COMPLETE = current evidence verified; PARTIAL = implementation exists but acceptance is incomplete; INCOMPLETE = not implemented or not verified; BLOCKED = requires an external/manual dependency.  
**Important:** This is the controlling project plan. It preserves the earlier 18-step delivery sequence and the 15-day work order, while grouping all work into exactly three delivery phases. No original requirement is removed or silently skipped.

---

## 1. Vision and final outcome

Build **Planet Today** into a professional, bilingual (Bangla + English), AI-operated global newsroom. The first public channel is Planet Today News; the platform is designed to expand later into Documentary, Entertainment, and Influencer-preparation workflows, then potentially a website, magazine, and wider media network.

**Brand:** Planet Today  
**Tagline:** The World. Today. Tomorrow.

### Final operating model

The system automatically discovers news, ranks stories, researches and verifies claims, prepares equivalent Bangla and English scripts, creates voice, graphics, video, subtitles, and performs quality checks. It then presents the complete package to the owner.

The owner's only routine production responsibility is:

1. Review the exact completed package.
2. Select **Approve** or **Reject**.
3. If rejected, provide feedback when needed; the system should perform the revision automatically where possible.

**No public upload, scheduling, or publication is allowed without explicit approval of the exact final package.** Approval is version/hash-bound. Any material change after approval invalidates that approval and requires a new review. There is no implied, standing, or automatic approval.

### Final handover definition

The project is handover-ready only when the software, agents, workflows, data, deployment, documentation, security, backups, monitoring, recovery, and operating instructions are delivered and independently tested. A roadmap, design document, code module, mock run, or isolated passing test is not production completion.

---

## 2. Non-negotiable requirements carried forward

### 2.1 Bilingual system-wide operation
- Bangla and English are first-class languages across every agent, handoff, user-facing screen, workflow, script, narration, subtitle, video package, YouTube operation, and future channel.
- Both language versions must preserve the same facts, claims, names, numbers, attribution, and uncertainty.
- Bangladesh Bangla and clear international English are the initial editorial targets.
- No stage or agent may silently drop a language or alter factual meaning.

### 2.2 Device-independent control and full remote operation — OWNER-APPROVED
- One secure, mobile-first responsive web application/account must work from the owner's Android phone, laptop, desktop PC and supported browsers from any location with internet access.
- The Android phone is the primary remote control/review console; the user must not need to sit in front of, attach a monitor to, or physically operate the newsroom PC for routine operation.
- From the phone/browser, the owner must be able to securely sign in and remotely inspect newsroom/agent status, queue and job progress, start/pause/resume/stop/retry approved jobs, manage workflow settings, inspect logs/health, review/download completed packages, approve/reject exact artifacts, and administer safe recovery actions.
- Provide a secure remote-administration path for PC-level maintenance when genuinely needed; do not expose raw RDP/VNC/SSH or an unauthenticated admin panel to the public internet. Prefer a private authenticated network/tunnel and least-privilege remote access.
- The installable PWA is optional convenience, not a separate backend; browser access must work without installation.
- The UI/control plane and background worker/runtime must be separate, with durable state so closing the phone browser does not stop PC-side jobs.
- Remote access is available while the newsroom PC is powered on, awake, connected to the internet and its worker/server is healthy. If the PC is shut down, newsroom processing and access to its locally hosted control plane are not expected to continue. No PC-off 24/7 service is required by this owner requirement.

### 2.3 Local PC-powered 24/7 CPU runtime — OWNER-APPROVED
- The owner's laptop/desktop PC is the newsroom host and may run newsroom jobs continuously while powered on, awake, connected to power and stable internet.
- Configure OS power settings and service/container restart policies so display sleep does not stop the worker; prevent system sleep/hibernation while the owner has explicitly enabled newsroom operation. Respect explicit shutdown or stop commands.
- The same PC hosts the durable queue/database, worker services and secure web control plane; phone and other devices connect remotely through the approved secure access layer.
- PC shutdown stops local processing; queued durable jobs must remain recoverable and resume safely after the PC is restarted. Do not claim background work continues while the PC is off.
- CPU-first operation is mandatory; no dedicated GPU is required for remote phone control or routine newsroom orchestration. GPU use is optional and must be justified by measured workload.
- Free-first and low-cost components are preferred. Disclose any unavoidable subscription, network dependency, quota or license before activation; no purchase without explicit owner authorization.
- Hosted/cloud workers are an optional future failover/expansion path, not a P1 acceptance requirement for this operating model.
- Google Colab is for development/prototyping, not the production PC host. Google Drive is preferred for working/backup storage where supported; GitHub remains source control. Do not claim remote backup unless verified.

### 2.4 Professional agent standard
Every agent must have role-specific industry knowledge, AI engineering and automation skills, tool/API literacy, error handling and recovery, QA/evaluation, evidence-based decisions, and documented limitations. A long prompt or a registry entry alone does not make an agent professional. Proficiency is earned through reproducible tests.

### 2.5 Separate open-source libraries
- **Open-source Skill Library:** reusable instructional/workflow skill packages.
- **Open-source Tool Library:** executable software, SDKs, libraries, CLI tools, and self-hostable services.
- These are separate catalogues. Commercial/hosted services belong in a separate provider catalogue.
- Verify actual license, source, maintainer, exact version/commit, dependencies, security, compatibility, permissions, data/network behavior, tests, review date, fallback and removal path. Source-available is not automatically open source. Sandbox before activation; never auto-install or grant broad access by default.

### 2.6 Four persistent memory scopes
1. **Individual Agent Memory:** isolated durable namespace per agent.
2. **Workflow Memory:** durable workflow definitions, run state, dependencies, handoffs, artifacts, retries, approvals and outcomes.
3. **Team Memory:** permission-controlled shared policies, glossary, standards and validated cross-agent lessons.
4. **Time / Timeline Memory:** chronological append-oriented event history with actor, time, job/artifact, outcome and evidence. Corrections append superseding events rather than erasing history.

All memory must have stable IDs, timestamps, provenance, schema/version and trust labels; survive process restart and supported worker/device changes; support access control, migration, backup/restore, audit and retention. Never store passwords, API keys, OAuth tokens or raw secrets. Memory cannot bypass owner approval.

### 2.7 Safety, editorial integrity and rights
- Never invent facts, sources, quotes, footage provenance, licenses, or tool capabilities.
- Keep source evidence and uncertainty attached to claims.
- Clearly label illustrative/generated visuals; never present synthetic footage as authentic event footage.
- Use owner-provided, licensed, public-domain, or otherwise cleared assets.
- Protect secrets, personal data, accounts, and publishing permissions.
- Publishing remains fail-closed until exact-package approval is verified.

---

## 3. Three-phase delivery structure

The original 18-step sequence is retained inside these three phases. Work may be parallelized only when dependencies and acceptance gates permit it; parallel work must not skip a required gate.

# PHASE 1 — FOUNDATION, PLATFORM, AGENT CORE AND GOVERNANCE

**Outcome:** A secure, portable, observable platform foundation with persistent data, task orchestration, agent runtime foundations, memory architecture, skill/tool governance, and cross-device control.

### Work packages and current status

| ID | Work package | Required completion evidence | Current status |
|---|---|---|---|
| P1-01 | Product scope, architecture, requirements and decision log | Approved architecture, traceable requirements, recorded decisions | **PARTIAL** — plan/blueprints exist; full implementation traceability remains |
| P1-02 | GitHub repository, branch and CI discipline | Protected working branches, reproducible build, required checks, release tags | **PARTIAL** — repository, feature branch and CI checks exist; branch protection/ruleset enforcement and release-tag discipline are not verified |
| P1-03 | Development/runtime configuration | Reproducible setup, dependency pins, environment validation, secret references | **PARTIAL** — environment configuration and setup instructions exist; dependency pinning and clean-install verification remain |
| P1-04 | Database and data model | Migrations, integrity constraints, durable shared store, backup/restore tests | **PARTIAL** — SQLite schema and checksum-pinned baseline migration ledger are present; incremental production migrations, PostgreSQL shared DB path and full backup/restore drills remain pending |
| P1-05 | Supervisor, task lifecycle and audit | Durable task queue, dependency planning, idempotency, retries, recovery, audit trail | **PARTIAL** — registry/Supervisor can register definitions and manage task states; full execution orchestration is not verified |
| P1-06 | Agent runtime and ten-agent registry | Ten distinct executable agents with role contracts, tools, memory, evaluation and handoffs | **PARTIAL** — ten canonical roles, versioned fail-closed execution contracts, bounded model/tool executor and evidence-based proficiency-history framework are implemented; production tool adapters, timeout/retry/idempotency controls, role-specific qualification suites and inter-agent handoffs remain incomplete |
| P1-07 | Secure responsive control panel/PWA | Login, role-based access, mobile/desktop browser tests, review and approval screens | **PARTIAL** — private Streamlit dashboard and password gate exist; per-user identity, RBAC, responsive device/browser acceptance and PWA remain incomplete |
| P1-08 | Local CPU worker | Install/run/stop/health/restart instructions; laptop/PC execution test | **PARTIAL** — Docker Compose local CPU worker, durable queue, healthcheck and operations runbook exist; real host restart/soak and operator acceptance remain |
| P1-09 | Secure remote control and PC administration | Android/browser remote access from an external network; authenticated control of newsroom jobs, logs, health, artifacts and approvals; private remote-admin path; PC sleep/restart recovery tests | **INCOMPLETE** — requirement newly owner-approved; current private Streamlit/password gate is not proof of secure remote reachability, mobile UX, remote administration or outside-network acceptance. Must implement and test on the actual owner PC/phone. |
| P1-10 | Security and secrets | TLS, authentication, authorization, secret manager/references, least privilege, security tests | **PARTIAL** — environment-based secrets, password gate, loopback binding and container hardening exist; TLS, per-user RBAC, secret-manager integration and end-to-end security review remain |
| P1-11 | Open-source Skill Library | Searchable registry, license/provenance/version checks, compatibility, tests, activation workflow | **PARTIAL** — separate metadata-only searchable registry and activation gates implemented; curated entries, independent license verification, sandbox installation and populated skill packages remain pending |
| P1-12 | Open-source Tool Library and provider catalogue | Separate searchable registry, sandbox, permissions, security, provider cards and fallbacks | **PARTIAL** — separate tool registry and provider capability cards implemented; sandboxed installation/execution, security evidence, provider research and tested live integrations remain pending |
| P1-13 | Four-scope Memory Engine | Agent/workflow/team/timeline stores, access controls, persistence, migration, sync and recovery tests | **PARTIAL** — SQLite durable namespaces, owner-granted shared reads, agent-private isolation, provenance, append-only corrections and checksummed snapshot/restore implemented; incremental memory/library migrations, PostgreSQL sync, worker relocation and operational recovery remain pending |
| P1-14 | Observability and operational reporting | Structured logs, metrics, traces, alerts, health dashboard, run reports | **PARTIAL** — queue health, worker heartbeat, container healthchecks and operational logs exist; metrics, tracing, alert delivery and incident drills remain |

### Phase 1 acceptance gate
Phase 1 is complete only when:
- A clean environment can install and run the platform using documented steps.
- User authentication and role/permission boundaries pass security tests.
- The same account and data work from Android, laptop, PC and supported browsers.
- The owner's PC runs the local CPU worker continuously while powered on; jobs survive app/process restart and resume safely after PC restart.
- The owner can operate the newsroom from Android and any supported browser over an external network without sitting at the PC; login, controls, job status, logs, artifact review and approval flows pass real-device acceptance.
- Secure remote PC administration is available through a private authenticated access path and is tested without exposing administrative ports publicly.
- Explicitly verify and document that PC shutdown stops processing; no hosted runtime is required for this acceptance gate.
- Hosted/cloud worker portability may be delivered as a later optional expansion, not a blocker for this owner-approved PC-powered model.
- Ten agent identities and execution contracts are registered; agent runtime can invoke tools safely and record results.
- Each agent has isolated persistent memory; workflow, team and timeline scopes work with permission boundaries.
- Skill and Tool Libraries are separate, searchable, license-reviewed, version-pinned and sandbox-governed.
- Backup/restore, migrations, audit, secret rejection and failure recovery pass tests.
- All acceptance evidence is linked from the repository.

**Phase 1 status: NOT COMPLETE.** Documentation exists, and some foundation code exists, but production acceptance is still pending.

---

# PHASE 2 — COMPLETE BILINGUAL NEWSROOM AND MEDIA PRODUCTION

**Outcome:** From topic discovery to two language-specific, fully produced and quality-checked review packages, with no routine manual production work by the owner.

### Original sequence retained
- Step 5: Research and source collection
- Step 6: Fact-checking and evidence management
- Step 7: Editorial selection and review
- Step 8: Script writing
- Step 9: Visual asset preparation
- Step 10: Voice and narration
- Step 11: Video assembly
- Step 12: Quality control

### Work packages and current status

| ID | Work package | Required completion evidence | Current status |
|---|---|---|---|
| P2-01 | News/topic discovery | Scheduled collectors, RSS/news/trend connectors, deduplication, source registry | **PARTIAL / RE-VERIFY** — research components exist; continuous production-grade coverage not verified |
| P2-02 | Research and evidence collection | Claim-level evidence, source quality, citations, timestamps and provenance | **PARTIAL / RE-VERIFY** — research modules exist; end-to-end evidence coverage needs acceptance tests |
| P2-03 | Fact-check and uncertainty assessment | Corroboration, conflicting-source handling, confidence/uncertainty, escalation | **PARTIAL / RE-VERIFY** — fact-check components exist; full independent validation not verified |
| P2-04 | Editorial selection and assignment | Ranking, newsworthiness, duplicate control, editorial queue and decision history | **PARTIAL / RE-VERIFY** — workflow foundation exists; autonomous editorial operation not verified |
| P2-05 | English scriptwriting | Broadcast-ready script with attribution, structure and source links | **PARTIAL / RE-VERIFY** — script-generation code exists; professional quality gate pending |
| P2-06 | Bangla scriptwriting and language parity | Natural Bangladesh Bangla, equivalent facts/claims/numbers, parity report | **PARTIAL / RE-VERIFY** — bilingual processing exists; full parity acceptance pending |
| P2-07 | Graphics and visual assets | Brand-safe lower thirds, maps/charts/cards/thumbnails, rights/provenance metadata | **PARTIAL** — graphics/visual modules exist; complete automated design QA and rights validation pending |
| P2-08 | Voice and audio | Natural Bangla and English narration, pronunciation dictionary, audio QA, provider fallback | **PARTIAL** — TTS adapter/production preview exists; provider, voice quality and full reliability gates need verification |
| P2-09 | Captions/subtitles | Accurate timed Bangla/English SRT/VTT, readability and synchronization checks | **PARTIAL** — caption generation exists; full linguistic/accessibility acceptance pending |
| P2-10 | Video assembly | CPU-capable MP4 assembly, audio sync, visuals, captions, metadata and deterministic outputs | **PARTIAL** — assembly module and workflow function exist; full production-scale reliability pending |
| P2-11 | Technical and editorial QC | Factual, language, audio, visual, subtitle, codec, accessibility and rights gates | **PARTIAL** — technical QC module exists; complete newsroom-wide QA and regression suite pending |
| P2-12 | End-to-end bilingual newsroom run | One input story produces two equivalent complete review packages and evidence manifest | **PARTIAL / NOT ACCEPTANCE-VERIFIED** — a Day 1–12 workflow function exists for approved scripts through preview, captions, MP4 and technical QC; automatic discovery-to-final-package integration and full acceptance remain pending |
| P2-13 | Owner review and rejection/rework loop | Mobile review, version-bound Approve/Reject, comments, automated revision, immutable approval evidence | **PARTIAL** — review manifest records artifact hashes and approval requirement; full UI and approval/rework integration not verified |

### Mandatory production sequence and parallelism
The earlier day plan is preserved:
- Days 1–6: foundation, database/Supervisor, news collection, fact-checking, research/AI analyst, editorial selection/review. Earlier reports marked these complete, but they must be re-audited against current code and acceptance evidence before being called production-complete.
- Day 7: real AI response generation and integration/PR work must be verified; configured secrets alone do not prove working model calls.
- Day 8: visual/graphics production.
- Day 9: English and Bangla voice/TTS, including naturalness and pronunciation tests.
- Day 10: captions/subtitles, video assembly and QC; these may run in parallel where dependencies allow, but the final package gate waits for all required outputs.
- Days 11–15 and the later Day 15–18 work requests remain part of the retained delivery scope; they are mapped to the remaining YouTube operations, deployment, reliability, launch and handover packages in Phase 3. No task is dropped because the plan is reorganized into three phases.

### Ten required professional agents

| # | Agent | Main responsibility | Current implementation status |
|---|---|---|---|
| 1 | Chief Editor / Orchestrator | Planning, assignments, editorial gates, orchestration and escalation | **PARTIAL** — Supervisor/registry foundation exists; autonomous orchestration not verified |
| 2 | News Research & Verification | Discover, research, corroborate and map claims to evidence | **PARTIAL** — research/fact-check modules exist; distinct evaluated agent not verified |
| 3 | Scriptwriter | Produce broadcast-ready scripts and headlines | **PARTIAL** — script-generation module exists; distinct evaluated agent not verified |
| 4 | Bangla-English Language Editor | Translation/transcreation, terminology and semantic parity | **PARTIAL** — bilingual modules exist; distinct evaluated agent not verified |
| 5 | Voice & Audio Engineer | TTS, pronunciation, prosody, audio processing and QA | **PARTIAL** — TTS adapter exists; distinct evaluated agent not verified |
| 6 | Video Producer / Editor | Shot planning, editing, timeline, assembly and continuity | **PARTIAL** — assembly modules exist; distinct evaluated agent not verified |
| 7 | Graphics & Design | News graphics, charts, maps, thumbnails and brand consistency | **PARTIAL** — graphics modules exist; distinct evaluated agent not verified |
| 8 | Subtitle & Accessibility | Timed captions, readability, accessibility and bilingual QA | **PARTIAL** — caption modules exist; distinct evaluated agent not verified |
| 9 | Quality Assurance | Editorial, factual, media, rights and technical validation | **PARTIAL** — QC module exists; distinct evaluated agent not verified |
| 10 | Publishing & Analytics | YouTube metadata, upload, scheduling, policy and analytics | **INCOMPLETE / RE-VERIFY** — publishing-related code may exist; complete evaluated agent and safe live workflow not verified |

### Professional training curriculum
Every agent must complete:
- Global curriculum: newsroom ethics, source provenance, copyright, privacy, misinformation safeguards, AI/tool calling, structured outputs, API/auth concepts, rate limits, retries, idempotency, file formats, observability, QA, recovery, untrusted-content handling, secret references, CPU-first execution and cost awareness.
- Role-specific training and repeatable sandbox exercises.
- Foundation → Professional → Expert evaluations. Levels are earned only through recorded test evidence.
- Permanent per-agent memory for validated skills, workflows, tool knowledge, lessons, decisions and evaluation history.

### Required software/provider literacy
- **Canva:** pages, layers, frames, grids, typography, brand kits, templates, animation, exports; Canva Apps SDK/Connect API concepts, OAuth, permissions, assets and rate limits.
- **Adobe Premiere Pro:** projects, bins, sequences, tracks, cuts, transitions, keyframes, audio, captions, proxies and rendering; only use version-supported automation/interchange interfaces. Do not assume it is installed, licensed or automatable. Keep FFmpeg CPU fallback.
- **AI video tools:** Runway, Adobe Firefly Video and comparable platforms; prompt structure, shot duration, aspect ratio, camera/motion language, references, consistency, model limits, watermark/provenance and commercial rights.
- **Voice platforms:** ElevenLabs and comparable TTS; Azure AI Speech, Google Cloud TTS and open-source alternatives. Verify current official documentation, Bengali quality, language support, terms, pricing, quotas, model IDs, pronunciation features and output alignment before choosing.
- Maintain provider cards with official docs/last-checked date, API/auth pattern, schemas, languages/file limits, models, prices/quotas, licensing, retries/timeouts/idempotency, privacy, tested fixtures and integration status.
- Do not claim paid software or provider access unless account access and integration are actually verified.

### Phase 2 acceptance gate
A representative story must pass from discovery through owner review without manual scriptwriting, voice creation, graphics work, subtitle editing or video editing by the owner. The package must include:
- Traceable source list and claim/evidence map.
- Bangla and English scripts with semantic parity report.
- Two language versions of narration, visuals, subtitles and video.
- Media metadata, checksums, rights/provenance records and QC results.
- Review manifest with artifact hashes and clear NOT_PUBLISHED status.
- Mobile-accessible review, explicit approve/reject, and automated rework path.
- Repeated clean runs and failure/recovery tests, not just one successful demonstration.

**Phase 2 status: NOT COMPLETE.** A partial production chain exists, but discovery-to-final bilingual automation and the complete acceptance gate are not verified.

---

# PHASE 3 — YOUTUBE OPERATIONS, 24/7 RELIABILITY, LAUNCH AND HANDOVER

**Outcome:** A secure, monitored, recoverable newsroom that can operate continuously on an active local or hosted CPU runtime, publish only after owner approval, measure performance, and be handed over with complete operating documentation.

### Original sequence retained
- Step 13: YouTube API foundation
- Step 14: YouTube channel operations and publishing workflow
- Step 15: Analytics and monetization readiness
- Step 16: Persistent 24/7 deployment
- Step 17: End-to-end testing and reliability
- Step 18: Controlled launch and improvement

### Work packages and current status

| ID | Work package | Required completion evidence | Current status |
|---|---|---|---|
| P3-01 | YouTube API foundation | OAuth setup, least-privilege scopes, quota model, token refresh and test account | **INCOMPLETE / RE-VERIFY** |
| P3-02 | Channel configuration and operations | Planet Today channel identity, metadata, playlists, thumbnails, descriptions and policy checklist | **INCOMPLETE / RE-VERIFY** — brand/channel availability and configuration must be checked, not assumed |
| P3-03 | Upload and scheduling | Resumable uploads, retry/idempotency, draft/private staging, exact-package approval check | **INCOMPLETE** |
| P3-04 | Immutable approval and publish gate | Approval tied to exact package hash/version; changed artifact invalidates approval; no bypass tests | **PARTIAL** — review manifest and approval requirement exist; end-to-end publishing enforcement not verified |
| P3-05 | Analytics | Views, retention, CTR, watch time, audience and content performance dashboards/reports | **INCOMPLETE / RE-VERIFY** |
| P3-06 | Monetization readiness | Eligibility/policy tracking, rights, channel compliance and transparent readiness report | **INCOMPLETE** — monetization is not guaranteed and must follow current YouTube rules |
| P3-07 | Local 24/7 operating mode | PC startup/service manager, health checks, restart policy, storage and safe shutdown | **INCOMPLETE** |
| P3-08 | Hosted 24/7 operating mode | Cloud deployment, worker scaling, durable DB/queue/storage, uptime monitoring and cost controls | **INCOMPLETE** |
| P3-09 | Hybrid mode and failover | Local/cloud worker handoff without duplicate jobs or approval loss | **INCOMPLETE** |
| P3-10 | Reliability, security and disaster recovery | Load/retry/failure tests, backup restore drill, incident runbooks, secret rotation, access review | **INCOMPLETE** |
| P3-11 | Controlled pilot launch | Owner-approved test content, private/unlisted test, measured defects and sign-off | **INCOMPLETE** |
| P3-12 | Production launch | All critical gates pass, owner authorizes launch, rollback plan exists | **INCOMPLETE** |
| P3-13 | Handover package | Architecture, setup, operations, recovery, admin, agent, provider, cost and troubleshooting docs | **INCOMPLETE** |
| P3-14 | Final acceptance and maintenance | Signed checklist, known limitations, versioned release, maintenance/update schedule | **INCOMPLETE** |

### 24/7 and continuity requirements
- Background processing must be performed by a real local or hosted worker, not by an open browser tab.
- The user can control and review the system from any supported browser when the hosted backend is running.
- Worker health, queue depth, stuck jobs, failures, quota limits, storage, cost and publication status must be visible.
- Use retries with backoff, idempotency keys, dead-letter/retry queues, safe cancellation and resumable jobs.
- A restart or device change must not lose workflow state, memory, timeline, artifacts or approval records.
- Local/cloud failover must not duplicate uploads, lose work, or treat an old approval as valid for a changed package.
- Provide a documented degraded mode if a provider/API is unavailable.

### Final handover deliverables
1. Source repository with tagged release, clean build instructions and CI evidence.
2. Architecture and data-flow diagrams, threat model and permission matrix.
3. Installation and configuration guide for Android/browser access, local PC/laptop CPU runtime and hosted CPU runtime.
4. Database schema/migrations, memory model, backup/restore and recovery instructions.
5. Ten agent role cards, prompts/contracts, tool permissions, skill mappings, memory namespaces and evaluation results.
6. Separate Skill Library and Tool Library catalogues, plus commercial/hosted provider catalogue.
7. End-to-end newsroom operating guide from topic discovery to review package.
8. YouTube OAuth, upload, approval, rollback and analytics runbooks.
9. Monitoring dashboard, alert rules, troubleshooting guide and incident response procedure.
10. Security checklist, secret rotation guidance, asset-rights checklist and privacy/retention policy.
11. Test reports: unit, integration, bilingual parity, media QC, security, load, restart, recovery, cross-device and end-to-end acceptance.
12. Cost/quota report, free-tier limitations, provider alternatives and known limitations.
13. Versioned release notes, unresolved issue list, maintenance schedule and owner sign-off.

### Phase 3 acceptance gate
- Full end-to-end bilingual production runs repeatedly and reliably.
- Owner can review and approve/reject from Android or any supported browser.
- No publishing path can proceed without exact-package approval; automated negative tests prove the gate cannot be bypassed.
- Local and hosted CPU modes work; hosted mode remains accessible with the user's PC off.
- Backup/restore, restart, worker migration, duplicate prevention, rollback and incident recovery pass.
- Monitoring, cost/quota reporting and operational alerts work.
- Documentation enables another competent operator to install, operate, troubleshoot and recover the system without undocumented assistance.
- Owner signs off on the release and the exact handover package.

**Phase 3 status: NOT COMPLETE.** YouTube operations, production hosting, reliability, launch and handover remain unverified/incomplete.

---

## 4. Consolidated current status

| Area | Current evidence-based status |
|---|---|
| Master plan, agent memory policy, professional skill catalog | **COMPLETE as documentation** — present on the feature branch; not runtime implementation |
| Supervisor and agent registry foundation | **PARTIAL** — registration/task state/audit foundation exists; no verified ten-agent execution runtime |
| Ten professional agents | **INCOMPLETE** — role map exists; ten distinct trained/evaluated agents are not complete |
| Four-scope persistent memory | **INCOMPLETE** — specification exists; durable memory engine, sync, access control and recovery tests pending |
| Open-source Skill Library | **INCOMPLETE** — requirements/catalogue design exists; searchable operational service and reviewed entries pending |
| Open-source Tool Library | **INCOMPLETE** — requirements/catalogue design exists; searchable operational service and sandbox governance pending |
| Bilingual newsroom production | **PARTIAL** — modules and a review-gated production workflow exist; full automatic end-to-end acceptance pending |
| Device-independent web/PWA control | **INCOMPLETE** — requirement recorded; complete verified application not established |
| Local CPU worker | **INCOMPLETE** — no verified production acceptance |
| Hosted CPU worker / true 24/7 runtime | **INCOMPLETE** — no verified production deployment |
| YouTube publish and analytics operations | **INCOMPLETE / RE-VERIFY** — safe live workflow not verified |
| Final launch and handover | **INCOMPLETE** |

**Evidence caution:** Prior progress reports recorded Days 1–6 as complete and reported a historical CI run with 70 tests. Those historical claims are retained as history, not treated as proof that the current branch or full product passes today's acceptance criteria. Re-run the current test suite and verify the exact branch/commit before changing any status to COMPLETE.

---

## 5. Work order, dependencies and change control

1. Do not discard or replace the original 18-step sequence. It is mapped into the three phases above.
2. Keep the prior 15-day work order and later Day 15–18 continuation in the project history. The day labels are scheduling aids, not permission to skip acceptance gates.
3. Day 8 visual work, Day 9 bilingual voice work, and Day 10 captions/video/QC may be developed in parallel only where inputs are ready. Final review waits for all required outputs.
4. Foundation dependencies (identity, durable state, permissions, workflow contracts, memory interfaces and observability) must be established before production agents depend on them.
5. A module existing is PARTIAL until integrated, tested, and evidenced in the full workflow.
6. Documentation/specification completion must be reported separately from implementation completion.
7. Any scope or architecture change must be entered in the decision log with date, reason, impact, alternatives considered and owner approval where it changes a fixed requirement.
8. No merge, production deployment, live channel publishing, paid subscription or purchase is implied by this plan. Keep free-first and request explicit approval for consequential external changes.
9. Report only real blockers that require owner action. Continue autonomous engineering and verification where permissions and tools allow; do not wait unnecessarily.
10. Before closing a work session, record commit/PR references, tests run, results, unresolved issues, and the next executable task.

---

## 6. Definition of done — A to Z

The project is **FINISHED / HANDOVER READY** only when every item below is verified:

- [ ] All three phases and all 18 original delivery steps pass their acceptance gates.
- [ ] Ten distinct professional agents are implemented, trained, evaluated and operational.
- [ ] Each agent has isolated persistent memory; workflow, team and timeline memory are operational.
- [ ] Open-source Skill Library and Open-source Tool Library are separate, searchable, curated and governed.
- [ ] Commercial/hosted provider integrations are separately documented and tested.
- [ ] News discovery, research, fact-check, editorial selection, bilingual scripting, graphics, voice, subtitles, video and QC work as one automated pipeline.
- [ ] The owner only performs final package review and explicit approval/rejection as the routine production gate.
- [ ] Approval is immutable/hash-bound and publishing cannot bypass it.
- [ ] Responsive web/PWA control works from Android, laptop, PC and supported browsers.
- [ ] Local CPU and hosted CPU execution modes work with persistent shared state.
- [ ] Real 24/7 operation is demonstrated on an active hosted runtime, with uptime/limits accurately reported.
- [ ] YouTube upload, scheduling, analytics and policy workflows pass controlled tests.
- [ ] Security, privacy, rights, backups, restore, monitoring, failure recovery and rollback pass.
- [ ] Complete technical and operator documentation is delivered.
- [ ] Final test evidence, release tag, known limitations, cost report and owner sign-off are recorded.

Until all checks pass, the project status must remain **IN PROGRESS** and the remaining items must be shown explicitly. No claim of full completion or handover readiness may be made early.

---

## 7. Change record

- **2026-12-21 — v2.0 consolidated master plan:** reorganized the retained 18-step project and previous 15-day work order into exactly three delivery phases; added explicit complete/partial/incomplete/blocked status reporting; carried forward bilingual newsroom automation, final owner approval, Android/laptop/PC/browser access, local and hosted CPU runtime, free-first/no mandatory GPU, ten professional agents, role training, separate open-source Skill and Tool Libraries, provider literacy, and four persistent memory scopes. Added phase acceptance gates, operational reliability, YouTube operations, launch and handover checklist.
- **2026-12-21 — Prior requirements retained:** no public publishing without explicit approval of the exact final package; no assumption that documentation equals implementation; no mandatory GPU/expensive server; user-facing bilingual operation; owner review as the only routine manual production gate.
