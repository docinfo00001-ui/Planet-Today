# Planet Today — Single Newsroom Workflow Integration

This branch integrates the existing Day 1–12 newsroom path into one review-gated operator workflow.

## Connected path
Reviewed RSS feed → source collection/research brief → human research approval → editorial selection → bilingual AI script draft → Day 8 fact-parity ledger and editor sign-off → script approval → Day 9 title cards → Day 10 Maya TTS → Day 11 MP4 assembly → Day 12 technical QC → owner review.

## Safety and status
- Every upstream approval remains mandatory; the workflow does not bypass or auto-approve any editor gate.
- Missing Maya runtime/voice output, CairoSVG, FFmpeg, or ffprobe returns a blocked state.
- QC PASS is not owner release approval.
- The output remains NOT_PUBLISHED. No upload or publish operation is present.
- Tests using fake TTS prove orchestration and gate behavior only; they do not prove real Maya voice quality or actual owner acceptance.

## Current known limits
- The current visual package is a traceable title card, not a complete multi-scene newsroom graphics package.
- This branch does not implement subtitle generation/synchronization or a licensed stock footage library.
- Maya 2 Native must be installed and run on a compatible GPU runtime; a reference voice sample is not proof of a generated narration.
- This integration does not deploy the Streamlit app or establish persistent hosting.
- Full end-to-end production readiness requires real bilingual audio, MP4 inspection, subtitle QC, a real story editorial sign-off, and a deployed persistent runtime.
