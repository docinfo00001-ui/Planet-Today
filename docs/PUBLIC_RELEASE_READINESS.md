# Public Release Readiness — Planet Today

**Status: BLOCKED — keep the repository private.** This document records evidence and owner decisions; it is not authorization to merge or publish.
**Audit date:** 2026-12-16.
**Hardening branch:** `public-readiness/hardening`.
**Review PR:** [#24](https://github.com/docinfo00001-ui/Planet-Today/pull/24).

## Evidence collected

- Repository visibility is `private`; default branch is `main`.
- The current branch listing contains 25 branches, including the preserved baseline branch `backup/original-release-candidate-2026-12-16`. The earlier audit snapshot contained 18 open PRs; PR exposure must be rechecked immediately before any visibility change.
- Recursive filename/path checks on the 24 branches in the original audit snapshot found no tracked paths matching common local secret, token, database, key, log, backup, or media filename patterns; `.env.example` was the expected exception. This was filename-only evidence, not a full history scan.
- GitHub code search on the default branch returned no matches for the queried common token/private-key patterns. PR #23's 84-file diff was pattern-checked; no API/private-key format was detected. A credential-bearing URL match was an intentional negative test fixture using reserved `example.org`.
- **Full-history secret scanning remains incomplete.** The available GitHub connector can inspect repository files, search excerpts, commits, and PR diffs, but does not provide a complete local clone/object-history export for running a dedicated scanner across every commit, branch, and tag. No claim is made that historical secrets are absent. Before public release, run a dedicated scanner (for example, Gitleaks) against a complete mirror of all refs and review every finding.
- Historical commit metadata contains a personal email address. **Owner decision recorded 2026-12-16:** owner accepts leaving the historical email in existing commit metadata; do not rewrite old commit history. This is an explicit privacy-risk acceptance, not permission to publish. Future commits should use the account's generated GitHub noreply address.
- Added `SECURITY.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, Dependabot configuration, and additional secret/local-artifact exclusions in `.gitignore`.
- Reviewed all five workflow files on the hardening branch. Workflows declare read-only `contents: read` permissions; the secret-backed Groq authentication job is restricted to trusted `push` and manual `workflow_dispatch` events and has `permissions: {}`. Live API jobs are not triggered by pull-request events. The checkout/setup-python actions used in workflows have been pinned to reviewed commit SHAs where those actions are used.
- Suppressed raw upstream Groq HTTP error response bodies in the live smoke workflow to reduce accidental log disclosure.
- PR #24's current-head CI attempts failed. The Python test job and all four parallel-audit jobs concluded failure; Groq auth was skipped for the pull-request event. GitHub's job-step endpoint returned no step details, so the failure stage/root cause is not established and no tests can be counted as run or passed.
- The project documentation states that deployment and YouTube OAuth/channel verification are not live-verified and no video has been published.

## Remaining release gates

### 1. Full-history secret scan — BLOCKED

Run Gitleaks (or an equivalent dedicated scanner) on a complete mirror containing every branch and tag. If any real credential is found, revoke/rotate it immediately, remove it from active files and artifacts, coordinate history remediation where necessary, then rescan all refs. A deleted secret or `.gitignore` entry is not remediation for a secret already committed.

### 2. Historical email exposure — OWNER ACCEPTED

The owner has chosen to retain the historical commit metadata and accepts that the personal email may be visible if the repository becomes public. No history rewrite is planned. This decision does not authorize publication. Configure future commits to use GitHub's generated noreply address; do not guess the address.

### 3. Branch and PR exposure review — INCOMPLETE

Review all currently retained branches and open PRs, identify the canonical release line, and confirm unique work is preserved before closing or deleting anything. Do not delete branches or close PRs automatically.

### 4. License selection — OWNER DECISION REQUIRED

No `LICENSE` file exists and GitHub reports no repository license. Visibility does not grant reuse rights. The owner must select and approve a license before the project can be represented as open source. Do not add a license without that decision.

### 5. CI verification — BLOCKED

Restore CI and obtain successful test, dependency-audit, deployment-config, and code-quality jobs on the exact final release commit. The observed PR #24 runs failed before step evidence was available. The account usage screenshot previously showed Actions at 100% usage blocked; this is a possible explanation, not a confirmed root cause. Verify Actions billing/usage or obtain actionable job logs before retrying.

### 6. GitHub security settings — VERIFY BEFORE RELEASE

Verify dependency graph, Dependabot alerts/security updates, secret scanning, push protection, and CodeQL availability/settings. The repository security features vary by plan and visibility. Consult GitHub's [repository security quickstart](https://docs.github.com/en/code-security/getting-started/quickstart-for-securing-your-repository) and [security and analysis settings guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-security-and-analysis-settings-for-your-repository).

### 7. Final presentation and operations review

Confirm the project name/brand availability, review all retained docs and artifacts for private operational data, and keep deployment, OAuth, monetization, and production-readiness claims evidence-backed. Confirm workflows/logs/artifacts do not expose private editorial content, personal data, credentials, or unlicensed media.

## Current decision

**NOT READY FOR PUBLIC VISIBILITY.** The hardening branch improves workflow safety and repository hygiene, but full-history secret scanning, CI verification, branch/PR review, license selection, and account-level security verification remain outstanding. Historical email exposure is accepted by the owner as documented above. Repository visibility must remain private until the remaining release gates are resolved and the owner separately approves publication.
