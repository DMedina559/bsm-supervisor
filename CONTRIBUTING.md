# Contributing to BSM Supervisor

Thank you for contributing to `bsm-supervisor`!

## Getting Started

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[all,dev]'
pre-commit install
npm install
```

## Architecture & Standards

- **Separation of responsibilities**: Keep supervision, lifecycle, checkpoint/rollback, upgrade, and platform logic in `src/bsm_supervisor/` cleanly separated from CLI entrypoints and recovery-console UI assets (`src/bsm_supervisor/assets/`).
- **Operational reliability & edge cases**: Design destructive or stateful operations (installs, upgrades, rollbacks, permission changes) to be atomic or checkpointed with explicit failure semantics and safe recovery paths. Keep shell scripts under `scripts/` idempotent.
- **Formatting, linting & typing**: All Python code must pass `black`, `isort`, `flake8`, and `mypy` via pre-commit. Write concise native Sphinx/reStructuredText docstrings for public modules, classes, and functions.
- Never weaken dependency constraints or commit real credentials, host IPs, or tokens.

## Testing & Validation

**Prefer integration tests where possible** (exercising real filesystem layouts, checkpoints, upgrade/rollback workflows, HTTP recovery console flows, and Playwright browser tests in `tests/browser/`), supplemented by focused unit tests (`pytest` and `tests/console-state.test.cjs`) for pure logic and edge cases.

```bash
pre-commit run --all-files
pytest
npm test
npm run test:browser
```

## AI-Assisted Contributions

AI tools are allowed when contributing to this repository, provided the following boundaries are respected:

- **Full contributor ownership**: You are responsible for every line of code, test, and documentation you submit.
- **Read and understand everything**: Review all AI-generated code line by line and be able to explain how it works during PR review.
- **Verify locally**: Run the linters, type checks, tests, and real supervisor/console workflows locally yourself before opening a PR.
- **Keep changes focused**: Avoid unreviewed bulk changes or speculative refactors outside the scope of your PR.
- **Disclosure & clean history**: Note substantial AI assistance in the PR description when helpful for reviewers, and never include chat transcripts or prompt-specific language in commits, code comments, docstrings, or docs.
- **Licensing & security**: Respect project licensing and never include real credentials, tokens, or private data in prompts or submitted files.

## Pull Requests & Commits

- Branch from `dev` (`feature/...`, `fix/...`) and target `dev`.
- Prefer smaller, focused, logical commits over a single monolithic commit that bundles everything at once; each commit should represent one coherent unit of change.
- Format commit messages and PR titles using [Conventional Commits](https://www.conventionalcommits.org/): `<type>(<optional-scope>)<!>: <lowercase concise summary>` (use `!` for breaking changes).
- Structure PR descriptions with `## Summary`, `## Breaking Changes` (when applicable), and `## Verification`.
- Keep commits, PRs, comments, and docs strictly about what the code changes do and why.
