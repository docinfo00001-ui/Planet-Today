# Planet Today — Bilingual Voice Operations

Status: dual CPU/GPU voice engineering is implemented in the PR branch; exact-head CI, real model inference, subtitle synchronization and human voice acceptance remain pending. For the current Auto/GPU-only/CPU-only runtime contract and default CPU worker, see [VOICE_CPU_GPU_RUNTIME.md](VOICE_CPU_GPU_RUNTIME.md). This document retains the Maya-specific GPU setup and owner audition procedure.

## Approved project voice standard

- Bangla narration: clear standard Bangladeshi TV-news pronunciation; not West Bengal Bengali.
- English narration: clear, natural Modern RP / BBC-style British English; internationally intelligible and not exaggerated.
- Voice delivery must preserve the exact editorially approved script. Check names, places, titles, numbers, dates, technical terms, pacing, intonation and omissions.
- eSpeak is prohibited because it was rejected as robotic and unclear.
- Paid hosted TTS, paid API calls and credit-based voice services are prohibited. The project uses a self-hosted/open-weight model only.
- No generated audio or video may be published without the owner's explicit approval of the exact final media package.

## Provider and license findings

The current self-hosted candidate is **Maya 2 Native** (model ID: maya-research/maya2-native). Its official model card lists Bengali (bn) and English (en), 20 synthetic voices, 24 kHz mono audio, and text normalization. Ten named voices are listed as having at least one hour of training in both Bengali and English: Ahana, Vaidehi, Malini, Charvi, Jahnavi, Anirban, Nakul, Vasant, Siddhant and Satvik.

