# Days 8–10 — Script, Visual and Voice Production Integration

Status: IMPLEMENTED IN PART ON `integrate/day1-12-single-newsroom`; real production acceptance is not yet established.

## Day 8 — Script writing and bilingual parity
- Bilingual script draft support exists for English (`en`) and Bangla (`bn`).
- Both versions must derive from the same approved research brief and selected editorial decision.
- A canonical fact ledger records stable fact IDs, canonical facts, entities, quantities/dates/units and source IDs.
- Per-language coverage records the supporting excerpt and matched entities/quantities.
- Source provenance and editorial-decision IDs must match across languages.
- A named editor's parity attestation is required. Automated checks cannot prove semantic equivalence or factual truth.
- Production preview fails closed when required facts, language coverage, source provenance or parity sign-off is missing.

## Day 9 — Visual assets
- Attributed SVG title-card generation is integrated.
- Source IDs are retained for provenance.
- This is not yet a full multi-scene newsroom graphics system, licensed footage library, or automated rights-clearance service.
- Only assets with verified usage rights may be used in a publishable package.

## Day 10 — Voice and narration
- Maya 2 Native adapter is implemented as the intended free/open-weight local TTS path.
- eSpeak output was rejected by the owner and must not be used as production narration.
- The adapter requires a compatible runtime and generates a review-only WAV; publication remains blocked pending owner approval.
- CI uses deterministic synthetic test TTS to validate orchestration. It does not validate real Maya inference, Bangla pronunciation, English pronunciation, naturalness, accent, pace, names, or script fidelity.
- Real inference and listening review in both languages are mandatory production acceptance checks.

## Integrated acceptance path
Approved brief → selected editorial decision → bilingual draft → fact ledger and parity attestation → approved script → attributed visual assets → real bilingual narration → captions synchronized to actual audio → MP4 assembly → technical QC → editorial review → owner review.

## Verification boundary
- CI verifies deterministic bilingual structure, gate enforcement, and MP4 container assembly using synthetic test audio.
- Real story acceptance requires permitted source material, claim/evidence review, editorial decisions, real Maya audio, human caption synchronization, visual/rights review, and end-to-end playback inspection.
- Do not mark Days 8–10 production-complete based only on CI or generated placeholder assets.
- No paid service or credit is authorized by this document.
- No upload or publication is allowed without explicit approval of the exact final output.
