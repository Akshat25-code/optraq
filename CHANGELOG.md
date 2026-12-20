# Changelog

All notable changes to **OPTRAQ** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-12-19

### Added
- **Deterministic AST Synthesis Engine (`server/services/analysis/optraq_synthesizer.py`)**: Added offline and key-free AST optimization, unused pure import pruning, `None` identity rewriting, `range(0, n)` simplification, bare `except:` hardening, and 7-axis deterministic analysis/bug/refactor/docs payloads with `optraq_verdict` before/after comparison deltas.
- **Compiler-Grade Static & Complexity Engines (`server/services/analysis/`)**: Implemented Python AST analyzer, SonarQube Cognitive Complexity, Cyclomatic Complexity, Halstead metrics, Maintainability Index, dead-code & call-graph extraction, YAML-backed custom Rules Engine (`/rules/packs`, `/rules/evaluate`), secret scanning with `[REDACTED_SECRET]` at-rest sanitization, and multi-file repository scanning (`repo_scanner.py`, `project_analyzer.py`).
- **Sandboxed Differential Execution & Isolated Worker (`server/worker.py`, `server/services/execution/`)**: Added differential verification (`verification_engine.py`, `/intelligence/verify-optimization`, `/run-code/compare`) with stdout parity matching, `cProfile`/`tracemalloc` profiling, `sys.settrace` step tracing, and rootless Docker isolation (`--network none`, `--read-only`, `--cap-drop=ALL`, `--pids-limit=64`, 128 MB RAM limit).
- **Multi-Provider AI Router, Streaming & Caching (`server/services/ai/`)**: Added telemetry-grounded routing across OpenAI, Anthropic Claude, and Google Gemini (plus opt-in experimental DeepSeek/Grok support), real-time SSE streaming (`/analyze-code/stream`), model comparison (`/analyze-code/compare`), and MongoDB + in-memory response caching.
- **Collaboration, Auth, BYOK Vault & Reports**: Implemented JWT + Google/GitHub OAuth + CSRF authentication, Fernet-encrypted BYOK API key vault (`/api-keys/*`), WebSocket OT pair sessions (`/ws/session/{id}`), GitHub PR patch application (`/github/repos/{owner}/{repo}/apply-patch`), and PDF/HTML/JSON session exports.
- **Empirical Research & Reproducible Demos (`research/`, `scripts/`)**: Added 300-program research benchmark track (`research/run_real.py`, `research/benchmark_complexity.py`), flagship PowerShell demo scripts (`scripts/demo_1_inspect.ps1`–`demo_4_review.ps1`), and deterministic CI self-check (`scripts/self_check.py`).
- **Open-Source Governance & CI Infrastructure**: Added `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `AGENTS.md`, GitHub YAML issue forms, PR template, and parallelized CI gates (`lint`, `typecheck`, `test`, `self-check`, `security`, `docker-smoke`).

### Changed
- **React 18 + Vite 8 Studio UI (`client/`)**: Overhauled landing experience and Feature Labs (`/optimize`, `/analysis`, `/bug-detection`, `/debugging`, `/refactoring`, `/review`, `/rules`, `/visualize`, `/workspace`, `/team`) with Monaco editor integration, Lucide icons, and unified Bearer/cookie authentication.
- **Fail-Closed Security Posture (`server/core/config.py`, `server/main.py`)**: Enforced strict startup validation for `JWT_SECRET_KEY` and mandatory `USE_DOCKER_SANDBOX=1` in non-dev/non-testing environments, routing untrusted execution to `worker.py` when `EXECUTOR_URL` is configured.
- **CI Quality Gates (`.github/workflows/ci.yml`)**: Upgraded pipeline from warning-only lint/typecheck and 60% coverage to strict failing `ruff` + `mypy` checks, >=80% overall source coverage, >=90% critical-path coverage (`services/analysis/`, `services/execution/`, `security/`), and automated OPTRAQ static self-check.

### Fixed
- **Missing Import & Return Path Bugs (`server/main.py`, `server/api/analysis_routes.py`)**: Restored missing `allow_fake_ai` import in `/providers` and `/debug/db`, and added safe fallback return in `compare_models` when retry counts are exhausted.
- **Multi-Stage Review Pipeline (`server/services/analysis/review_pipeline.py`)**: Aligned `AIReviewStage` with `ask_ai` signature and repaired local stage consumption of dict-shaped complexity/bug reports.
- **WebSocket Session Lifecycle & Type Safety (`server/main.py`, `server/core/security.py`)**: Fixed unawaited `manager.disconnect(...)` and broadcast calls, and resolved all mypy type errors across API routes, database helpers, and streaming error formatting.
- **Test Isolation & Cross-Origin Client Fixes (`server/tests/conftest.py`, `client/`)**: Eliminated order-dependent auth overrides and rate-limit state leaks between tests, fixed Service Worker cross-origin auth bypass, and unified `VITE_API_BASE` / `VITE_API_BASE_URL` configuration.

[Unreleased]: https://github.com/Akshat25-code/optraq/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/Akshat25-code/optraq/releases/tag/v1.0.0
