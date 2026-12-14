# Day 7 Progress — Script Writing

Date: 2026-12-14
Status: IMPLEMENTED AND CI-VERIFIED — bilingual text variants are supported when reviewed localized content is supplied.

## Implemented
- Added `script_drafts` table with foreign keys to the research brief and editorial decision.
- Added `planet_today.script_writing.create_script_draft` with optional `languages` selection (`en`, `bn`); the backwards-compatible default is English.
- Requires an APPROVED research brief and latest SELECTED editorial decision.
- Can create English and Bangla script variants from explicitly supplied localized headlines and summaries in the reviewed brief.
- Bangla Unicode is preserved in the JSON database round trip.
- Refuses to guess or auto-translate if a requested localized headline/summary is missing.
- Both language variants retain identical source IDs, publisher names, and HTTPS URLs.
- Each draft is append-only, remains `DRAFT_REVIEW_REQUIRED`, and records an audit event including requested languages.
- Added bilingual tests for both-language output, missing localization rejection, Unicode persistence, and unsupported languages.

## TDD and verification
- Original Day 7 implementation: run #83 / 49290651981 — 75 passed.
- Bilingual RED run #89 / 49291729272 — 75 passed, 4 failed because the new `languages` interface did not yet exist (expected RED).
- Bilingual GREEN run #90 / 49291830902 — SUCCESS; **79 passed in 0.31s**; GitHub Actions job logs inspected.
- Bilingual implementation commit: `7e7bbf9a954c4749c851300efac2dddfe8e1ad28`.
- Bilingual acceptance tests commit: `ecc4dd50f74aff55e37fefe4c1f682decdcb1f1a`.

## Limitations and safety boundary
- This is deterministic template assembly, not live LLM translation or automatic translation.
- Bangla output requires reviewed Bangla localization in the research brief. A complete live newsroom localization workflow has not yet been demonstrated.
- No actual TTS audio has been generated or checked in either language.
- No bilingual video output has been generated or quality-checked.
- No live story has passed the complete end-to-end workflow.
- Human review remains mandatory; no scheduling or public publishing is performed.


## Day 1–7 cross-stage integration acceptance
- Added `tests/test_bilingual_newsroom_integration.py` to exercise the full reviewed fixture workflow: reviewed feeds → source records → research cluster/brief → reviewed claim evidence → fact-check verdict → research approval → editorial selection → bilingual script draft.
- CI verification: GitHub Actions run #110 / ID `49292821148`, exact commit `8de6b3d419cf069c269fbcd56fbb1a858e98e0ef`; job `test` succeeded; full suite output **80 passed in 0.53s**. Job logs inspected.
- The test uses inline RSS XML fixtures and fixture evidence; it proves integration behavior, not live publisher retrieval or independent real-world truth verification.
- Status: **Cross-stage integration test completed and CI-verified.** Live RSS, live newsroom case, production deployment, and live LLM generation remain unverified/pending.
