# Voice provider comparison — 2026-12-20

This is a license/fit screen, not a claim that any model has passed listening review.

| Candidate | Fit | License / runtime | Decision |
|---|---|---|---|
| Maya 2 Native | One model supports Bengali and English; 10 voices have training in both languages; 24 kHz mono. | Apache-2.0 model/engine with third-party component notices; engine source and checkpoint revisions pinned; CUDA 12.8, >=10 GiB VRAM based on the 9.2 GiB single-seat load peak plus CUDA context (12 GiB recommended). | Current integrated candidate; accent and naturalness must be listened to. |
| EMTIAZZ Bangladeshi Bangla VITS | Explicit Bangladeshi Bangla, single female speaker, CPU inference, 22.05 kHz output. | Apache-2.0 model card; ~998 MB weights; Coqui TTS 0.22.0 stack. | Potential Bangla fallback if Maya fails dialect review; no listening acceptance yet, and it requires a separate compatible runtime. |
| Kokoro-82M | English only, includes British English voices (e.g. bf_emma, bm_george); 24 kHz. | Apache-2.0 weights; small 82M model. Its standard G2P path depends on eSpeak NG for phonemization. | Not selected under the current no-eSpeak constraint; eSpeak is not the voice generator here, but its phonemizer dependency still conflicts with the current exclusion. |
| Orus TTS 1.0 Mini Beta | Technically the closest match: Bangla (Bangladesh) plus English US/UK, 171 voices, 24 kHz, CPU/GPU, very small. | Model card says private beta for internal evaluation and “not for redistribution”; license field is “other”. | Excluded from Planet Today production until the authors publish a clear production/redistribution license and grant the needed rights. |
| ehzawad IndicF5 Bangla | Explicit Bangladeshi Bengali single female voice. | Research-only non-commercial license; production/commercial use requires written permission. | Excluded from monetized newsroom production unless written commercial permission is obtained. |
| EMTIAZZ Bangladeshi XTTS v2 | Explicit Bangladeshi Bangla fine-tune with voice cloning. | Coqui Public Model License is non-commercial; requires reference audio and consent. | Excluded from commercial production. |

## Sources

- [Maya 2 Native model card and engine](https://huggingface.co/maya-research/maya2-native) and [GitHub](https://github.com/MayaResearch/maya2-native)
- [Bangladeshi Bangla VITS — Apache-2.0](https://huggingface.co/EMTIAZZ/bangladeshi-bangla-tts-vits)
- [Kokoro-82M — Apache-2.0](https://huggingface.co/hexgrad/Kokoro-82M)
- [Orus TTS Mini Beta — private beta / not for redistribution](https://huggingface.co/orus-research/Orus-TTS-1.0-Mini-Beta)
- [IndicF5 Bangla — research-only non-commercial](https://huggingface.co/ehzawad/indicf5-bangla-tts)
- [Bangladeshi Bangla XTTS v2 — Coqui Public Model License](https://huggingface.co/EMTIAZZ/bangladeshi-bangla-tts-xtts-v2)

## Decision rule

Do not replace the current provider just because a model card claims language support. First compare actual voice samples, license, production rights, pronunciation, script fidelity, latency, CPU/GPU requirements and reproducibility. Any candidate must pass owner listening review in full newsroom scripts. No unlicensed/private-beta/non-commercial weights may be used for Planet Today monetized content.
