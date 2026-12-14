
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
