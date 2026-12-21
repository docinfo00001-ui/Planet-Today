# Free/Open Voice Model Research — Planet Today

Date: 2026-12-14

## Primary candidate: Maya 2 Native
- Upstream: https://github.com/MayaResearch/maya2-native
- Model: https://huggingface.co/maya-research/maya2-native
- Advertised languages include Bengali (bn) and English (en).
- 20 built-in voices; 24 kHz mono output.
- Model and inference code are advertised as Apache-2.0; upstream component notices/licenses must also be retained.
- Runtime requirements reported by upstream: Linux, Python 3.10–3.12, CUDA 12.8, NVIDIA GPU with at least 8 GB VRAM; weights approximately 5 GB BF16.

## Important caveats
- Bengali language support does not prove Bangladesh-standard pronunciation.
- English support does not prove a Modern RP/BBC-style accent.
- The model's built-in voices may not match the requested accents. No accent is guaranteed without auditioning.
- Colab GPU availability and free quota are not guaranteed. Do not trigger paid compute or hosted APIs.
- A successful WAV file is not a quality pass.

## Test plan
1. Verify upstream repository, model card, component licenses, and runtime.
2. Run a short Bengali and English sample only in a free available runtime.
3. Bangla target: standard Bangladesh broadcast pronunciation, not West Bengal pronunciation.
4. English target: contemporary, clear British broadcast English; avoid exaggerated theatrical RP.
5. Human listening review must score intelligibility, pronunciation, naturalness, pace, names, and script fidelity.
6. Rejected samples must be remade; no publication without owner approval.

## Engineering decision and current status
- Maya 2 Native is the selected free-first self-hosted candidate for both English and Bangla. Its official roster documents ten named voices with training data in both languages.
- Planet Today defaults to `Siddhant` for both languages to preserve one named voice identity; `Jahnavi` is a female bilingual alternative. Voice choice is configurable through `PLANET_TODAY_TTS_VOICE_EN` and `PLANET_TODAY_TTS_VOICE_BN`.
- Repository voice-profile validation, pipeline integration, a free-GPU Colab notebook, runtime preflight, secure WAV-bundle import in Production Studio, and worker-side script/audio revalidation are implemented in PR #31.
- No real GPU inference or human listening acceptance has yet been evidenced. Do not treat the default voice or model-reported language support as an accent/quality pass.
- Maya requires Linux, Python 3.10–3.12, CUDA 12.8 and an NVIDIA GPU (upstream minimum 8 GiB; Planet Today recommends 10 GiB for a safer single-seat attempt). CPU inference is not supported by this engine.
