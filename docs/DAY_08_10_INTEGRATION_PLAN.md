# Days 8–10 — Production Newsroom Integration

Status: IN PROGRESS — integration branch created 2026-12-14.

## Existing implementation audit
- Day 8 PR #8 provides a structural bilingual package validator. It is not yet wired into the live dashboard draft workflow and does not prove semantic fact parity.
- Day 9 PR #9 provides a Unicode SVG title-card generator with provenance. It is not a licensed photo/video library.
- Day 10 PR #10 provides eSpeak-based local WAV generation. The owner rejected the generated English and Bangla audio as robotic and unclear. eSpeak is prohibited as the production voice.

## Integration requirements
1. One approved research brief and editorial decision must drive both language packages.
2. English and Bangla script outputs must preserve shared facts, names, dates, quantities, uncertainty, and source IDs.
3. Validate the full Day 8 acceptance contract before media generation.
4. Generate Day 9 graphics with source attribution and asset-rights metadata; never invent imagery.
5. Replace eSpeak with a free/open-weight neural TTS backend. Candidate: Maya 2 Native, subject to hardware, pronunciation, license-component, and real listening checks.
6. Render preview assets for owner review. Owner approval is a separate gate from editorial approval.
7. Publication must remain disabled until the owner explicitly approves the exact final package.

## Acceptance
- Dashboard-to-production integration test from an approved research brief.
- English and Bangladesh-standard Bangla script/audio paths.
- Tests reject missing language, missing source provenance, rejected editorial package, and publication without owner approval.
- Real output audio is reviewed for intelligibility, naturalness, accent, pace, names, and script fidelity.
- Full CI and a recorded integration run are required before marking complete.

## Current limitations
This branch is a workstream record, not evidence that integration or real neural audio is complete. No paid provider or credit is authorized.
