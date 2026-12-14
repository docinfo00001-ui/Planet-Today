# Planet Today — Live AI Model Verification Runbook

Date: 2026-12-14
Status: IMPLEMENTED LOCALLY / MOCK-TESTED / LIVE CALL NOT YET VERIFIED

## Purpose
Run one tightly bounded live request through the repository's existing OpenAI-compatible provider and evidence-grounded analyst. This is a technical acceptance test, not authorization to publish model output.

## Required operator configuration
Configure these values only in a trusted secret manager or local environment; never commit them:
- `PLANET_TODAY_LLM_API_KEY`: provider API key.
- `PLANET_TODAY_LLM_MODEL`: optional; defaults to Groq's `openai/gpt-oss-20b`.
- `PLANET_TODAY_LLM_BASE_URL`: optional HTTPS-compatible API base URL; defaults to `https://api.groq.com/openai/v1`.

Current intended provider configuration is Groq Free plan with `openai/gpt-oss-20b`. Before a live call, verify the account is still on the Free plan and that no paid upgrade, credit purchase, or payment method is required. Do not switch tiers or incur charges.

A request may incur provider charges. No live request is to be initiated merely because secrets happen to exist.

## Safe one-request verification procedure
1. Confirm the owner-approved provider, model, and spend cap.
2. Place credentials in the deployment secret store; do not print or log secret values.
3. Use a synthetic, non-sensitive test brief with two fabricated source IDs and no real personal data.
4. Call `call_configured_model(build_analyst_prompt(test_brief))` once.
5. Pass the returned JSON to `analyze_research_brief` and verify:
   - valid JSON and all required structured fields;
   - every factual point cites only source IDs present in the synthetic brief;
   - unsupported / missing evidence is identified as unknown;
   - status is `AI_DRAFT_REQUIRES_HUMAN_REVIEW`;
   - `model_truth_verified` remains false.
6. Record provider, model, UTC timestamp, request/response IDs if available, token usage/cost if returned, test outcome, and non-sensitive error details. Never record the API key or full authorization header.
7. Do not persist or publish generated content.

## Current evidence
- `src/planet_today/llm_provider.py` implements an HTTPS-only OpenAI-compatible chat-completions adapter using environment configuration.
- `src/planet_today/ai_research_analyst.py` builds evidence-constrained prompts and rejects source IDs not in the supplied brief.
- `tests/test_llm_provider.py` covers missing API key/model, configured request construction/response parsing using a mocked HTTP boundary, and rejection of insecure HTTP endpoints.
- Focused provider tests on 2026-12-14: 4 passed locally. Full repository CI: GitHub Actions run #131 / ID `49353239934`, 81 passed in 0.42s; job logs inspected. Groq auth job in the same run succeeded: Actions secret was present, Groq GET `/models` authenticated successfully, and `openai/gpt-oss-20b` was returned as active.
- The Groq API key and model-list access are verified. The check uses GET `/models` only; it does not send a chat-completion request or consume model tokens. A real model completion response remains unverified.

## Current blocker
The repository defaults target Groq's documented Free-plan model and endpoint. The official Free-plan rate-limit table lists `openai/gpt-oss-20b`. The Actions secret authenticated successfully and the model is listed active. The account's actual tier is not visible to this workflow. No live inference request has been sent to avoid any chance of paid usage. Therefore no live model request was sent and no cost was incurred.

## Completion criteria
Mark LIVE VERIFIED only after a real provider request returns successfully, the analyst validates its structured response against the synthetic source-ID allowlist, usage/cost evidence is recorded, and the result is inspected. Until then, status remains LIVE VERIFICATION BLOCKED / UNVERIFIED.
