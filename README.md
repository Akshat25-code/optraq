<p align="center">
  <img src="docs/assets/optraq-banner.svg" alt="OPTRAQ — Deterministic AST Reasoning, Hybrid AI Synthesis, and Execution Proof" width="100%"/>
</p>

<h1 align="center">OPTRAQ</h1>

<p align="center">
  OPTRAQ solves unverified and key-dependent AI code suggestions by combining deterministic AST static analysis, grounded multi-provider LLM synthesis, and sandboxed differential execution proof.
</p>

<p align="center">
  <a href="https://github.com/Akshat25-code/optraq/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Akshat25-code/optraq/ci.yml?branch=main&style=for-the-badge&label=CI" alt="CI Status"/></a>
  <a href="https://github.com/Akshat25-code/optraq/releases/tag/v1.0.0"><img src="https://img.shields.io/github/v/release/Akshat25-code/optraq?style=for-the-badge&color=3ECF8E&label=Release" alt="Latest Release"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-E8B84B?style=for-the-badge" alt="MIT License"/></a>
  <a href="https://github.com/Akshat25-code/optraq/stargazers"><img src="https://img.shields.io/github/stars/Akshat25-code/optraq?style=for-the-badge" alt="GitHub Stars"/></a>
  <a href="https://github.com/Akshat25-code/optraq/network/members"><img src="https://img.shields.io/github/forks/Akshat25-code/optraq?style=for-the-badge" alt="GitHub Forks"/></a>
  <a href="https://optraq.vercel.app"><img src="https://img.shields.io/badge/Live_App-optraq.vercel.app-38BDF8?style=for-the-badge&logo=vercel&logoColor=white" alt="Live App"/></a>
  <a href="https://optraq.onrender.com/docs"><img src="https://img.shields.io/badge/API_Docs-FastAPI_Swagger-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="API Docs"/></a>
</p>

---

## Quick Start

Run OPTRAQ's deterministic static analyzer, AST synthesizer, and FastAPI inspection check locally with **zero API keys or database setup**:

```bash
git clone https://github.com/Akshat25-code/optraq.git && cd optraq
pip install -r server/requirements.txt
SKIP_MONGO_INIT=1 ALLOW_FAKE_AI=1 APP_ENV=testing JWT_SECRET_KEY=local-dev-secret-key-at-least-32-chars python scripts/self_check.py
```

Expected output:

```json
{
  "self_check": "ok",
  "fixture_score": 78,
  "fixture_findings": 2,
  "fixture_functions": 2,
  "repo_files_scanned": 13,
  "repo_health_score": 32
}
```

---

## Features

- **Deterministic AST & Complexity Intelligence (`server/services/analysis/`)** — Extracts Python AST structure, Cyclomatic Complexity, SonarQube Cognitive Complexity, Halstead metrics, Maintainability Index, dead-code items, and call graphs without external API calls.
  ```json
  { "grade": "B", "max_cyclomatic": 2, "avg_maintainability": 74.1, "dead_code_count": 0 }
  ```
- **Offline AST Synthesis & Multi-Provider AI Router (`optraq_synthesizer.py`, `provider_service.py`)** — Grounds OpenAI, Anthropic Claude, and Google Gemini prompts in live AST telemetry (`optraq_verdict`), and falls back to deterministic AST pruning (`== None` -> `is None`, `range(0, n)` -> `range(n)`, bare `except:` -> `except Exception:`, unused pure import removal) when `ALLOW_FAKE_AI=1`.
  ```diff
  - if x == None:
  + if x is None:
  -     for i in range(0, n):
  +     for i in range(n):
  ```
- **Hardened Differential Verification Sandbox (`docker_runner.py`, `verification_engine.py`, `worker.py`)** — Executes original vs. optimized implementations in ephemeral rootless containers (`--network none`, `--read-only`, `--cap-drop=ALL`, `--pids-limit=64`, 128 MB RAM cap) to prove stdout parity and measure runtime/memory deltas.
  ```json
  { "verified": true, "output_match": true, "proof_panel": { "speed_gain_pct": 42.5 } }
  ```
- **Secret Safety & YAML Policy Rules Engine (`secret_scanner.py`, `rules_engine.py`)** — Detects 20+ secret patterns at edge and redacts credentials (`[REDACTED_SECRET]`) before persisting sessions/projects, while scoring code against built-in and custom YAML policy packs.
  ```json
  { "has_secrets": true, "redacted_code": "API_KEY = \"[REDACTED_SECRET]\"", "compliance_score": 85 }
  ```
