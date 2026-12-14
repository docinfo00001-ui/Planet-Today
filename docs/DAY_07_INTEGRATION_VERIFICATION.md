# Day 7 Cross-Stage Integration Verification

## Scope
A deterministic integration acceptance test was added at `tests/test_bilingual_newsroom_integration.py`.

## Covered workflow
1. Register and human-review two RSS feeds.
2. Ingest the same event from two source records into the research subsystem.
3. Create a claim and attach evidence from both source records.
4. Record human evidence assessments and evaluate the claim using the existing two-source threshold.
5. Add explicitly reviewed English and Bangla localized content to the research brief.
6. Human-approve the research brief and explicitly select it editorially.
7. Generate both language script variants and verify source provenance, human-review status, and audit event.

## Verification boundary
This test uses controlled RSS fixtures and manually supplied evidence/localizations. It is an automated cross-module integration test, not proof that a real publisher feed, independent ownership, a live AI model, or a real newsroom operation has been verified.
