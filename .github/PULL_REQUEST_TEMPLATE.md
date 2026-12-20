## Description

<!-- Summarize what this PR changes and why. Reference exact modules (e.g., `server/services/analysis/...`, `client/src/features/...`). -->

## Related Issue

<!-- Link the issue this PR addresses, e.g. Closes #123 or Fixes #45 -->
Closes #

## Type of Change

- [ ] Bug fix (non-breaking change that fixes an issue)
- [ ] New feature (non-breaking change that adds functionality)
- [ ] Breaking change (fix or feature that would cause existing behavior to change)
- [ ] Refactoring / performance improvement (no behavior change)
- [ ] Documentation / community health update
- [ ] CI / tests / tooling update
- [ ] Security hardening (sandbox, auth, encryption, secret scanning)

## Checklist

- [ ] Unit and/or integration tests added or updated (`server/tests/` or `client/src/test/`)
- [ ] Documentation updated (`README.md`, `CHANGELOG.md`, `ARCHITECTURE.md`, or docstrings as applicable)
- [ ] All CI checks pass locally:
  - [ ] Backend lint & typecheck: `cd server && ruff check . && mypy . --config-file mypy.ini`
  - [ ] Backend tests & coverage (>= 80% overall, >= 90% critical paths): `cd server && pytest tests/ -q --cov=. --cov-fail-under=80`
  - [ ] OPTRAQ self-check: `python scripts/self_check.py`
  - [ ] Frontend lint, tests & build: `cd client && npm run lint && npm test -- --run && npm run build`
- [ ] No API keys, tokens, `.env` files, or secrets committed
