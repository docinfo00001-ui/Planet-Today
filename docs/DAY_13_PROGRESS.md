# Day 13 — YouTube API Foundation

Status: IMPLEMENTATION STARTED — branch `day-13-youtube-api-foundation`.

- Added safe configuration loading for local OAuth credential file paths.
- Defaults to the YouTube read-only scope.
- Upload/publishing is explicitly disabled and no upload method exists.
- Added tests for required configuration, read-only scope, and blocked upload.
- Not yet run in this branch; CI result required.
- OAuth consent, token refresh, authenticated read-only channel verification, quota checks, and external API integration remain unverified.
- Do not request broad write scopes or publish without separate explicit authorization.
