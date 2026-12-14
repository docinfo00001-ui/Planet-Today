# Planet Today — Bilingual Content and Voice Requirement

Date recorded: 2026-12-14
Status: ACTIVE — owner-confirmed project-wide invariant; applies to every delivery day, agent, interface, workflow, output, and future product surface.

## Required languages
Planet Today must support both:
- English
- Bangla (বাংলা)

This is a core product requirement, not an optional later enhancement.

## Writing requirements
The system must be able to produce both English and Bangla versions of:
- News scripts and narration text
- Headlines and titles
- Descriptions and summaries
- Captions and subtitles
- Relevant editorial content and production metadata intended for viewers

For each selected news story, the workflow should support producing both language versions while preserving the same verified facts, source references, names, numbers, dates, quotations, uncertainty, and editorial context. Translation or localization must not add facts or change meaning.

## Voice requirements
The system must support spoken narration / voiceover in both:
- English
- Bangla

Voice production must retain the approved language-specific script, with appropriate pronunciation and natural delivery. Voice choice, provider, licensing, availability, and quality must be verified before being described as operational.

## Video outputs
The production workflow must support:
- An English-language video package
- A Bangla-language video package
- Shared underlying verified research and editorial decisions, with language-specific script, voice, captions, and relevant on-screen text

Whether both versions are generated together or as separate production jobs is an implementation detail; both must be supported.

## Editorial and quality gates
- Both language versions remain drafts until human editorial approval.
- A language-parity check must compare key facts, names, dates, quantities, quotes, source links, and uncertainty between versions.
- Captions must match the actual narration language.
- Voice output must be checked against the approved script for omissions, additions, pronunciation, and timing.
- No automatic public publishing is authorized by this requirement.

## Acceptance evidence
Do not mark bilingual capability complete until:
1. A real approved test brief can produce English and Bangla script drafts.
2. Automated tests cover language selection, required fields, source traceability, and cross-language fact parity.
3. English TTS and Bangla TTS are each tested with actual generated audio.
4. Audio is checked for script fidelity and intelligibility in each language.
5. Both language video paths pass the applicable quality checks.
6. The results and any provider/voice limitations are recorded in GitHub.

## Current implementation status (2026-12-14)
- Day 7 script-writing prototype currently creates a deterministic English-only draft.
- Bangla script generation is not implemented or verified yet.
- English voice generation is not implemented or verified yet.
- Bangla voice generation is not implemented or verified yet.
- Bilingual video output is not implemented or verified yet.
- The current English-only prototype must not be mistaken for completion of this requirement.

## Project-wide scope confirmation
This file is subordinate to and must be read together with the authoritative `docs/PROJECT_LANGUAGE_POLICY.md`. The requirement is not limited to writing and voice: it applies to every relevant Planet Today agent, interface, task handoff, report, notification, editorial/research workflow, media output, YouTube operation, and future website, magazine, or media-network product.

## 2026-12-14 implementation update — script text variants
- Implemented optional English (`en`) and Bangla (`bn`) script variants in `create_script_draft`.
- The service requires reviewed localized headlines and summaries for each requested language; it does not invent or machine-translate missing Bangla content.
- Both variants preserve the same source records and remain human-review-required.
- CI run #90 / 49291830902: **79 passed in 0.31s**; logs inspected.
- This verifies deterministic bilingual script assembly only. Actual voice generation, audio fidelity, bilingual video, and end-to-end newsroom acceptance remain NOT IMPLEMENTED / NOT VERIFIED.
