# AGENTS.md — AI Coding Agent Guide for OPTRAQ

OPTRAQ is a compiler-grade static code analyzer, telemetry-grounded multi-provider AI synthesis router, and Docker-sandboxed differential verification platform built with a Python FastAPI backend (`server/`) and a React + Vite frontend (`client/`).

---

## Architecture Overview

| Path | Responsibility |
|---|---|
| `server/main.py` | FastAPI application entrypoint, lifespan fail-closed checks, CORS, HTTPS/HSTS middleware, WebSocket endpoint (`/ws/session/{id}`), router registration |
| `server/worker.py` | Standalone isolated execution worker FastAPI service (`EXECUTOR_API_KEY` authenticated; runs untrusted code in Docker) |
| `server/api/` | HTTP boundary only (`analysis_routes`, `execution_routes`, `streaming_routes`, `intelligence_routes`, `auth_routes`, `oauth_routes`, `profile_routes`, `project_routes`, `session_routes`, `rules_routes`, `review_routes`, `analytics_routes`, `team_routes`, `apikeys_routes`, `github_routes`, `visualization_routes`) |
| `server/services/analysis/` | Pure deterministic static engines — zero network/AI dependencies (`ast_analyzer`, `complexity_engine`, `code_intelligence`, `bug_scanner`, `optraq_synthesizer`, `rules_engine`, `secret_scanner`, `repo_scanner`, `repo_importer`, `project_analyzer`, `review_pipeline`, `analytics_engine`) |
| `server/services/ai/` | Multi-provider LLM router (`provider_service` for OpenAI/Anthropic/Gemini + opt-in DeepSeek/Grok), SSE `streaming_service`, and MongoDB/memory `cache_service` |
| `server/services/execution/` | Untrusted code boundary (`sandbox_runner` -> `worker_client` / `language_runners` -> `docker_runner`, plus `verification_engine`, `output_comparator`, `performance_profiler`, `step_executor`, `test_runner`, `trace_runner`) |
| `server/services/reports/` | Session export generators (`pdf_report_service` via ReportLab, `session_report_service` for HTML/JSON) |
| `server/core/` | Cross-cutting infrastructure (`config`, `database`, `security`, `encryption`, `rate_limit`, `websocket`, `ai_helpers`) |
| `server/security/` | HKDF-derived Fernet encryption (`crypto.py`) and double-submit `csrf.py` |
| `server/models/` | Pydantic v2 request/response schemas (`analysis_models`, `project_models`, `requests`) and MongoDB helpers (`database.py`) |
| `server/utils/` | Language parsing and regex complexity utilities (`code_utils.py`) |
| `server/tests/` | Pytest unit, integration, security escape (`test_sandbox_escape.py`), and chaos (`test_execution_chaos.py`) suites |
| `client/src/` | React 18 + Vite 8 + Tailwind + Monaco frontend (`app/`, `components/`, `contexts/`, `features/`, `hooks/`, `lib/`, `services/`, `styles/`, `test/`) |
| `scripts/` | Flagship PowerShell demos (`demo_1_inspect.ps1`–`demo_4_review.ps1`), `start-dev.ps1`, and CI static `self_check.py` |
| `research/` | Empirical static-vs-LLM ablation harnesses and 300-program benchmark datasets (`RESEARCH.md`) |

---

## Development Commands

### Install
```bash
# Backend (Python 3.12+)
cd server
pip install -r requirements.txt
pip install "ruff==0.16.1" "mypy==2.3.0" "pip-audit==2.10.1"

# Frontend (Node.js 20+)
cd client
npm ci
```

### Lint & Typecheck
```bash
# Backend lint & typecheck (run from server/)
cd server
ruff check .
ruff check --config pyproject.toml ../scripts/self_check.py
python -m mypy . --config-file mypy.ini --no-error-summary

# Frontend lint (run from client/)
cd client
npm run lint
```