- **Multi-Stage Review Pipeline & Project Workbench (`review_pipeline.py`, `project_analyzer.py`)** — Runs Static, Security, Performance, optional AI, and Aggregation stages ranked High-first, builds cross-file dependency graphs with cycle detection, and exports PDF/HTML/JSON reports.

---

## Installation

### Prerequisites

- **Python 3.12+** (tested on 3.12 and 3.13)
- **Node.js 20+ & npm** (for the React + Vite frontend)
- **Optional:** **MongoDB** (local or Atlas; omit during isolated local tests via `SKIP_MONGO_INIT=1`)
- **Optional:** **Docker** (mandatory when `APP_ENV=production` and `USE_DOCKER_SANDBOX=1`)

### Option 1: From Source (Backend + Frontend)

```bash
# 1. Backend API (server/)
cd server
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
SKIP_MONGO_INIT=1 ALLOW_FAKE_AI=1 APP_ENV=development uvicorn main:app --reload --port 8001
```

In a second terminal, start the React Studio (`client/`):

```bash
cd client
npm ci
npm run dev
```

Open **`http://localhost:5173`**. Full interactive API documentation is served at **`http://localhost:8001/docs`**.

### Option 2: Docker & Docker Compose (Full Stack + Isolated Executor)

Runs MongoDB, the FastAPI backend, the isolated `executor` worker (`server/worker.py` with Docker-out-of-Docker sandbox isolation), and the Vite frontend together:

```bash
export EXECUTOR_API_KEY="replace-with-strong-executor-secret"
export JWT_SECRET_KEY="replace-with-at-least-32-random-characters"
docker-compose up --build
```

### Key Environment Variables

| Variable | Default / Example | Purpose |
|---|---|---|
| `APP_ENV` | `development` / `testing` / `production` | Fail-closed gate; non-dev/test environments enforce strict secrets & Docker |
| `JWT_SECRET_KEY` | 32+ random characters | Signs JWT access/refresh tokens and derives Fernet encryption keys |
| `MONGODB_URL` | `mongodb://localhost:27017/...` | MongoDB / Atlas connection string |
| `SKIP_MONGO_INIT` | `0` (`1` in isolated local/CI runs) | Skips MongoDB startup initialization when running stateless static checks |
| `ALLOW_FAKE_AI` | `0` (`1` for deterministic AST mode) | Enables offline `optraq_synthesizer` fallback when provider keys are absent |
| `ENABLE_CODE_EXECUTION` | `0` | Enables `/run-code*` and `/intelligence/verify-optimization` routes |
| `USE_DOCKER_SANDBOX` | `1` (mandatory in production) | Enforces rootless, network-disabled, read-only Docker execution |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` | Optional (supports BYOK) | External LLM keys (users can also store encrypted keys per-account) |

---

## Usage

Start the API server locally in key-free mode:

```bash
cd server
SKIP_MONGO_INIT=1 ALLOW_FAKE_AI=1 APP_ENV=testing JWT_SECRET_KEY=local-dev-secret-key-at-least-32-chars uvicorn main:app --port 8001
```

Send a Python snippet to `POST /inspect-code`:

```bash
curl -s -X POST http://localhost:8001/inspect-code \
  -H "Content-Type: application/json" \
  -d '{
    "code": "def fib(n):\n    if n <= 1:\n        return n\n    return fib(n-1) + fib(n-2)\n",
    "language": "python"
  }'
