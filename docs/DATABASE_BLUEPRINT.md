# Database Blueprint

## Purpose
Store operational records for stories, sources, claims, tasks, approvals, production assets, publishing events, and audit history.

## Proposed initial entities
- `stories`: story identity, title, summary, topic, status, timestamps
- `sources`: source identity, URL, publisher, publication time, retrieval time
- `claims`: claim text, story relationship, verification status
- `claim_evidence`: claim-to-source links and supporting/contradicting notes
- `tasks`: task type, owner/agent, status, priority, retry count, timestamps
- `approvals`: reviewer, decision, notes, timestamp
- `assets`: media path, asset type, license/attribution, checksum
- `videos`: production status, metadata, final asset reference
- `publishing_events`: channel, video ID, status, timestamp
- `audit_events`: actor, action, target, result, timestamp

## Data integrity requirements
- Preserve source URLs and retrieval timestamps.
- Never represent an unverified claim as verified.
- Keep approval records immutable or append-only where practical.
- Track asset licensing and attribution.
- Use stable identifiers and foreign-key relationships.
- Back up the database and test restoration before production use.

## Status
Blueprint only. No production database has been provisioned or tested yet.
