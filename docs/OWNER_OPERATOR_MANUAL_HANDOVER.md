# Planet Today — Owner/Operator Manual Handover

This checklist contains only actions that require the owner's Google/YouTube identity, human editorial judgment, or a real infrastructure account. Engineering code, tests and deployment configuration are maintained separately in the release candidate.

## Before the first real newsroom run

- [ ] Review and merge the consolidated release candidate PR #23 only after its latest CI checks pass.
- [ ] Provision the chosen always-on Linux host and Docker Engine/Compose.
- [ ] Configure a strong `PLANET_TODAY_ACCESS_PASSWORD` and `PLANET_TODAY_LLM_API_KEY` in the host secret store. Never put secrets in Git or chat.
- [ ] Configure DNS and TLS through a maintained host reverse proxy. Keep the app bound to `127.0.0.1:8501`; do not expose Streamlit directly to the internet.
- [ ] Configure encrypted off-host backup storage and monitoring/alert destinations.
- [ ] Start the stack with `docker compose up -d --build`; verify `newsroom`, `runtime-worker`, and `backup` are healthy/running. Review worker and backup logs.
- [ ] Add only trusted publisher HTTPS RSS URLs. Manually review each publisher/feed and enable it. The worker then collects reviewed feeds every 15 minutes; all resulting briefs stay in `REVIEW_REQUIRED`. After you approve a brief and select a story, the worker automatically generates English/Bangla drafts when the LLM key is configured.

## Real TTS and bilingual production

- [ ] Provision/authorize a dedicated Linux runtime host for the official Maya 2 Native `maya3` engine. Upstream documents Python 3.10–3.12, a CUDA 12.8-compatible NVIDIA driver, a 9.2 GB single-seat loading peak plus approximately 0.5 GB CUDA context; require at least 10 GB VRAM and prefer 12 GB or more. Repository-side integration is now implemented in `Dockerfile.voice` and the Compose `runtime-worker` GPU reservation; the actual host is still not provisioned or live-verified. The earlier note below saying a separate GPU runtime was not connected is superseded by the 2026-12-20 voice runtime update.
- [ ] Install the official engine in a dedicated compatible environment (keep its CUDA/PyTorch stack isolated from the lightweight newsroom image):
  ```bash
  git clone https://github.com/MayaResearch/maya2-native maya3
  cd maya3
  python -m venv .venv
  source .venv/bin/activate
  pip install -e ".[server]" --extra-index-url https://download.pytorch.org/whl/cu128
  ```
  The model weights, Mimi codec and speaker encoder download on first model load. Confirm disk/network capacity before starting inference. Official reference: https://github.com/MayaResearch/maya2-native.
- [ ] Run the lightweight dependency check from the repository root: `python scripts/verify_maya_runtime.py`. It checks the `maya3` and PyTorch imports without downloading/loading the model; CUDA availability is reported separately.
- [ ] After confirming an appropriate GPU/runtime and accepting the model download, run `python scripts/verify_maya_runtime.py --run-inference`. This explicitly loads Maya 2 Native and generates short disposable English/Bangla WAV samples under `/tmp/planet-today-maya-preflight`; listen to both and inspect the JSON report.
- [ ] Verify the runtime can import `Maya3TTS` and load `maya-research/maya2-native` inside the production app runtime/container.
- [ ] Review each story's source evidence and approve/reject the research brief. In the Day 6 Claim Evidence Review panel, record every material claim, attach exact excerpts from sources belonging to that story, assess each excerpt, and evaluate the claim. Each claim needs two distinct supporting publishers and no contradiction; independently verify publisher ownership and factual meaning. If a claim is non-material or invalid, withdraw it with a recorded reason; it remains in the audit trail and is excluded from the draft prompt. Only then can the story be selected.
- [ ] Review the automatically generated English/Bangla script draft, complete the bilingual canonical fact ledger and exact-excerpt parity review, then approve/reject the script. On approval, the app automatically starts the review-only production preview.
- [ ] If preview generation was blocked because Maya was unavailable, install/configure the compatible runtime and use the production-preview retry action. Listen to the complete English and Bangla audio; verify pronunciation, names, numbers, dates and meaning.
- [ ] Review all visuals and rights/attribution. Inspect subtitles against the actual audio; current timing is proportional estimation, not forced alignment.
- [ ] Inspect the generated `<draft-id>-review-manifest.json`; verify the English/Bangla artifact paths, sizes and SHA-256 hashes match the actual files. This is an integrity inventory only, not an approval.
- [ ] Watch both final MP4s end-to-end and approve the exact final media package.

