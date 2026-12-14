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
- Full repository regression on 2026-12-14: GitHub Actions run #49295380344, 80 passed in 0.49s.
- These are code/CI tests only. They do not prove that an external provider accepted a request or generated a response.

## Current blocker
The repository defaults now target Groq's Free-plan-compatible endpoint/model, but the account tier and credential cannot be verified from repository tools. No live request has been sent. Therefore no live model request was sent and no cost was incurred.

## Completion criteria
Mark LIVE VERIFIED only after a real provider request returns successfully, the analyst validates its structured response against the synthetic source-ID allowlist, usage/cost evidence is recorded, and the result is inspected. Until then, status remains LIVE VERIFICATION BLOCKED / UNVERIFIED.
