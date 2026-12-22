# Free/Open Voice Model Research — Planet Today

Last reviewed: 2026-12-20

## Selected engineering candidate: Maya 2 Native

- Official engine: https://github.com/MayaResearch/maya2-native
- Model card: https://huggingface.co/maya-research/maya2-native
- Model ID: maya-research/maya2-native
- Python package/class: maya3 / Maya3TTS
- Languages include Bengali (bn) and English (en).
- 20 built-in synthetic voices; ten named voices are listed as trained in both Bengali and English.
- 24 kHz mono output with text normalization for numbers, dates, currency and related forms.
- Model weights and inference engine are Apache-2.0; upstream components retain their own licenses, including Kyutai Mimi CC-BY-4.0. Preserve notices and attribution.
- Reference runtime: Linux, Python 3.10–3.12, NVIDIA GPU, CUDA 12.8-compatible driver, at least 10 GiB VRAM to accommodate the published 9.2 GiB single-seat loading peak plus approximately 0.5 GiB CUDA context; 12 GiB or more is recommended.

The Planet Today voice runtime pins upstream engine commit:
c6b376868e268551d065c4206193e96257bef4a1

It also pins the reviewed Hugging Face checkpoint revision:
76aedafc325fb72413569a0e15121d58ea2ac312

## Voice shortlist

The current audition set includes six voices trained in both languages:
- Siddhant — adult male, clear/professional
- Anirban — adult male, steady narrator
- Vasant — mature male, steady narrator
- Malini — mature female, steady narrator
- Vaidehi — adult female, calm/gentle
- Jahnavi — adult female, warm/friendly

Initial configured defaults are Siddhant (English) and Jahnavi (Bangla), matching the published Maya reference examples shown before the user's 2026-12-14 APPROVED/PASSED decision on overall voice direction. Those examples were not Planet Today-generated production audio, and the exact production voice IDs were not explicitly approved as final. Preserve the approved direction; only the actual generated audio's Bangladeshi Bangla pronunciation, Modern RP/BBC-style English, naturalness and script fidelity remain to be verified.

## Non-negotiable voice quality

- Bangla: standard Bangladeshi TV-news pronunciation, not West Bengal pronunciation.
- English: natural Modern RP/BBC-style British English, internationally intelligible.
- Verify names, places, titles, numbers, dates, technical terms, intelligibility, pacing, intonation, naturalness and exact script fidelity.
- eSpeak was rejected as robotic and unclear; it must not be used.
- No paid hosted TTS/API/credits. Self-hosted open-weight inference only.
- Human listening and exact final-media approval remain mandatory. No automatic publication.

## Implemented engineering

- Local Maya adapter is integrated into the bilingual production-preview pipeline.
- Explicit voice catalog validates that selected voices are trained in the requested language.
- Environment overrides: PLANET_TODAY_TTS_VOICE_EN and PLANET_TODAY_TTS_VOICE_BN.
- Adapter validates finite mono waveform, 24 kHz WAV, duration, non-silence and normalized amplitude; writes atomically and records script/audio hashes plus duration/RMS/peak metadata.
- Dedicated CUDA voice-worker Dockerfile and Compose GPU reservation are configured; model cache is persisted separately from the application image.
- Runtime preflight checks model dependencies, CUDA availability and GPU VRAM without downloading/loading weights by default.
- Voice audition script generates six candidate voices per language (12 WAV files), a hash-bound JSON manifest and a ZIP bundle for owner listening review.
- Tests cover voice catalog, profile overrides, audio integrity, audition artifact creation and GPU deployment invariants.

## Remaining verification (do not mark voice complete yet)

1. Build the dedicated CUDA voice image on the actual target host and confirm NVIDIA GPU reservation works.
2. Run dependency preflight inside the runtime-worker container.
3. Explicitly run Maya inference after accepting the initial free model download; confirm the persistent cache works after container restart.
4. Generate and listen to all 12 audition samples. Select or reject the English and Bangla voice independently.
5. Generate one real approved newsroom story in both languages; listen end-to-end and check script fidelity, names, numbers, pacing, naturalness and semantic parity.
6. Verify captions against actual audio. Current subtitle timing is proportional estimation; forced alignment is not yet implemented/verified.
7. Record the owner's voice selection and final audio approval in the project evidence log.

## Status

Engineering implementation: in progress / automated tests pending on the feature branch.
Live GPU inference: not run.
Bangladesh-standard Bangla accent: not verified.
Modern RP/BBC-style English accent: not verified.
Final voice selection: owner listening approval required.
Publication: NOT PUBLISHED.