```

Expected response (truncated for readability; verified against `/inspect-code`):

```json
{
  "engine": "local-code-intelligence-v1",
  "language": "Python",
  "score": 86,
  "score_10": 8.6,
  "summary": {
    "health": "strong",
    "lines": 4,
    "functions": 1,
    "classes": 0,
    "findings": 1,
    "max_complexity": 2
  },
  "quality_gates": {
    "syntax_valid": { "passed": true, "detail": "Code parses successfully" },
    "no_critical_findings": { "passed": true, "detail": "0 critical findings" },
    "security_review": { "passed": true, "detail": "0 high-risk security findings" },
    "complexity_budget": { "passed": true, "detail": "Max complexity 2" },
    "documentation_signal": { "passed": false, "detail": "Docstring coverage 0%" }
  }
}
```

Runnable PowerShell demos for static inspection, differential execution comparison, secret scanning/redaction, and the multi-stage review pipeline live in [`scripts/`](scripts/) — see [`docs/DEMOS.md`](docs/DEMOS.md).

---

## Architecture & Research

<p align="center">
  <img src="docs/assets/optraq-architecture.svg" alt="OPTRAQ System Architecture Blueprint" width="100%"/>
</p>

- **Architecture & Security Invariants:** See [`ARCHITECTURE.md`](ARCHITECTURE.md) for tier boundaries (`api/` -> `services/analysis/` -> `services/ai/` -> `services/execution/` -> `worker.py`).
- **Empirical Benchmarks:** Reproducible static-vs-LLM ablation harnesses and synthetic benchmark datasets live in [`research/`](research/) and [`RESEARCH.md`](RESEARCH.md).

---

## FAQ

1. **Which programming languages and analysis depth does OPTRAQ support?**
   Python receives deep AST parsing (`ast_analyzer.py`, `complexity_engine.py`, `bug_scanner.py`) covering Cyclomatic/Cognitive Complexity, Halstead metrics, Maintainability Index, dead code, and call graphs. JavaScript, TypeScript, Java, C/C++, Go, Rust, Ruby, and PHP receive heuristic complexity scoring, secret scanning, dependency resolution, and sandboxed execution (`models/requests.py`, `language_runners.py`).

2. **Do I need OpenAI, Anthropic, or Gemini API keys to use OPTRAQ?**
   No. Static quality inspection (`/inspect-code`), complexity metrics (`/analysis/complexity`), secret scanning (`/intelligence/scan-secrets`), YAML rule evaluation (`/rules/evaluate`), and sandbox verification work completely offline without LLM keys. Setting `ALLOW_FAKE_AI=1` also enables deterministic AST synthesis (`optraq_synthesizer.py`) on `/analyze-code`. For live LLM synthesis, supply keys via `server/.env` or the encrypted per-user BYOK vault (`/api-keys`).

3. **Why does OPTRAQ refuse to boot or execute code in production without Docker?**
   `core/config.py`, `main.py`, and `services/execution/language_runners.py` fail closed whenever `APP_ENV` is not `development` or `testing`: startup rejects weak/default `JWT_SECRET_KEY` values (<32 chars) and requires `USE_DOCKER_SANDBOX=1` (or an isolated `EXECUTOR_URL` pointing to `server/worker.py`) because the in-process restricted-builtins Python wrapper is strictly a dev/test convenience.

4. **How can I control LLM latency, token cost, and rate limits?**
   Enable `AI_CACHE_ENABLED=1` (caches identical `code + task + language + provider + instructions + focus` keys in memory + MongoDB TTL), configure `REDIS_URL` for distributed sliding-window rate limiting (`core/rate_limit.py`), tune `FREE_TIER_ANALYSES_PER_DAY`, and use `POST /intelligence/import-repo/zip?compress=true` (`repo_importer.py`) to compress multi-file repositories to AST signatures before prompting.

5. **Why am I getting `401 Unauthorized`, `403 Code execution disabled`, or CSRF/CORS errors?**
   Execution routes (`/run-code*`, `/intelligence/verify-optimization`, `/sandbox/profile`) default-deny unless `ENABLE_CODE_EXECUTION=1` is set (or requests originate from loopback) **and** a valid JWT is provided. Cookie-authenticated mutations also require matching `X-CSRF-Token` header and `aco_csrf` cookie (or `Authorization: Bearer <token>`), and browser requests require matching origins in `CORS_ORIGINS` / `VITE_API_BASE`.

---

## Contributing & License

- **Contributing:** Read [`CONTRIBUTING.md`](CONTRIBUTING.md) for local setup, quality gates (`ruff`, `mypy`, `pytest` >=80%/90%, `eslint`, `vitest`), and PR guidelines.
- **Code of Conduct:** Participation is governed by the Contributor Covenant v2.1 in [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md).
- **Security:** Do not report vulnerabilities in public issues — follow [`SECURITY.md`](SECURITY.md).
- **Changelog:** Release history follows Keep a Changelog in [`CHANGELOG.md`](CHANGELOG.md).
- **License:** Released under the **MIT License** — see [`LICENSE`](LICENSE).
