# Security Policy

## Supported versions

Security fixes are applied to the latest code on the default branch. Older branches and unreleased development snapshots are not guaranteed to receive security fixes.

## Reporting a vulnerability

Please do not disclose suspected vulnerabilities in public issues, pull requests, discussions, or social media.

Use GitHub's **Report a vulnerability** feature in the repository's Security tab to submit a private vulnerability report. Repository maintainers should enable private vulnerability reporting before public launch.

If private vulnerability reporting is not available, contact the repository owner privately through their verified GitHub profile and request a secure reporting channel. Do not include exploit details or credentials in a public issue.

## What to include

- A concise description and potential impact.
- Affected commit, branch, version, or component.
- Reproduction steps or a proof of concept that does not access real user data.
- Suggested mitigation, if known.

## Response expectations

The maintainers will acknowledge reports when reasonably possible, investigate, and coordinate a fix and disclosure timeline with the reporter. Please allow time for remediation before public disclosure.

## Credential exposure

If a real credential is discovered, revoke or rotate it immediately at its issuing provider. Removing it from the current files is not sufficient if it exists in Git history, releases, logs, or artifacts. History remediation must be coordinated before making the repository public.
