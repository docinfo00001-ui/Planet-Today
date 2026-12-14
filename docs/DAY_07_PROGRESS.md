# Day 7 Progress — Script Writing

Date: 2026-12-14
Status: COMPLETE — implementation merged directly to main and CI-verified.

## Implemented
- Added `script_drafts` table with foreign keys to the research brief and editorial decision.
- Added `planet_today.script_writing.create_script_draft`.
- Draft creation requires an APPROVED research brief and latest SELECTED editorial decision.
- Builds a structured English-only prototype script using only stored story summaries. This does not satisfy the active Bangla + English requirement.
- Preserves source ID, publisher, and HTTPS URL for each source.
- Rejects missing summaries, missing sources, invalid source URLs, and missing writer identity.
- Every draft is stored as a new append-only record with DRAFT_REVIEW_REQUIRED status.
- Every draft creation is recorded in the shared audit log.
- Added listing of draft history and five acceptance/regression tests.

## TDD and correction record
- RED run #80 / 49290419719 — failed at test collection because script_writing module did not yet exist (expected RED).
- Initial implementation run #81 / 49290494213 — 74 passed, 1 failed. The gate returned the approval error before the missing-selection error.
- Schema integration run #82 / 49290505090 — 74 passed, 1 failed. The selected gate was correct but its uppercase message did not match the lowercase validation contract.
- Correction: check the latest editorial decision before approval and normalize the message to lowercase.
- Final run #83 / 49290651981 — SUCCESS; 75 passed in 0.33s. Job logs inspected.
- Final implementation commit: e072788e880c7b7740edca4d9263d0a6e4088253.

## Limitations and safety boundary
- This first script writer is a deterministic, source-grounded template, not a live LLM-generated news script.
- It does not independently verify source content or determine truth.
- Human editorial review remains mandatory.
- No live news story has been processed through this stage in production.
- No voice, visual, video, scheduling, or publishing action is performed here.

## Bilingual requirement clarification
The owner confirmed on 2026-12-14 that Planet Today must support both Bangla and English for writing and voice. The English-only Day 7 script prototype is an intermediate implementation only. Bangla writing, both-language voiceover, and bilingual video paths remain NOT IMPLEMENTED / NOT VERIFIED and must be completed and tested within the remaining approved delivery work.
