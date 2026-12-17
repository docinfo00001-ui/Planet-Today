# Day 13 — YouTube API Foundation

Establish least-privilege YouTube Data API v3 access: OAuth client configuration, user-consented credentials, scope validation, and safe client construction. Read-only scope is the default; upload scope is reserved for Day 14.

Never commit client secrets, refresh/access tokens, or environment files. No OAuth consent or live account action is performed automatically.

Acceptance: verify credentials and scopes, fetch authenticated channel identity, handle revoked consent/quota/API errors, and record evidence. Unit tests use fake credentials. Live OAuth/channel verification remains UNVERIFIED until owner consent and a real read-only check.
