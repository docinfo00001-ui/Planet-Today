# Day 14 — YouTube Channel Operations and Publishing

Implement channel identity checks, metadata preparation, upload queue, visibility controls, upload receipts, and post-upload verification.

Mandatory owner gate: no upload/publication unless the owner approves the exact final artifact. Approval is bound to SHA-256, reviewer, timestamp, and target channel; any edit invalidates it. Default visibility is private. Public release needs explicit approval of the exact package and visibility.

Acceptance: authenticated channel confirmed; final video/metadata/language/thumbnail/captions/provenance/QC reviewed; exact approval; explicit upload; record video ID; re-fetch and verify channel, visibility and processing state; retries cannot create duplicate public uploads.

Current implementation is a gate plus injected upload adapter. Real OAuth/upload/verification remain UNTESTED. No content has been uploaded.
