# Public Release Readiness — Planet Today

**Status: BLOCKED — private repository; do not change visibility until every owner gate below is closed.**
**Audit baseline:** PR #23 head `fc54e028fc50a737f94e5cc27f79ef0d51518432`, 2026-12-16.
**Hardening branch:** `public-readiness/hardening`.

This document distinguishes repository checks from account-level checks. A clean filename scan or a passing test suite is not proof that Git history contains no credentials.

## Evidence collected

- Repository is currently private; default branch is `main`.
- At the audit snapshot, the GitHub account exposed 24 branches and 18 open pull requests. The temporary hardening branch was created after that snapshot. The 18 open PRs remain the same. Making the repository public exposes the code, commit history, branches, tags, issues, pull requests, and public workflow information to everyone.
- Recursive Git tree checks were completed for all 24 listed branches. No tracked file path matching common local secret, token, database, key, log, backup, or media filename patterns was found; `.env.example` was the only expected environment-file match. This is a filename-only check, not a content or historical secret scan.
- GitHub code search on the current default branch returned no matches for common token/private-key patterns queried (GitHub tokens, `sk-`, Google API keys, private-key headers, bearer strings, password/API-key assignments, and common personal email domains). Code search is not a substitute for scanning every branch and commit.
- PR #23 contains 84 changed files and 373 commits. Its complete diff was pattern-checked for common credential formats. No API-key/private-key pattern was detected. One credential-bearing URL match was an intentional negative test fixture using the reserved `example.org` domain. Email-pattern matches were false positives from Python `pytest.mark.parametrize` syntax.
- Commit metadata review of the 400-commit history reachable from PR #23 found a non-GitHub-noreply personal email address used consistently in author/committer records. That address is not repeated here. This is a privacy exposure that will become publicly visible. Future commits should use the account's GitHub noreply address, and the historical author/committer metadata must be rewritten across every affected branch/tag before public visibility.
- The PR includes tests and deployment workflows, but its latest CI evidence is not green/current-head verified. The repository's own audit record says recent jobs failed before any step executed and logs were unavailable.
- The current project README accurately states that the release candidate is not deployed, YouTube OAuth/channel verification is not live-verified, and no video has been published.
- Added public-facing `SECURITY.md`, `CONTRIBUTING.md`, and `CODE_OF_CONDUCT.md`; added Dependabot configuration for pip and GitHub Actions.
- Extended `.gitignore` for local environment variants, credentials, database files, backups, logs, and generated media.
- Pinned the GitHub Actions used by the main test/audit workflows to commit SHAs obtained from the corresponding official action tag refs.
- Restricted the Groq API-key authentication job to trusted `push` and manual `workflow_dispatch` events, with an empty job-level `GITHUB_TOKEN` permission set; it no longer runs on pull requests.

## Remaining blockers before public visibility

### 1. Full-history secret audit — OWNER GATE

Run a dedicated secret scanner against the complete Git object history for every branch and tag, not just the current tree. Review all findings. If any real credential was ever committed:
1. Revoke/rotate it with the issuing provider immediately.
2. Remove it from current files and artifacts.
3. Coordinate history rewriting and force-push for every affected branch/tag.
4. Re-scan the rewritten repository before changing visibility.

Do not treat an ignored file or a later deletion as remediation for a credential already committed.

### 2. Commit metadata privacy — OWNER GATE

The reachable commit history contains a personal email address in Git author/committer metadata rather than a GitHub noreply address. This metadata is visible in commit records and would become public. Before publication:
1. Set GitHub's **Keep my email addresses private** option and use the account's generated noreply address for all future commits.
2. Rewrite author and committer metadata for every affected commit across all retained branches and tags.
3. Force-update the affected refs only after making and verifying a complete backup; coordinate the rewrite because it changes commit SHAs and invalidates existing PR references.
4. Re-scan the rewritten history and confirm that no personal email remains.

Do not expose the repository until this privacy issue is resolved. A profile privacy setting alone does not erase email addresses already stored in Git commit objects.

### 3. Branch and pull-request exposure — OWNER GATE

Review the 24 branches and 18 open PRs. Identify the one canonical release branch and decide which old branches/PRs should be retained, merged, or closed. Do not delete branches until their unique work is confirmed preserved. Public visibility will expose every retained branch and PR, including stale or incomplete work.

### 4. License decision — OWNER GATE

No `LICENSE` file is present in the audited release-candidate tree. Repository visibility alone does not grant others permission to copy, modify, or redistribute the code. The owner must choose and approve a license before describing this repository as open source. Do not add a license without owner approval.

### 5. GitHub security settings — OWNER GATE AFTER PUBLICATION

After visibility is changed, open **Settings → Advanced Security** and verify:
- Dependency graph enabled.
- Dependabot alerts enabled.
- Dependabot security updates enabled.
- Secret scanning enabled.
- Push protection enabled where available.
- CodeQL code scanning enabled (default setup is recommended for this Python repository).

GitHub documents that code scanning and secret protection availability differs between public and private repositories. See the official [repository security quickstart](https://docs.github.com/en/code-security/getting-started/quickstart-for-securing-your-repository) and [security settings guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/enabling-features-for-your-repository/managing-security-and-analysis-settings-for-your-repository).

### 6. CI and workflow review

- Restore a successful CI run on the exact final release commit.
- Review all workflows and their triggers before enabling them on a public repository.
- Keep `GITHUB_TOKEN` permissions least-privilege and do not expose write permissions to untrusted pull-request code.
- Keep all live API smoke tests restricted to trusted pushes/manual dispatch; do not make secrets available to fork pull requests.
- Confirm no workflow logs or artifacts contain private editorial content, user data, credentials, or generated licensed media.

### 7. Public project presentation

- Confirm project name, tagline, brand/handle/domain/trademark availability before implying they are registered or official.
- Review all documentation for private operational details and stale status claims.
- Add the final approved license and a clear release/version policy.
- Keep deployment, YouTube OAuth, monetization, and production readiness claims accurate and evidence-backed.

## Current decision

**NOT READY FOR PUBLIC VISIBILITY.** The hardening changes in this branch are preparatory only. They do not complete the full-history secret scan, close or archive old branches/PRs, choose a license, establish current-head CI success, or enable account-level GitHub security settings.

Public visibility must remain a separate owner-approved action after these gates are complete.
