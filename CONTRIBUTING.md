# Contributing to OPTRAQ

Thank you for contributing to **OPTRAQ**! This guide covers local development setup, test and quality gates, coding standards, and the pull request workflow.

## Development Environment Setup

### Prerequisites
- **Python 3.12+**
- **Node.js 20+** and **npm**
- **Optional:** **MongoDB** (local or Atlas; unit tests run in isolation with `SKIP_MONGO_INIT=1` and `mongomock-motor`)
- **Optional:** **Docker** (required when testing `USE_DOCKER_SANDBOX=1` container execution)

### 1. Clone & Configure Backend (`server/`)
```bash
git clone https://github.com/Akshat25-code/optraq.git
cd optraq/server
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install ruff mypy==2.3.0 bandit==1.9.4
```

For offline / key-free development and testing, copy `server/.env.example` to `server/.env` or export:
```bash
export APP_ENV=testing
export ALLOW_FAKE_AI=1
export SKIP_MONGO_INIT=1
export JWT_SECRET_KEY=dev-local-secret-at-least-32-chars-long
```

### 2. Configure Frontend (`client/`)
```bash
cd ../client
npm ci
```

---

## Verification & Test Commands

Run all checks below before opening a Pull Request. CI will fail if any gate fails.

### Backend Quality Gates (`server/`)
```bash
cd server

# 1. Linter (ruff — configured in server/pyproject.toml)
ruff check .

# 2. Static type checker (mypy — zero errors required)
python -m mypy . --config-file mypy.ini --no-error-summary

# 3. Security scan (bandit — excludes tests/ and virtualenvs)
bandit -r . -ll --exclude ./tests,./venv,./.venv

# 4. Unit & integration tests with coverage thresholds (>= 80% overall, >= 90% critical paths)
APP_ENV=testing ALLOW_FAKE_AI=1 SKIP_MONGO_INIT=1 JWT_SECRET_KEY=ci-test-secret \
  pytest tests/ -q --cov=. --cov-report=term-missing --cov-fail-under=80
coverage report --include="services/analysis/*,services/execution/*,security/*" --fail-under=90
```

### OPTRAQ Self-Check (Repo Root)
```bash
python scripts/self_check.py
```

### Frontend Quality Gates (`client/`)
```bash
cd client
npm run lint
npm test -- --run
npm run build
```

---

## Code Style & Architecture Conventions

- **Layer Boundaries** (see [`ARCHITECTURE.md`](ARCHITECTURE.md)):
  - `server/api/`: HTTP validation, auth dependencies, rate limits, status codes only — no analysis or execution logic.
  - `server/services/analysis/`: pure deterministic CS engines (no network calls, no AI keys required).
  - `server/services/execution/`: untrusted code boundary; never bypass Docker production enforcement.
  - `server/core/` & `server/security/`: config, database, JWT, Fernet encryption, CSRF, rate limiting.
  - `client/src/features/`: lazy-loaded React feature labs using Tailwind CSS and Lucide icons.
- **Python Style:** Follow `server/pyproject.toml` Ruff rules (`E`, `F`, `W`) and add full type annotations compatible with `server/mypy.ini`.
- **JavaScript/React Style:** Follow `client/eslint.config.js` (zero ESLint errors).
- **Secrets:** Never commit `.env` files, API keys, or test tokens. Use `secret_scanner.redact_for_storage` for any persisted user code.

---

## Pull Request Process

1. **Branch from `main`** using a descriptive name: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`, or `chore/<topic>`.
2. **Keep PRs focused** and update tests for any behavior change.
3. **Use Conventional Commits** in commit messages:
   - `feat(analysis): ...`
   - `fix(sandbox): ...`
   - `docs(readme): ...`
   - `test(auth): ...`
   - `ci: ...`
4. **Update [`CHANGELOG.md`](CHANGELOG.md)** under `[Unreleased]` when adding user-facing features or fixes.
5. **Verify CI checks locally** and complete every item in [`.github/PULL_REQUEST_TEMPLATE.md`](.github/PULL_REQUEST_TEMPLATE.md).
6. For security issues, **do not open a PR or public issue** — follow [`SECURITY.md`](SECURITY.md).