## YouTube account and analytics

- [ ] Create a Google OAuth client and store its client-secrets file securely on the host.
- [ ] Set `YOUTUBE_CLIENT_SECRETS_FILE` and a private `YOUTUBE_TOKEN_FILE` path on the persistent data volume.
- [ ] Complete OAuth consent personally. Default configured scopes are read-only YouTube Data + Analytics; verify the returned channel identity is the intended Planet Today channel.
- [ ] Run a read-only Analytics smoke test and inspect monetization eligibility/policy status in YouTube Studio. Do not treat API metrics as proof of eligibility.
- [ ] After the exact final video+metadata package is ready, separately authorize the upload scope/consent and approve its package fingerprint. The API upload adapter is implemented but not yet exposed in the app UI; perform the initial private upload manually in YouTube Studio, then verify channel, privacy, processing and playback there.

## Controlled public launch

- [ ] Verify persistent backup/restore, monitoring alerts, restart/recovery and rollback on the real host.
- [ ] Confirm every evidence item in Day 18's launch gate is backed by an inspectable record.
- [ ] Approve the exact final artifact SHA256 and metadata package.
- [ ] Give a separate explicit public-release approval. Private upload approval is not public publication approval.

## What the owner does NOT need to do

- Do not edit code, run tests manually, create the scheduled worker, configure retry logic, validate Compose manifests, or prepare the handover report; those are engineering responsibilities in PR #23.
- Do not approve any generated story automatically. Source collection and AI output remain drafts until reviewed.


## Latest engineering verification and operator notes — 2026-12-15

- Latest verified release-candidate head: `1b7b89dd87b32b250575c655fadafe477be2518f`; PR #23 test run `49556604072` and parallel audit run `49556604478` both PASS.
- The latest CI run includes full regression tests, Docker production image build, Streamlit startup smoke test, Compose/deployment security validation, reliability and dependency/security audits, Python compilation, and the Groq access preflight (no inference).
- Maya preflight commands are now available: `python scripts/verify_maya_runtime.py` for dependency checks without model loading, and `python scripts/verify_maya_runtime.py --run-inference` for explicit GPU inference after the compatible runtime is provisioned. The inference command has NOT yet been verified on a live GPU runtime.
- The app's completed `REVIEW_REQUIRED` outcome no longer presents a redundant retry action. Retry remains available for blocked outcomes. Existing review manifest, bilingual MP4/SRT and WAV artifacts can be downloaded from the production UI when they exist.
- The current Maya adapter is in-process. A separate GPU host is not connected; do not assume installing Maya on an unrelated machine enables the app.
- No owner action is needed to repeat repository tests. Owner-only gates remain OAuth consent/channel verification, human editorial and bilingual media/rights review, host provisioning, real restore/monitoring/rollback drills, and exact-package approval. No upload or publication is authorized by this documentation update.


## Superseding engineering verification — 2026-12-15 (commit 4737d4d5)

