# Planet Today — Owner Review Checkpoint
Date: 2026-12-17
Repository: docinfo00001-ui/Planet-Today
Branch: release/newsroom-mvp-live

## Verified in the user's live Streamlit session
- Streamlit app opened successfully after the user entered the access password.
- Main page displayed: "Planet Today — Bilingual AI Newsroom — Private Beta".
- App notice states AI outputs are drafts, human editorial approval is mandatory, and this beta does not create videos or publish to YouTube.
- Sources / Research desk / Script review sections are visible.
- User registered a BBC News RSS source.
- User then used the "Mark Registered & Enable" control and the app showed the reviewed source as Active.
- The app's "Collect live news from reviewed feeds" action was run once.

## Current source state reported by the user
Two BBC News entries are visible:
1. UNREVIEWED · Active: Yes — URL shown as https://feeds.bbci.co.uk/news/world/rss.xml
2. REVIEWED · Active: Yes — URL shown with extra Bengali text appended: "এগুলো বসা"

## Observed collection failure
Latest collection run returned:
- publisher: BBC News
- status: FAILED
- error: InvalidURL: URL can't contain control characters. '/news/world/rss.xml এগুলো বসা' (found at least ' ')

Diagnosis: the reviewed record's feed URL contains unintended trailing text/whitespace. Do not run collection again until the malformed record is corrected or removed and the clean feed URL is verified.

## Exact resume point / next action
1. In the Sources area, inspect whether the malformed reviewed BBC entry has Edit or Delete controls.
2. Correct/remove only the malformed duplicate; retain one clean BBC News entry with URL exactly:
   https://feeds.bbci.co.uk/news/world/rss.xml
3. Confirm the surviving entry is REVIEWED and Active.
4. Run "Collect live news from reviewed feeds" once and inspect the result.
5. If collection succeeds, continue to Research desk, then Script review.

## Safeguards / scope
- This is a private-beta owner review, not a production-ready 24/7 newsroom.
- Do not publish to YouTube. No video generation or publishing is present in this beta.
- Do not enter or store passwords, API keys, or other secrets in this checkpoint.
- Keep human editorial approval mandatory.
- No paid upgrades or purchases without explicit user approval.
- PR #26 remains Open/Draft/Unmerged per prior checkpoint; do not merge without separate explicit approval.
