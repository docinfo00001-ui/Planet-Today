# Contributing to Planet Today

Thank you for considering a contribution.

## Before opening an issue

- Search existing issues and pull requests.
- For security vulnerabilities, follow [SECURITY.md](SECURITY.md); do not create a public issue.
- Do not post private source feeds, personal data, credentials, unpublished editorial material, or copyrighted media without permission.

## Before opening a pull request

1. Create a focused branch from the current default branch.
2. Explain the problem, proposed change, and user-visible impact.
3. Add or update tests for behavior changes.
4. Run the project test suite: `python -m pytest`.
5. Run the deployment checks when changing Docker or Compose files.
6. Update documentation and configuration examples when needed.
7. Confirm that no secrets, local databases, generated media, private data, or personal information are included.

## Editorial and publishing safety

- AI-generated analysis and scripts are drafts, not verified facts.
- Source attribution and evidence must be preserved.
- Human editorial approval remains mandatory.
- Contributions must not bypass owner approval or cause automatic public YouTube publication.
- Never use real channel tokens or owner credentials in tests or examples.

## Code and dependency changes

- Keep changes small and reviewable.
- Prefer maintained dependencies and explain new dependencies.
- Pin or constrain dependencies consistently with the existing project.
- Do not weaken CI, security checks, authentication, or publication gates to make a build pass.

## Pull request review

A maintainer may request changes, tests, documentation, or evidence before merging. Passing automated tests does not establish production readiness or editorial approval.
