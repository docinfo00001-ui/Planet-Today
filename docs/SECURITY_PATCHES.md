# Security patch register

## CVE-2026-137940 — Pillow ImageMath integer overflow

**Status:** Mitigated in the application dependency set; upstream PyPI release tracking remains open.

- Advisory: https://github.com/advisories/GHSA-rr9w-vmjp-9cg9
- Vulnerable range in the advisory: Pillow <= 13.0.0.
- Upstream signed fix commit: https://github.com/python-pillow/Pillow/commit/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08
- Pinned dependency: the exact upstream commit SHA is installed from Git in `requirements.txt`.
- The upstream source identifies itself as `13.1.0.dev0`; do not relabel it as an official PyPI release.
- Docker installs compiler and JPEG/zlib headers to build the pinned upstream source reproducibly.
- `tests/test_pillow_cve_2026_137940.py` exercises both integer division and modulo for INT32_MIN and -1, the exact overflow edge case described by the advisory.
- CI runs pip-audit against runtime and development requirements and runs the regression tests. No vulnerability suppression is configured.

### Residual limitations

This is a source-pinned upstream fix, not a published PyPI release. Keep monitoring the upstream advisory and replace the Git pin with an official patched release only after verifying that release contains the same fix and the regression tests pass. Rebuild all deployed images after dependency changes. The fix is not considered production-verified until the exact-head CI, dependency audit, Docker image build and regression tests all pass.
