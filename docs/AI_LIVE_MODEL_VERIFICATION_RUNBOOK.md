# Planet Today — Live AI Model Verification Runbook

Date: 2026-12-14
Status: **LIVE FEED-TO-ANALYST ACCEPTANCE FLOW VERIFIED** (CI technical acceptance; production orchestration remains incomplete)

## Purpose
Verify a bounded live path from an approved technical RSS probe through the database-backed research subsystem and the evidence-grounded AI analyst. This is a technical acceptance test, not authorization to publish model output.

## Provider configuration and spend guard
- Provider: Groq OpenAI-compatible API.
- Model default: `openai/gpt-oss-20b`.
- Base URL default: `https://api.groq.com/openai/v1`.
- Secret name: `PLANET_TODAY_LLM_API_KEY` (GitHub Actions secret; never print, read back, or commit the value).
- Owner confirmed the account is on the Free plan and instructed that work remain without payment. No paid upgrade, credit purchase, or billing action was performed.
- The test sends one live analyst completion request. The API key is used only from the Actions secret store.
- Requests use the descriptive `Planet-Today/0.1` User-Agent. Do not replace it with Python's default urllib signature.

## Current verified evidence

### 1. Repository and automated tests
- PR #3 was merged to `main`; merge commit: `995088b2e459417fd05062657b7eb252fa303143`.
- Latest complete Python CI run after the User-Agent fix: run #139 / ID `49356489135`, commit `e01bf80b7eb8925f83ae19c16fe2b91d83167263`; **81 passed in 0.37s**. Both `test` and `groq-auth-check` jobs succeeded.
- The provider regression test asserts the descriptive User-Agent is present.
- Earlier RED run #137 / ID `49356473049` failed because the new User-Agent assertion was not yet implemented; the following provider fix made the next run green.

### 2. Live model completion smoke test
- Run #4 / ID `49355906901`: **success**.
- Model: `openai/gpt-oss-20b`.
- Exact validated response: `PLANET_TODAY_LIVE_TEST_OK`.
- Usage reported by provider: 84 prompt tokens, 24 completion tokens (6 reasoning tokens), 108 total tokens.
- This proves live Groq inference, not merely API key authentication or model-list access.

### 3. Live RSS → research brief → live AI analyst acceptance flow
- Workflow: `.github/workflows/live-newsroom-ai-e2e.yml`.
- Run #1 / ID `49356536224`, commit `35ea724aaa9123142c205d2e2b6c9db50c679cc1`: **success**.
- Live RSS feed: BBC News World technical probe.
- Feed transport: HTTPS pinned-IP, redirects disabled.
- Observed output: 22 RSS items parsed, 22 research briefs created.
- The selected brief was passed to `analyze_research_brief(..., call_configured_model)` using the actual repository provider and analyst modules.
- Validation passed: structured analyst response, required fields, allowed source-ID citations, and no empty citations on factual points.
- Safety flags: `analysis_status=AI_DRAFT_REQUIRES_HUMAN_REVIEW`; `model_truth_verified=false`.
- Database was in-memory and ephemeral; generated analysis was not persisted; nothing was published.
- The workflow logs only aggregate test metadata, not the generated analysis or secret.

## Root cause and correction record
1. **Failure:** first live completion attempt returned HTTP 403.
2. **Evidence/root cause:** response body identified Cloudflare Error 1010 / `browser_signature_banned`; this was not an invalid key or Free-plan model-permission error.
3. **Correction to smoke test:** descriptive `User-Agent: Planet-Today/0.1`.
4. **Follow-on smoke-test issue:** response body was initially blank because the 24-token completion cap was consumed mostly by reasoning.
5. **Correction to smoke test:** completion cap raised to 128 and reasoning effort set to low; exact response then passed.
6. **Regression prevention:** the application provider itself previously lacked the descriptive User-Agent even though the smoke workflow had it. Added the same header to `src/planet_today/llm_provider.py` and a regression assertion to `tests/test_llm_provider.py`. Full CI passed afterward.

## Important architecture limitation
The acceptance workflow composes the current modules in CI. `run_live_research_cycle` fetches, ingests, and builds research briefs; it does **not** itself call the AI analyst. The E2E workflow explicitly passes the resulting brief into `analyze_research_brief`. Therefore the feed-to-analyst component path is live-verified, but a production application orchestrator, operator-facing newsroom UI, complete claim verification, reviewed bilingual script production, TTS/video, deployment, scheduling, and publishing are not thereby verified or enabled.

## Safe rerun and completion criteria
- Use the dedicated GitHub Actions workflow only when a live request is intended; one run performs one analyst inference call.
- Confirm the owner-approved Free plan remains active before rerunning. Never upgrade, buy credits, or add billing.
- Never log the key, authorization header, full generated analysis, or private newsroom content.
- Keep live generated analysis ephemeral and human-review-required.
- Mark the live component acceptance as verified only when feed fetch, research brief creation, model response, structured validation, source-ID validation, and safety flags all pass.


## Superseding live bilingual verification — 2026-12-20

The latest workflow revision now performs two bounded live model calls after a real reviewed-feed technical probe: one evidence-grounded analyst completion and one English/Bangla script completion. The exact integration-head run `50629684204` passed on commit `8a5baf6ff11d41f7e26b6048424ee7fa1e74c3bf`:
- BBC World RSS: 24 items parsed; 24 research briefs created.
- AI analyst: structured response and source-ID citation validation passed.
- AI script writer: both `en` and `bn` versions generated; identical source-ID sets validated.
- Safety: both outputs remain human-review drafts; analyst truth is not marked verified; CI data is ephemeral and nothing is published.
- A regression test exposed and fixed a real bug: bilingual drafts could cite different source sets. The test failed on `021a891c`, then passed after the generator was changed to require identical source IDs.
- The exact final integration head's Python Tests passed (256 tests) and all five Parallel Audit Team jobs passed. This is live component acceptance, not human semantic parity or production deployment approval.

The live workflow uses the GitHub Actions secret `PLANET_TODAY_LLM_API_KEY`; the value is never logged. The run used two bounded completions under the configured Groq free-plan setup. No paid upgrade or purchase was made.
