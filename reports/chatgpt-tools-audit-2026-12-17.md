# ChatGPT Productivity Tools Audit

**Date:** 2026-12-17  
**Scope:** Tool availability and read-only connectivity checks for the Planet Today workflow.  
**Status:** Partial audit; no paid plans purchased and no publishing or destructive actions performed.

## Executive summary
The runtime tool catalog exposes integrations for Browser Use, GitHub, Firecrawl, Notion, Canva, Figma, Descript, ElevenLabs, Todoist, Runway, and other services. Catalog visibility means the tool is available to this ChatGPT runtime; it does **not** prove that every external account is authenticated, every feature is permitted, or the Android app has the same controls.

## Evidence-backed checks
| Service | Evidence / result | Status |
|---|---|---|
| GitHub | Read `docinfo00001-ui/Planet-Today` README.md successfully from default branch `main`. | **Verified read access** |
| Firecrawl | Authenticated Alexandria capability search returned successfully; 0 credits used. | **Verified tool response** |
| Browser Use | Public-only read task started for the Planet Today Streamlit URL; run `339b5eb8-08bd-48d4-b806-5752257711a2` was still running at last check. | **Pending; no findings yet** |
| Browser tab integration | Earlier `Browser.list_tabs` returned “Browser access requires the originating browser context.” | **Blocked in this Android-originating context** |
| Notion, Canva, Figma, Descript, ElevenLabs, Todoist, Runway | Their tool methods are present in the runtime catalog. No account-specific read test was completed in this audit. | **Available in catalog; account access unverified** |
| Gmail, Google Calendar | Previously reported as installed. This audit did not test their account data access. | **Installed per prior status; not tested here** |
| Streamlit | No dedicated Streamlit connector was identified in the inspected tool catalog. The Planet Today app is deployed on Streamlit Community Cloud, which is distinct from having a Streamlit ChatGPT connector. | **No dedicated connector confirmed** |

## Planet Today repository facts read from README
- Project is a bilingual Bangla + English worldwide news project.
- Human editorial approval is mandatory before public release.
- README describes a Streamlit private-beta dashboard with human-reviewed RSS source registration, live feed collection, research briefs, Groq analysis, bilingual script drafts with source-ID validation, editorial review, and JSON export.
- README says script drafts at the documented Day 7 milestone were deterministic templates, not yet LLM-generated; current live state may have changed and requires a fresh repository/app check.
- README explicitly lists TTS/audio, video assembly, YouTube API publishing, channel analytics, durable database storage, automated scheduling, and 24/7 reliability as not included or not verified at the time of that document.
- README reports Day 7 CI: 75 tests passed; this is a statement in the README, not a newly run test in this audit.

## Recommended priority for Planet Today
1. **GitHub** — repository inspection, issue/PR review, and controlled code changes.
2. **Browser Use** — finish public app inspection; authenticated access must be tested separately and must not use credentials pasted into chat.
3. **Firecrawl** — research and source discovery, with citations and source-quality checks.
4. **ElevenLabs / Descript** — evaluate bilingual voice and post-production only after account access and free-tier limits are checked.
5. **Canva / Figma** — graphics and interface work.
6. **Notion / Todoist** — durable documentation and task tracking if workspaces are connected.
7. **Runway** — optional video generation; check costs before use.

## Operating constraints
- Free-first: do not purchase subscriptions or consume paid credits without explicit approval.
- Never publish to YouTube without explicit user approval after draft review.
- Never request or repeat passwords in chat. Use secure sign-in flows only.
- Treat “tool appears in catalog,” “plugin installed,” “account connected,” and “action successfully tested” as four different states.
- Do not claim authenticated dashboard access unless a real authenticated session has been verified.

## Outstanding items
- Browser Use public-page run above had not reached a terminal result at the time this report was saved.
- Confirm account-level access for Notion, Canva, Figma, Descript, ElevenLabs, Todoist, and Runway with safe read-only tests if/when needed.
- Check the current Planet Today app and repository state before making claims about current feature completion.
