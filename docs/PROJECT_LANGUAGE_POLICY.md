# Planet Today — Project-Wide Language Policy

**Decision date:** 2026-12-14  
**Status:** ACTIVE — confirmed project-wide owner requirement  
**Applies to:** The entire Planet Today project, all delivery days, all agents, all product surfaces, and all future expansion.

## 1. Mandatory languages
Planet Today is a bilingual Bangla + English project. Both languages are first-class supported languages. Neither is a secondary add-on or a deferred optional feature.

## 2. Project-wide coverage
This policy applies across the complete system, including:
- Supervisor, Research, Fact-check, Editorial, Script, Visual, Voice, Video, Quality-control, YouTube Operations, Analytics, Audit/Reporting, Developer/Technician, and any future specialist agents.
- User-facing interface, settings, controls, status messages, help, reports, notifications, and generated deliverables.
- News research presentation, editorial packages, headlines, scripts, summaries, descriptions, captions, subtitles, graphics text, narration, voiceovers, and videos.
- YouTube channel operations and future website, digital magazine, and media-platform experiences.
- Logs and technical records must preserve Unicode Bangla correctly wherever user-facing text or source content is stored or displayed.

## 3. Output behavior
- Every relevant content-production workflow must support Bangla and English.
- A selected story must be capable of producing a complete English package and a complete Bangla package.
- The operator may choose one language or both for a task; the system must not silently drop either language when both are requested.
- Both language versions must be based on the same approved research and editorial decision.
- Translation/localization must preserve facts, names, dates, numbers, quotations, attribution, uncertainty, and source links.
- The system must not fabricate a translation for content that cannot be safely translated; it must flag uncertainty for human review.

## 4. Voice and media
- English and Bangla voice/narration are both mandatory capabilities.
- Each language's voice track must correspond to its approved script and matching captions/subtitles.
- Video generation must support separate language-specific versions, including the appropriate voice, captions, graphics text, and metadata.
- TTS provider, voice availability, pronunciation quality, licensing, and runtime reliability require real tests before operational claims.

## 5. Agent and interface requirements
- Agents must understand and preserve the requested output language.
- Shared task schemas must carry an explicit language or language-set field where relevant.
- Agent handoffs must retain language choice and not silently switch languages.
- User-facing responses and reports must be available in Bangla and English; where practical, allow bilingual display.
- Language is a cross-cutting system property, not a responsibility isolated to the Script or Voice Agent.

## 6. Quality and approval gates
- Validate Bangla Unicode rendering and storage.
- Validate language selection and preservation across agent handoffs.
- Compare both language packages for factual parity, names, dates, quantities, quotes, attribution, and uncertainty.
- Confirm voice-to-script fidelity and caption-to-audio language match for each language.
- Both packages remain review-required until a human editor approves them.
- This policy does not grant permission for automatic public publishing.

## 7. Acceptance criteria
Project-wide bilingual completion requires evidence that:
1. All relevant agents and task contracts preserve language selection.
2. The user-facing product/interface can be used in Bangla and English.
3. A real reviewed story produces complete Bangla and English text packages.
4. Actual Bangla and English voice audio is generated and checked.
5. Separate Bangla and English video paths pass quality checks.
6. YouTube metadata and future product surfaces support both languages.
7. Automated tests cover Unicode, language propagation, required outputs, and cross-language factual parity.
8. Limitations, provider choices, and test evidence are recorded in GitHub.

## 8. Current status — do not overstate
This is an approved project requirement, not a completed capability.
As of 2026-12-14, the Day 7 script prototype is English-only. Bangla writing, both-language TTS, bilingual video, project-wide language propagation, and bilingual user interface have not yet been fully implemented or verified.

## Implementation evidence update — 2026-12-14
- Script writer now accepts `en` and `bn` language selections and creates per-language draft variants from reviewed localized content.
- Missing requested localization is rejected rather than guessed; Bangla Unicode persistence and shared source traceability are covered by automated tests.
- CI run #90 / 49291830902 passed 79 tests.
- Project-wide language propagation through every agent, bilingual UI/reports, TTS audio, video, and YouTube operations is still incomplete and must not be called operational until separately implemented and verified.