- Latest PR #23 candidate head: `4737d4d5c4c40a9c53158747d0f14d3dd1836376`.
- Python Tests run `49559029698` PASS: full tests, FFmpeg/ffprobe media checks, Compose/deployment validation, Docker build, Streamlit smoke test, and Groq access preflight without inference.
- Parallel Audit Team run `49559029709` PASS: reliability, dependency/security, deployment, code quality and audit-summary jobs.
- Audio metadata now records the exact approved script SHA-256, draft ID, editorial decision ID, source IDs and generated WAV SHA-256. Visual title/fact SVG assets now carry SHA-256 provenance; regression tests verify the hashes against the generated files.
- These automated improvements do not remove the owner-only actions above. In particular, do not treat the Maya adapter or CI media tests as proof of live GPU inference, human listening review, subtitle alignment, rights clearance, OAuth consent, production hosting or publication approval.
- PR #23 remains Draft/Open/unmerged. No upload or publication is authorized by this update.


## Superseding engineering verification — 2026-12-15 (exact current PR head)

- Exact PR #23 head: `424db50635a845675653f40f7b5cf3c95a2b9c2e`.
- Python Tests run `49560278352`: PASS; full tests, deployment manifest validation, production Docker image build, Streamlit startup smoke test, and Groq access preflight without inference all completed successfully.
- Parallel Audit Team run `49560287269`: PASS; reliability, security/dependency, deployment, code-quality, and audit-summary jobs all completed successfully.
- Machine-readable audit artifact ID: `16891455230`; SHA-256: `9db60a650f67c1904f2c4a73360b7d1c6e8bb846ed473b2fd6bd41b7d2c355f5`.
- No owner action is needed to repeat repository tests. The actual owner-only actions remain those listed above: host provisioning and secrets, Google OAuth consent/channel identity, real human editorial/rights/voice/subtitle/media review, operational restore/monitoring/rollback drills, exact-package approval, and a separate public-release approval.
- PR #23 remains Draft/Open/unmerged. No deployment, OAuth consent, upload, or publication was performed by this verification update.


## Supervisor restart reliability — verified engineering fix

- The Supervisor now reloads persisted agent definitions from the SQLite database when it starts, so registered agents remain assignable after a process restart.
- Regression evidence: the restart test was first observed failing on test-only commit `068025128c367f64069d0cc7b001dceb6f138ca3` (188 passed, 1 failed), then passed after fix commit `7e9ba791a7bd071d5192f3185e7e349e0bf617a1`.
- Verified CI: Python Tests run `49584849624` (189 passed; Docker build and Streamlit startup smoke passed) and Parallel Audit Team run `49584849620` (all five audit jobs passed).
- No manual owner action is required for this code correction. Full live-host restart/recovery drills remain part of the infrastructure acceptance checklist above.


## Superseding exact-head verification — 2026-12-16

