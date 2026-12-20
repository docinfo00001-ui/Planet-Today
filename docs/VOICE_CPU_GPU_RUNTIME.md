# Planet Today voice execution: Auto, GPU and CPU

## Runtime choices

The Production Studio exposes three execution modes:

- **Auto**: route to the GPU worker only when its live heartbeat is healthy; otherwise route to the CPU worker.
- **GPU only**: queue only to the Maya/CUDA worker. It remains pending if that optional worker is not online.
- **CPU only**: queue only to the CPU worker. No CUDA device or paid TTS API is used.

The newsroom stages after audio generation are unchanged: bilingual parity checks, graphics, captions, MP4 assembly, technical QC and owner review. No provider can publish to YouTube.

## Default free CPU worker

A normal `docker compose up -d` starts the CPU worker. It uses:

- Bangla: `EMTIAZZ/bangladeshi-bangla-tts-vits` (Apache-2.0 model card; one Bangladeshi Bangla female voice; 22.05 kHz).
- English: `parler-tts/parler-tts-tiny-v1` (Apache-2.0 model card; 0.3B parameters / about 1.27 GB weights; British-English broadcast style is requested through the speaker description, but must be verified by listening).
- Coqui TTS runtime library (MPL-2.0), PyTorch CPU, and Parler-TTS inference library.

The providers are local neural TTS models. eSpeak is not used as a voice generator. Model weights download on first use and are cached in the persistent `voice_model_cache` volume. The first CPU render can therefore take longer than later renders.

## CPU resource floor

The CPU worker readiness check requires:

- At least 8 GiB effective RAM.
- At least 5 GiB free disk space for model cache and temporary files.
- CPU PyTorch, Coqui TTS Bangla extras, Parler-TTS, Transformers, Hugging Face Hub, soundfile and FFmpeg.

Parler-TTS Tiny is smaller than the Mini checkpoint but still requires meaningful CPU RAM and disk. CPU narration can be substantially slower than real time; use short audition clips first and monitor memory and task duration. A runtime health PASS means dependencies/resources are present, not that the models have generated acceptable newsroom audio.

## Optional GPU worker

The existing Maya/CUDA worker remains available under the `gpu` Compose profile. On a host with a compatible NVIDIA driver, CUDA 12.8 and at least 10 GiB VRAM (12 GiB recommended), start it with:

```bash
docker compose --profile gpu up -d
```

The GPU service is optional so a CPU-only host can start the newsroom normally. When the GPU worker is healthy, Auto routes new production tasks to it; otherwise Auto routes to CPU.

## Acceptance gates

Before any production use, generate real English and Bangla clips and verify:

1. Pronunciation, Bangladeshi Bangla naturalness and English accent against the intended newsroom style.
2. Script fidelity, completeness and correct names/numbers.
3. WAV integrity, bilingual parity, caption timing, MP4 playback and technical QC.
4. Human owner listening and approval of the exact media package.

CI can validate routing, imports, container builds and synthetic test fixtures. It cannot certify the sound quality of model output on the production host. No voice candidate is automatically approved and no YouTube upload is enabled.
