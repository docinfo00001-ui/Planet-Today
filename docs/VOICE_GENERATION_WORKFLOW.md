# Planet Today — Bilingual Voice Generation Workflow

Status: repository implementation integrated in PR #31; live GPU inference and owner listening acceptance are external gates.

## 1. Voice model and selected profile

Primary engine: Maya 2 Native (Python package: Maya3), self-hosted/open-weight. No hosted TTS API or paid inference service is used by this workflow.

The official Maya roster lists ten voices with at least one hour of training data in both Bengali and English. The default profile is **Siddhant for both languages** so the English and Bangla editions retain one named voice identity. The default is a technical starting point, not a claim that the voice already meets the requested broadcast accent or quality.

Alternative bilingual voices include Ahana, Vaidehi, Malini, Charvi, Jahnavi, Anirban, Nakul, Vasant and Satvik. The application validates names and the model's documented language-training metadata before starting production.

Environment overrides:
- `PLANET_TODAY_TTS_VOICE_EN=Siddhant`
- `PLANET_TODAY_TTS_VOICE_BN=Siddhant`

The validated resolver is `planet_today.voice_profiles.resolve_voice_map`. Explicit pipeline `voice_map` values take precedence over environment values.

## 2. Workflow

1. Research, source evidence and claim review complete.
2. Human editor approves the research brief and selects the story.
3. AI creates English and Bangla script drafts; they remain drafts.
4. Human editor reviews both scripts, checks semantic fact parity, and approves the exact script package for production.
5. The production pipeline resolves the voice pair and verifies both voice selections support the requested language.
6. Maya 2 Native loads once per process and generates English and Bangla 24 kHz mono WAV files.
7. The adapter rejects empty, non-finite, non-numeric, multi-channel, near-silent or clipping-range output; it writes PCM-16 WAV and returns signal metrics, script provenance and review-only status.
8. The production pipeline binds each WAV to the approved draft, exact script SHA-256, editorial decision and source IDs.
9. The video workflow creates bilingual title/fact visuals, proportional SRT captions, MP4 previews and technical QC reports.
10. A review manifest inventories media artifacts and hashes. Outputs remain `REVIEW_REQUIRED` / `NOT_PUBLISHED`.
11. Owner/editor listens to both full WAVs and both full MP4s, checks pronunciation, pacing, names, numbers, omissions, naturalness, script fidelity and subtitle synchronization. Rejected language audio is regenerated; the pair is not accepted partially.
12. Only a separate explicit owner approval can authorize any later YouTube upload. Public release needs its own approval.

## 3. Runtime requirements and free-first guard

Maya's upstream setup documents Linux, Python 3.10–3.12, CUDA 12.8 and an NVIDIA GPU with at least 8 GiB VRAM. The published single-seat memory table reports a peak around 9.2 GiB plus CUDA context, so the Planet Today preflight recommends at least 10 GiB for a safer attempt.

- Use only an explicitly free available Colab GPU runtime; availability and quotas are not guaranteed.
- Do not upgrade Colab, purchase credits, enable billing or use paid hosted TTS.
- CPU inference is not a supported fallback for this Maya engine. If CUDA is unavailable, the voice stage must remain blocked; it must not silently substitute a different voice engine or claim success.
- The model, Mimi codec and speaker encoder may download weights on first use. Plan for several GB of download and temporary runtime storage.
- The repository's ordinary CI uses deterministic fake TTS; it validates orchestration and file handling, not real voice quality or GPU compatibility.

## 4. Runtime preflight

Dependency-only check (does not load model weights):

```bash
python scripts/verify_maya_runtime.py
```

Generate short English and Bangla technical samples only when a compatible free CUDA runtime is available:

```bash
python scripts/verify_maya_runtime.py --run-inference --output-dir /tmp/planet-today-maya-preflight
```

The preflight reports Maya/PyTorch/CUDA availability, GPU identity/memory when available, selected voice map, model-load outcome and per-language WAV metadata. It does not perform human listening acceptance.

## 5. Colab notebook

In Production Studio, download **approved Maya TTS input JSON** for the selected approved draft, then open `notebooks/Planet_Today_Free_Bilingual_TTS_Colab.ipynb` and upload that JSON. The app-generated input contains the exact approved English/Bangla narration, SHA-256 fingerprints, voice selections, draft ID and approval traceability fields. The notebook:
- refuses to run without a free CUDA GPU;
- checks Python and GPU memory before model loading;
- validates editorial approval markers, both script hashes and bilingual-trained voice names;
- generates English and Bangla WAVs;
- writes a review manifest with audio hashes and durations;
- packages WAVs and manifest for private review only.\n\nUpload the downloaded ZIP in Production Studio under **Free Colab Maya voice handoff**. The app safely extracts only `manifest.json`, `en.wav` and `bn.wav`, rejects path traversal/oversized archives, and checks both exact script hashes, selected voice IDs, audio hashes, 24 kHz mono format, duration metadata, silence and clipping. The runtime worker rechecks the manifest and audio against the current approved script before it assembles the bilingual video. The imported bundle is stored in the persistent `/data/tts_imports` volume.

The approval marker and editor identifier in a JSON file are traceability fields, not cryptographic proof of who approved the script. The actual approval remains in Planet Today's review/audit workflow.

## 6. Acceptance checklist

- [ ] Real free-CUDA runtime preflight succeeds and records GPU/memory.
- [ ] Model weights load successfully without paid compute.
- [ ] English WAV generated and is playable end-to-end.
- [ ] Bangla WAV generated and is playable end-to-end.
- [ ] Both use the intended voice identity and the exact approved script hashes.
- [ ] Bangladesh-standard Bangla pronunciation is acceptable.
- [ ] Clear contemporary English broadcast pronunciation is acceptable.
- [ ] Names, places, dates, figures and acronyms are spoken correctly.
- [ ] No material omissions, additions or meaning changes.
- [ ] Both final MP4s play end-to-end and captions are synchronized.
- [ ] Reviewer, date, scores, defects and accept/reject decision are recorded.
- [ ] Rejected output is regenerated and re-reviewed.
- [ ] No upload or publication occurs without separate owner approval.

## 7. Known limitations

- A single voice being trained in both languages does not guarantee identical timbre, accent or pronunciation quality across languages.
- Maya's English training is not a guarantee of BBC/Modern RP accent; Bangla training is not a guarantee of Bangladesh broadcast pronunciation.
- The current caption timing is proportional/estimated, not forced-aligned to spoken phonemes. Human synchronization review remains mandatory.
- Model output can vary because generation is sampled.
- Voice cloning is not part of the default workflow. It may only be added with documented speaker consent and a separate security/privacy review.