- Current PR #23 head: `a14eaddf414ed21baa52fa7a998d5cd27ff3effb`.
- Python Tests run `49631413061` (#454): SUCCESS, including full automated tests, Groq credential/model-access preflight without inference, Docker/Compose validation and build, and Streamlit startup/health smoke test.
- Parallel Audit Team run `49631413014` (#196): SUCCESS across Reliability, Security/Dependency, Deployment, Code Quality and Audit Evidence Summary.
- PR #23 remains OPEN/DRAFT/UNMERGED. No production deployment, OAuth consent, YouTube upload or publication has occurred.
- These checks do not prove live Maya inference, human bilingual audio/media/rights acceptance, real-host operations, off-site restore/alerts/rollback, OAuth/channel identity, Analytics or launch approval.
- The final production audit records additional newsroom task handlers, centralized scheduling/monitoring and live restart/retry validation as outstanding engineering/operational acceptance. Do not treat Gate 1 as closed yet.


## Superseding bilingual voice runtime update — 2026-12-20

The earlier note above saying a separate GPU machine/service was not connected is superseded by the current voice-engineering branch. The repository now defines a dedicated CUDA runtime image for the durable runtime-worker, reserves an NVIDIA GPU in Compose, persists the Hugging Face model cache, and connects the in-process Maya adapter to the existing bilingual production-preview path.

- The newsroom UI stays CPU-only. The runtime-worker uses Dockerfile.voice and the pinned open-source Maya 2 Native engine. It requires a Linux host with NVIDIA Container Toolkit, a CUDA 12.8-compatible driver and at least 10 GiB VRAM; 12 GiB or more is recommended because the upstream single-seat model loading peak is about 9.2 GiB plus approximately 0.5 GiB CUDA context.
- The first actual inference downloads the model and supporting weights into the persistent voice_model_cache volume. The model is not downloaded during the normal CPU image build. No paid hosted API or eSpeak fallback is used.
- Defaults are Siddhant for English and Jahnavi for Bangla. They are provisional and must not be described as final accent-approved voices. Override them through PLANET_TODAY_TTS_VOICE_EN and PLANET_TODAY_TTS_VOICE_BN in the host environment.
- After the host and repository branch are approved/deployed, run:
  ~~~bash
  docker compose config --quiet
  docker compose up -d --build
  docker compose exec runtime-worker python scripts/verify_maya_runtime.py
  ~~~
- Only after confirming the compatible GPU and accepting the model download, explicitly run:
  ~~~bash
  docker compose exec runtime-worker python scripts/verify_maya_runtime.py --run-inference
  docker compose exec runtime-worker python scripts/generate_maya_voice_auditions.py --output-dir /data/outputs/voice-auditions
  docker compose cp runtime-worker:/data/outputs/voice-auditions/planet-today-voice-auditions.zip ./planet-today-voice-auditions.zip
  ~~~
- The audition bundle contains six shortlisted voices in each language (12 WAV files) and a hash-bound manifest. Listen to every sample. Confirm standard Bangladeshi TV-news pronunciation and Modern RP/BBC-style British English separately; the upstream training-language roster does not guarantee either accent.
- After choosing each language's voice, generate a real approved newsroom script pair and listen to the complete audio. Check pronunciation, names, places, dates, numbers, technical terms, pacing, intonation, exact script fidelity and English/Bangla semantic parity. Reject and regenerate any failed sample.
- The adapter now rejects empty, silent, too-short, non-finite, non-mono, non-24 kHz or out-of-range audio; it writes WAV files atomically and records script/audio SHA-256 plus duration/RMS/peak measurements. These are technical checks, not a substitute for listening.
- Current branch verification still needs exact-head CI, CUDA image build on the target host, live inference and owner listening approval. No audio is uploaded or published by these commands. Final video and public release still require separate explicit approval.

Full technical instructions and current evidence boundaries are in docs/VOICE_OPERATIONS.md.

## Voice audition UI and owner review — 2026-12-20

The private newsroom includes a **5 · Voice lab** tab. Once the approved GPU worker is online, the owner can queue the 12-sample audition pack from an Android browser, listen to each WAV in the app, and download the ZIP. This avoids requiring command-line access on the owner's phone. Before the persistent host is ready, a temporary Free-only audition is also available through [the Colab voice-audition notebook](https://colab.research.google.com/github/docinfo00001-ui/Planet-Today/blob/feat/p2-voice-pipeline-completion/notebooks/Planet_Today_Free_Voice_Audition_Colab.ipynb); it must stop if no free GPU with at least 10 GiB is offered and must never upgrade to paid compute.

The UI action queues a durable task; the dedicated GPU worker generates the samples and stores them on the shared persistent data volume. The app serves only files under the voice-audition directory. The task never changes the final production voice profile and never publishes. After listening, the owner tells MAC which English and Bangla voice IDs to configure; the exact production voice choice remains a separate owner acceptance.


## Preserve prior voice-direction approval — 2026-12-20

The owner marked the overall Planet Today voice direction APPROVED/PASSED on 2026-12-14. The examples previously shown were published Maya 2 Native reference samples: Siddhant (English) and Jahnavi (Bangla), not Planet Today-generated production audio. Preserve that direction and keep those two as starting defaults; do not ask the owner to re-approve the general direction. The specific production voice IDs and generated audio artifact were not explicitly approved as final, so actual Planet Today inference must still be listened to for Bangladeshi pronunciation, British-English accent, naturalness, script fidelity and complete audio quality.
