# BSM Supervisor — Agent & Contributor Guide

Follow [CONTRIBUTING.md](CONTRIBUTING.md) when modifying this repository.

`bsm-supervisor` handles installation, upgrades, checkpoints/rollback, service supervision, and the recovery console for Bedrock Server Manager.

## Architecture & Separation of Responsibilities

- **Core supervision & provisioning (`src/bsm_supervisor/`)**: Keep lifecycle management, checkpoints, upgrades, permissions, and platform abstractions cleanly separated from CLI argument parsing and recovery-console UI assets.
- **Recovery console UI (`src/bsm_supervisor/assets/`)**: Presentation and operator interaction only; communicate with the supervisor through its HTTP/console endpoints.
- **Provisioning & installer scripts (`scripts/`)**: Keep shell scripts idempotent, explicit about failure modes, and safe to re-run.

## Code Quality, Edge Cases & Standards

- Inspect existing workflows, checkpoint logic, and callers before editing.
- Account for operational edge cases: interrupted upgrades or installations, checkpoint rollback/recovery, permission/ownership errors, missing/corrupt state or manifests, port/service conflicts, signal handling, and platform differences.
- Keep destructive operations atomic or checkpointed, with clear error messages and safe recovery paths.
- Format and typecheck Python with `black`, `isort`, `flake8`, and `mypy` (configured in `.pre-commit-config.yaml`).
- Write concise native Sphinx/reStructuredText docstrings for public modules, classes, and functions, documenting side effects, atomicity, and failure semantics.
- Never weaken dependency constraints, and never commit real credentials, host IPs, or tokens.

## Testing & Verification

- **Prefer integration tests where possible** (exercising real filesystem layouts, checkpoints, upgrade/rollback workflows, HTTP recovery console flows, and Playwright browser tests in `tests/browser/`), supplemented by focused unit tests (`pytest` and `tests/console-state.test.cjs`) for pure logic and edge cases.
- Run before submitting:

```sh
pre-commit run --all-files
pytest
npm test
npm run test:browser
```

## Git, Commits & Pull Requests

- Branch from `dev` (`feature/...`, `fix/...`) and target `dev`.
- Prefer smaller, focused, logical commits over a single monolithic commit that bundles everything at once; each commit should represent one coherent unit of change.
- Use Conventional Commits for commit messages and PR titles (`<type>(<optional-scope>)<!>: <lowercase concise summary>`), with `!` for breaking changes.
- Format PR descriptions with `## Summary`, `## Breaking Changes` (when applicable), and `## Verification` (exact commands run).
- Keep commits, PRs, code comments, docstrings, and docs strictly about what the code changes do and why — never include chat-specific language or internal tracking references.
