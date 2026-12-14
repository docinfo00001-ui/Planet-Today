# Day 12 — Quality Control

Status: IMPLEMENTATION STARTED — branch `day-12-quality-control`.

- Added a pre-publication structural QC function.
- Checks video file presence, language, script text, source IDs, caption-language match, and owner approval.
- Output remains NOT_PUBLISHED; this module does not call YouTube or upload anything.
- Added focused tests for owner gate, positive structural path, and caption mismatch.
- Not yet run in this branch; CI result required.
- Acoustic intelligibility, pronunciation, subtitle timing, visual inspection, ffprobe metadata, and factual semantic parity remain future QC integrations.