### Test & Coverage
```bash
# Backend unit + integration tests with coverage thresholds (run from server/)
cd server
SKIP_MONGO_INIT=1 ALLOW_FAKE_AI=1 APP_ENV=testing JWT_SECRET_KEY=ci-test-secret \
  pytest tests/ -v --tb=short --cov=. --cov-report=term-missing --cov-fail-under=80
coverage report --include="services/analysis/*,services/execution/*,security/*" --fail-under=90

# Frontend Vitest suite (run from client/)
cd client
npm test -- --run
```

### Build & Self-Check
```bash
# OPTRAQ static self-check (run from repo root)
SKIP_MONGO_INIT=1 ALLOW_FAKE_AI=1 APP_ENV=testing JWT_SECRET_KEY=ci-test-secret \
  python scripts/self_check.py

# Frontend production bundle (run from client/)
cd client
npm run build
```

---

## Conventions & Guardrails

- **Branching & Commits:** Branch from `main` (`feat/<topic>`, `fix/<topic>`, `docs/<topic>`, `test/<topic>`, `ci/<topic>`). Use Conventional Commits (`feat(analysis): ...`, `fix(sandbox): ...`, `test(auth): ...`).
- **Naming:** Python modules/functions use `snake_case`; Pydantic models and classes use `PascalCase`; React components use `PascalCase.jsx` and hooks use `useCamelCase.js`.
- **Fail-Closed Security Invariants:**
  - Never weaken `core/config.is_production_env()`, `check_required_secrets()`, or `USE_DOCKER_SANDBOX=1` enforcement in `server/main.py` and `services/execution/`.
  - Never commit `.env` files, API keys, or unredacted tokens.
  - Keep `server/api/` free of business/analysis logic (`api/` handles HTTP/auth/rate limits only).
- **Do Not Touch / Extend:**
  - `LICENSE` (MIT — keep unchanged).
  - `server/migrations/` historical migration scripts (create a new dated script instead).
  - `server/routers/` (legacy deprecated location; all canonical routes live in `server/api/`).
  - `server/.env` / `client/.env` (local secrets only, gitignored).

---

## Reproducing All CI Checks Locally

To reproduce `.github/workflows/ci.yml` end-to-end before pushing:

1. **Lint (`lint` job):**
   - `cd server && ruff check . && ruff check --config pyproject.toml ../scripts/self_check.py`
   - `cd client && npm run lint`
2. **Typecheck (`typecheck` job):**
   - `cd server && python -m mypy . --config-file mypy.ini --no-error-summary`
3. **Tests & Coverage (`test` job):**
   - `cd server && SKIP_MONGO_INIT=1 ALLOW_FAKE_AI=1 APP_ENV=testing JWT_SECRET_KEY=ci-test-secret pytest tests/ -v --tb=short --cov=. --cov-report=term-missing --cov-fail-under=80`
   - `cd server && coverage report --include="services/analysis/*,services/execution/*,security/*" --fail-under=90`
   - `cd client && npm test -- --run && npm run build`
4. **OPTRAQ Self-Check (`self-check` job):**
   - `SKIP_MONGO_INIT=1 ALLOW_FAKE_AI=1 APP_ENV=testing JWT_SECRET_KEY=ci-test-secret python scripts/self_check.py`
5. **Security (`security` job):**
   - `cd server && bandit -r . -ll --exclude ./tests,./venv,./.venv && pip-audit -r requirements.txt`
   - `cd client && npm audit --audit-level=high`
6. **Docker Smoke (`docker-smoke` job):**
   - `docker build -t aco-test:ci . && docker run --rm -e SKIP_MONGO_INIT=1 -e JWT_SECRET_KEY=ci-test-secret -e APP_ENV=testing aco-test:ci python -c "import main; print('boot ok')"`

---

## graphify

This project has a knowledge graph at `graphify-out/` with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- For codebase questions, first run `graphify query "<question>"` when `graphify-out/graph.json` exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than `GRAPH_REPORT.md` or raw grep output.
- Dirty `graphify-out/` files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If `graphify-out/wiki/index.md` exists, use it for broad navigation instead of raw source browsing.
- Read `graphify-out/GRAPH_REPORT.md` only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