The upstream engine is distributed as the Python package maya3 and class Maya3TTS; the repository name remains maya2-native. The voice worker pins upstream engine commit c6b376868e268551d065c4206193e96257bef4a1 and checkpoint revision 76aedafc325fb72413569a0e15121d58ea2ac312 (the model publisher's reviewed checkpoint revision) to avoid unbounded main-branch changes. The upstream model and inference code are Apache-2.0; preserve component notices and attribution, including the Kyutai Mimi CC-BY-4.0 notice. See the [official engine](https://github.com/MayaResearch/maya2-native), [model card](https://huggingface.co/maya-research/maya2-native) and upstream [license notes](https://huggingface.co/maya-research/maya2-native/blob/main/README.md).

**Important:** Bengali training does not prove Bangladesh-standard dialect. English training does not prove Modern RP/BBC accent. The upstream voice roster describes personas, not regional-accent guarantees. These remain human listening acceptance criteria. Owner decision history: on 2026-12-14, the overall voice direction was marked APPROVED/PASSED. The reference examples shown before that decision were published Maya 2 Native samples: Siddhant (English) and Jahnavi (Bangla), not Planet Today-generated assets. Keep Siddhant and Jahnavi as the starting defaults and do not re-open the general voice-direction decision. The exact production voice IDs were not explicitly approved as final, and no Planet Today-generated audio artifact was approved; actual generated samples still require listening for accent, pronunciation and script fidelity.

## Runtime architecture

- The Streamlit newsroom remains in the lightweight CPU image.
- The default Compose runtime includes a CPU voice worker using local Bangladeshi Bangla VITS and Parler-TTS Tiny for English. It does not require an NVIDIA GPU; model weights are downloaded on first use and cached persistently. See [VOICE_CPU_GPU_RUNTIME.md](VOICE_CPU_GPU_RUNTIME.md) for its resource floor and behavior.
- The optional Maya/CUDA runtime-worker builds from Dockerfile.voice, a dedicated CUDA 12.8 image with the pinned Maya engine. Enable it with the `gpu` Compose profile on a compatible NVIDIA host.
- Auto routes to the optional GPU worker only while its heartbeat is healthy; otherwise it routes to the CPU worker. GPU-only and CPU-only modes remain explicit choices. The CPU path is a separate provider, not a silent eSpeak or hosted-service fallback.
- Compose reserves one NVIDIA GPU for this worker and mounts a persistent voice_model_cache volume at /model-cache; first inference downloads the model and supporting weights into that cache. The model weights are not baked into the image.
- Required runtime: Linux, Python 3.10–3.12, CUDA 12.8-compatible NVIDIA driver and at least 10 GiB GPU memory to accommodate the measured 9.2 GiB single-seat loading peak plus approximately 0.5 GiB CUDA context; 12 GiB or more is recommended for deployment headroom. The worker uses max_seats=1.
- If the host has no compatible NVIDIA GPU or Docker GPU support, the optional Maya/CUDA worker cannot run; the default CPU worker remains available subject to its documented RAM, disk and dependency requirements. Do not silently fall back to eSpeak, a paid hosted API, or an unreviewed provider.
- Environment overrides: PLANET_TODAY_TTS_VOICE_EN and PLANET_TODAY_TTS_VOICE_BN. Defaults are Siddhant and Jahnavi; both are in the upstream Bengali+English trained roster.

## Commands on the provisioned GPU host

Run from the repository root after configuring the required host secrets and NVIDIA Container Toolkit:

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose exec runtime-worker python scripts/verify_maya_runtime.py
~~~

The dependency preflight does not load model weights. Only after the host owner accepts the first model download and confirms GPU headroom, run the explicit inference check:

~~~bash
docker compose exec runtime-worker python scripts/verify_maya_runtime.py --run-inference
~~~

This creates one short English and one Bangla sample using the configured defaults. It is not a quality pass. Without `--run-inference`, exit code 0 means dependencies imported successfully; inspect the JSON `ready` field before treating the GPU as inference-ready (CPU-only CI intentionally reports `ready: false`). With `--run-inference`, a missing/undersized GPU or failed bilingual inference returns nonzero.

If the production GPU host is not yet provisioned, the owner can generate the same 12 audition samples in a temporary **Free-only** Colab session using [Planet_Today_Free_Voice_Audition_Colab.ipynb](https://colab.research.google.com/github/docinfo00001-ui/Planet-Today/blob/feat/p2-voice-pipeline-completion/notebooks/Planet_Today_Free_Voice_Audition_Colab.ipynb). Stop if Colab does not offer a free NVIDIA GPU with at least 10 GiB VRAM; do not upgrade or buy credits. This is only for audition/review, not 24/7 production. For an exact, editorially approved bilingual story script, the [free Colab production TTS notebook](https://colab.research.google.com/github/docinfo00001-ui/Planet-Today/blob/feat/p2-voice-pipeline-completion/notebooks/Planet_Today_Free_Bilingual_TTS_Colab.ipynb) also pins the same engine/checkpoint, verifies the exact script hashes, applies technical WAV checks, and returns review-only files. It does not publish.

To compare six trained voice candidates per language (12 clips total) on the persistent GPU host:

~~~bash
docker compose exec runtime-worker python scripts/generate_maya_voice_auditions.py --output-dir /data/outputs/voice-auditions
~~~

The command creates 12 WAV files, voice-audition-manifest.json, and planet-today-voice-auditions.zip. The manifest records exact script/audio hashes, selected voice IDs, duration and technical measurements. It marks both accents NOT_VERIFIED, sets AWAITING_OWNER_LISTENING_REVIEW, and never publishes.

## Automated technical audio gates

The adapter now:
- Requires an editorial-approved script and a supported language.
- Rejects unknown voices and voices not listed as trained for the selected language.
- Loads the Maya model once per worker process and reuses it for both language renders.
- Requires mono, finite numeric samples at 24 kHz, a minimum 0.25-second duration, non-silent signal, normalized amplitude within [-1, 1], and no more than 1% near-full-scale clipped samples.
- Writes WAV output atomically, removes stale/partial output on failure, and records script/audio SHA-256, duration, RMS and peak amplitude.
- Keeps AWAITING_OWNER_REVIEW, NOT_PUBLISHED, and human-review flags in the artifact metadata.

These are technical integrity checks only. They do not detect wrong pronunciation, unnatural prosody, accent mismatch, hallucinated words, script omissions, semantic parity, clipping perceived by a listener, or broadcast suitability.

## Owner listening acceptance

Listen to every candidate from beginning to end, separately for each language. Record the selected voice IDs and reviewer/date in the project evidence log. Reject and regenerate any voice that fails:

1. Standard Bangladeshi pronunciation in Bangla; no West Bengal accent.
2. Natural Modern RP/BBC-style British English; no exaggerated or strongly non-British accent.
3. Correct pronunciation of Dhaka, Chattogram, Cox's Bazar, personal/place names, titles, numbers, dates and technical terms.
4. Clear intelligibility, natural pacing, appropriate pauses, intonation and newsroom authority.
5. Exact fidelity to the approved script: no additions, omissions or altered numbers/names.
6. No robotic, metallic, distorted, clipped, silent or cut-off audio.

After voice selection, generate a real approved story pair and listen to the complete narration. Only then can the voice provider/profile be marked accepted for production. Caption timing is currently proportional estimation; verify subtitles against actual audio until forced alignment is implemented and validated.

## Status boundaries

- Implemented in code: Auto/GPU-only/CPU-only routing, default CPU worker with Bangladeshi Bangla VITS and Parler-TTS Tiny, optional pinned Maya/CUDA worker, validated bilingual voice catalog, technical waveform checks, persistent model cache, runtime preflight and owner audition tooling.
- Automated verification: covered by unit/integration tests and the deployment validator; exact-head CI result must be checked before merging.
- Not yet verified: exact-head CPU/CUDA container build and smoke tests, actual target-host CPU/GPU resource readiness, first model download/load, real bilingual inference on either provider, human accent/pronunciation/listening acceptance, forced subtitle alignment, and final video listening/QC.
- Owner-only: provision/authorize the real GPU host and approve the final English/Bangla voice choices after listening. No paid compute or service is authorized.


## Android-friendly owner review through the newsroom UI

The private newsroom now includes a **5 · Voice lab** tab. The runtime-worker stays idle (without claiming queue tasks) unless Maya, PyTorch, CUDA 12.8, soundfile, FFmpeg and at least 10 GiB VRAM are available. It rechecks GPU readiness in its own process every 15 seconds and publishes a fresh shared heartbeat during long-running TTS tasks. The Docker healthcheck reads that heartbeat instead of starting a second CUDA context, avoiding extra VRAM pressure; the UI keeps the audition button disabled until the verified heartbeat is current. After the NVIDIA runtime-worker is online:

1. Open the private Planet Today newsroom and unlock it with the configured access password.
2. Open **5 · Voice lab** and press **Generate 12 voice audition samples**. This queues one idempotent task for the GPU worker; the Streamlit CPU container does not load the model.
3. Refresh the task status until the worker reports 12 samples ready.
4. Listen to every English and Bangla WAV directly in the browser and download the ZIP if needed.
5. Tell MAC the chosen English and Bangla voice IDs after listening. The production defaults are not changed automatically by the audition task.

The task stores only review metadata and file paths in the queue result. Audio files and the ZIP are kept on the shared persistent /data volume, and the UI only serves files under the voice-audition output directory. The task is review-only and always reports NOT_PUBLISHED.
