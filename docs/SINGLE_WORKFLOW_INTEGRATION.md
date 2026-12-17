# Planet Today — Single Newsroom Workflow Integration

This branch connects the existing Day 1–12 components into one review-gated operator workflow. The authoritative mapping to the unchanged master roadmap is in `docs/DAY_01_12_OFFICIAL_STAGE_MAP.md`.

## Connected path
Reviewed and permitted RSS feed → source collection/research brief → human research approval → claim/evidence review → editorial selection → bilingual AI-assisted script draft → canonical fact ledger and human parity attestation → script approval → attributed bilingual title + source-traced fact-scene graphics → Maya 2 Native narration → language-specific SRT captions with structural/timeline/text-parity QC → FFmpeg multi-scene slideshow MP4 assembly → ffprobe technical QC → human editorial and owner review.

## Runtime behavior
- The Streamlit Production Studio calls `run_approved_newsroom_workflow(...)`.
- The workflow fails closed when script approval, parity/provenance, real audio, media tools, or technical QC prerequisites are missing.
- It returns explicit blocked states rather than silently skipping failed stages.
- Successful synthetic CI media assembly ends in `REVIEW_REQUIRED`, not a release or publication state.
- The workflow records `NOT_PUBLISHED`; there is no public upload/publish action in this path.

## Verified by CI
- The integrated Python test suite runs on GitHub Actions.
- The integration test uses deterministic test TTS and real FFmpeg/ffprobe to create and inspect English and Bangla MP4 containers.
- This proves the orchestration and technical media path under test conditions. It does not prove production voice quality or real-news editorial correctness.

## Production acceptance still required
- Run Maya 2 Native inference in a compatible, authorized GPU runtime and listen-review both languages.
- Use a real, legally permitted news source and complete human claim/evidence and editorial review.
- Review visual assets and rights/provenance; current implementation creates title and fact-scene SVG cards; it does not yet include licensed editorial footage, photos, advanced animation, or data visualizations.
- Review caption text and synchronize timing against the actual audio; current SRT and scene timings are proportional estimates, not forced-aligned to speech; human audio/subtitle synchronization review is mandatory.
- Inspect both real-story MP4s end-to-end and record QC/editor/owner decisions.
- Verify persistent hosting, operational monitoring, storage and backup/restore separately before claiming 24/7 readiness.

## Approval and safety
- No missing stage may be bypassed or auto-approved.
- Technical QC PASS is not editorial approval.
- Owner approval applies to the exact final package and is separate from editorial approval.
- Nothing may be uploaded or published without the owner's explicit approval of the exact output.
