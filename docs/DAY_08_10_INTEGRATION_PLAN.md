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


## Day 8 semantic parity implementation — 2026-12-14

- Added a canonical fact ledger. Each fact has a stable fact ID, canonical statement, exact entity list, exact quantity/date/unit list, and source IDs.
- Added per-language fact coverage. English and Bangla each require a supporting script excerpt for every fact, a MATCHED status, and exact entity/quantity preservation.
- Enforced identical source provenance and editorial-decision IDs across both language versions.
- Added a human editor parity attestation with reviewer identity and ISO-8601 timestamp. Meaning-level translation equivalence cannot be proven by string matching alone; the editor must compare both language excerpts against the canonical source facts.
- Added a Script Review dashboard workflow to record the fact ledger and both language mappings. Saving a parity review resets the script's production approval so the revised package must be reviewed again.
- Production preview now fails closed if any language, fact, source, entity, quantity, or parity sign-off is missing or inconsistent.
- Added focused tests for missing Bangla facts, entity/quantity mismatch, source mismatch, duplicate fact IDs, missing sign-off, and parity review persistence.
- Scope boundary: this verifies traceability and deterministic parity fields. It does not independently establish that the canonical facts are true; editors must verify them against source material. The actual news story still needs a real newsroom editor to complete the fact ledger and review.
