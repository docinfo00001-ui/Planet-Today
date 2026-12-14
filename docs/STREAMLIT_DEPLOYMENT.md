# Planet Today — Free Private-Beta Deployment

## Product scope
The Streamlit dashboard provides a private bilingual newsroom workflow:
- Register and human-review RSS sources.
- Fetch reviewed HTTPS feeds using the repository's bounded, pinned-IP connector.
- Build source-traceable research briefs.
- Run the configured Groq model for structured AI analysis.
- Generate English and Bangla script drafts with source-ID validation.
- Record human approval/rejection and download a JSON script package.

The app does **not** generate voice/audio/video, upload to YouTube, auto-publish, or guarantee 24/7 operation. AI analysis and scripts remain drafts; human approval is mandatory.

## Free hosting
Deploy the private GitHub repository using Streamlit Community Cloud:
1. Sign in to Streamlit Community Cloud with the GitHub account that can access this repository.
2. Choose **Create app** and select repository `docinfo00001-ui/Planet-Today`, branch `release/newsroom-mvp-live` (or `main` after the release PR is merged), and main file path `app.py`.
3. In the app's **Advanced settings / Secrets**, add the following TOML values. Use a newly chosen private password; do not paste credentials into chat or commit them:
   ```toml
   PLANET_TODAY_ACCESS_PASSWORD = "choose-a-strong-private-password"
   PLANET_TODAY_LLM_API_KEY = "your-existing-Groq-key"
   ```
4. Deploy and open the generated `streamlit.app` URL. Keep the app private by protecting it with the access password and do not share the password.
5. Confirm the title, unlock screen, RSS registration, live feed collection, AI analysis, bilingual draft generation, and draft download.

## Storage and operations warning
Streamlit Community Cloud free app storage is not a durable database. This MVP uses SQLite in the app workspace. Data can be lost when the app is rebuilt, moved, or its runtime is recycled. Do not treat this as a durable newsroom archive. Export important draft JSON files and plan a persistent database before real newsroom operations.

## Secrets and safety
- The GitHub Actions secret does not automatically transfer to Streamlit Community Cloud. Add the Groq key separately in Streamlit app secrets.
- Never add API keys or access passwords to GitHub files, screenshots, or chat.
- Keep the access password private. The app is not a multi-user identity system.
- The dashboard does not contain a public-publishing action.
- Feed registration alone does not approve a source; a human must explicitly review it.
