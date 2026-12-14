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

## 2026-12-14 — Live AI and end-to-end acceptance evidence

- PR #3 merged to `main`; merge commit `995088b2e459417fd05062657b7eb252fa303143`; merged state independently confirmed.
- Groq Free-plan model `openai/gpt-oss-20b` returned a real live completion: run #4 / ID `49355906901`, exact response `PLANET_TODAY_LIVE_TEST_OK`.
- Root cause of earlier HTTP 403: Cloudflare Error 1010 / `browser_signature_banned`, caused by the Python urllib default User-Agent. The smoke test was corrected with `Planet-Today/0.1`; the application provider was then updated to use the same descriptive User-Agent.
- Regression guard: `tests/test_llm_provider.py` asserts the User-Agent. A first RED CI run #137 / ID `49356473049` failed on the missing header as expected; after the provider fix, CI run #139 / ID `49356489135` succeeded with **81 passed in 0.37s**, and both CI jobs passed.
- Added `.github/workflows/live-newsroom-ai-e2e.yml` to verify one live path: reviewed technical RSS feed → HTTPS pinned-IP fetch → research brief creation → actual `analyze_research_brief` with `call_configured_model` → structured/source-ID validation.
- Live E2E run #1 / ID `49356536224`: **success**; 22 RSS items parsed, 22 briefs created, analyst validation PASS, source citations PASS, `AI_DRAFT_REQUIRES_HUMAN_REVIEW`, `model_truth_verified=false`. Ephemeral in-memory DB; generated analysis not persisted; nothing published.
- No payment, upgrade, or credit purchase was made. API secret stayed masked.

### Status boundary
- **Day 7 acceptance target:** complete for the previously defined scope (PR #3 merged + real live AI response verified).
- **Live feed-to-analyst component acceptance:** verified by the E2E workflow above.
- **Not complete / not claimed:** production orchestration (the current `run_live_research_cycle` does not invoke the analyst itself), complete editorial/fact-check approval of live news, reviewed bilingual script generation from live analysis, TTS/video, production deployment, scheduling, or public publishing. Human review remains mandatory.
