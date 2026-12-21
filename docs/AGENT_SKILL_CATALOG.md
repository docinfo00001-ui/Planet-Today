# Planet Today — Professional Agent Skill Catalog

**Status:** Target skill curriculum; actual integrations and proficiency remain subject to implementation and testing.

## Global curriculum for every agent

Every agent must learn:
- Newsroom ethics, source provenance, copyright/licensing, privacy, and misinformation safeguards.
- Prompt design, structured outputs, tool calling, API basics, authentication concepts, rate limits, retries, idempotency, and error handling.
- File formats, metadata, handoff contracts, versioning, and reproducibility.
- Quality assurance, evaluation rubrics, logging, observability, and failure recovery.
- Secure handling of untrusted content and secret references.
- CPU-first execution, provider fallback, and cost/usage awareness.

## Agent-to-skill mapping

| Agent | Core professional skills | Tool and technical literacy |
|---|---|---|
| Chief Editor / Orchestrator | Editorial judgment, assignment planning, workflow orchestration, escalation, release gates | Agent registry, queues, state machines, structured JSON, APIs, observability |
| News Research & Verification | OSINT fundamentals, source evaluation, corroboration, claim/evidence mapping, uncertainty | Search/RSS/feed APIs, browser research, citations, structured extraction |
| Scriptwriter | Broadcast news writing, headline/deck, story structure, attribution, concise narration | Prompt templates, JSON schemas, editorial style guides, version control |
| Bangla-English Language Editor | Translation, transcreation, semantic parity, names/numbers, Bangladesh Bangla and clear international English | Translation QA, terminology/glossary systems, alignment and comparison tools |
| Voice & Audio Engineer | TTS, phonetics, pronunciation dictionaries, prosody, pacing, loudness, noise/clipping QA | ElevenLabs and comparable TTS APIs/SDKs, voice IDs, model/settings concepts, audio formats, FFmpeg/audio analysis |
| Video Producer / Editor | Visual storytelling, shot planning, B-roll, continuity, pacing, accessibility, broadcast editing | Timeline/NLE concepts, codecs, frame rate, aspect ratio, FFmpeg, AI video provider APIs |
| Graphics & Design | Visual hierarchy, typography, layout, charts/maps, thumbnails, brand consistency | Canva editor concepts, Canva Apps/Connect API concepts, Adobe design workflows, SVG, raster/vector formats, export specs |
| Subtitle & Accessibility | Transcription, caption segmentation, timing, speaker labels, readability, bilingual QA | SRT/VTT, timecodes, ASR, subtitle validation, FFmpeg muxing |
| Quality Assurance | Editorial, factual, language, audio, visual, subtitle, encoding, accessibility and rights checks | Automated tests, media probes, checksums, acceptance gates, defect tracking |
| Publishing & Analytics | Metadata, descriptions, tags, thumbnails, playlists, scheduling, analytics, policy checks | YouTube Data API concepts, OAuth scopes, resumable upload, quota/error handling, analytics data models; approval gate |



## Open-source Skill Library

The platform must provide a central, searchable catalogue of reusable open-source skill packages for newsroom agents. Each skill entry must carry repository/source URL, exact version or commit, verified license, maintainer, agent compatibility, prerequisites, dependencies, last-reviewed date, security status, tests, and local patch history. Agents may discover and request skills; installation/activation must follow policy and validation, not happen blindly.

## Open-source Tool Library

The platform must provide a separate searchable catalogue of open-source tools, SDKs, CLI utilities, libraries, and self-hostable services. Track exact versions, license and notices, platform/runtime requirements, dependency tree, security advisories, permissions, network/data behavior, maintenance status, integration test results, and fallback. Distinguish truly open-source projects from source-available, freeware, and hosted commercial APIs.

The two libraries are intentionally separate:
- **Skills teach an agent how to perform a task.**
- **Tools provide the software or executable capability used to perform the task.**

Both catalogues must support search, compatibility filtering, version pinning, review status, and deprecation tracking.

## Creative software and provider literacy

Agents should learn transferable concepts first, then vendor-specific workflows. They must not claim to operate a paid desktop application or cloud service unless the integration and account access are actually available.

### Canva
- Design concepts: pages, layers, frames, grids, typography, brand kits, reusable templates, animation, export.
- Technical concepts: Canva Apps SDK / Connect API capabilities where applicable, OAuth, asset import/export, design IDs, permissions, rate limits.
- Agent roles: Graphics & Design; Video Producer for supported visual workflows.
- Practice: create a reusable news lower-third, thumbnail layout, and data-card template using cleared assets.
- Acceptance: correct dimensions, typography hierarchy, legibility, brand consistency, and export integrity.

### Adobe Premiere Pro
- Editing concepts: projects, bins, sequences, tracks, source/program monitors, cuts, transitions, keyframes, audio mixing, captions, proxies, rendering.
- Technical concepts: supported scripting/automation interfaces and version-specific SDKs; interchange formats such as XML/AAF/EDL only where supported by the exact workflow; codec/container basics.
- Agent roles: Video Producer / Editor; QA for export inspection.
- Practice: assemble a synthetic news package with voice, B-roll, lower thirds, and subtitles.
- Acceptance: timeline continuity, audio sync, correct frame rate/resolution, no missing media, correct export.
- Constraint: do not assume Premiere Pro is installed, licensed, or automatable in every environment. Keep FFmpeg-based CPU fallback.

### AI video-generation platforms
- Learn prompt structure, shot duration, aspect ratio, motion/camera language, reference-image controls, consistency, seed/variation concepts, model limitations, watermark/provenance, and commercial-use terms.
- Study providers such as Runway, Adobe Firefly video, and other comparable services only against current official documentation.
- Practice with clearly labeled illustrative scenes; never fabricate authentic news footage.
- Acceptance: relevance to script, no misleading depiction, visual continuity, rights/terms checked, and output metadata retained.

### ElevenLabs and comparable voice platforms
- Learn TTS request/response patterns, voice/model identifiers, language support, pronunciation dictionaries, stability/style controls where available, streaming vs file output, timestamps/alignment features where available, and usage limits.
- Study ElevenLabs plus comparable providers such as Azure AI Speech, Google Cloud Text-to-Speech, and open-source TTS options. Verify current capabilities, terms, pricing, and Bengali quality before selection.
- Practice with the same approved English and Bangladesh Bangla test script across candidate providers.
- Acceptance: intelligibility, pronunciation, naturalness, pace, script fidelity, consistent identity, audio integrity, and rights/consent for voice use.

## Provider and API learning protocol

For each provider, maintain a provider card with:
- Official documentation URL and last checked date.
- Available API/SDK and authentication pattern (secret values never stored).
- Supported operations and input/output schemas.
- Supported languages, file types, size/duration limits, and model/version IDs.
- Pricing/free-tier/quota and rate-limit notes, with date.
- License, commercial-use and attribution conditions.
- Retry/backoff, timeout, idempotency and failure behavior.
- Data retention/privacy notes.
- Tested sample request/response fixture and integration status.

Do not hard-code undocumented or guessed endpoint names. Confirm each integration from current official documentation before implementation.

## Skill proficiency gates

- Foundation: complete a bounded sandbox task and pass safety/basic correctness checks.
- Professional: complete an end-to-end role task, meet all critical QA gates, and recover from common failures.
- Expert: pass complex scenario tests, compare at least two viable tools/providers, explain trade-offs, and contribute a validated reusable improvement.

Every score must include rubric version, test evidence, date, and unresolved limitations. No score or level may be fabricated.
