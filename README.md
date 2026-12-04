<p align="center">
  <img src="docs/assets/optraq-banner.svg" alt="OPTRAQ — Deterministic AST Reasoning, Hybrid AI Synthesis, and Execution Proof" width="100%"/>
</p>

<h1 align="center">OPTRAQ</h1>
<p align="center">
  <strong>Compiler-Grade Static Intelligence, Hybrid Multi-Provider AI Synthesis, and Sandboxed Differential Execution Proof</strong>
</p>

<p align="center">
  <a href="https://optraq.vercel.app"><img src="https://img.shields.io/badge/Live_App-optraq.vercel.app-3ECF8E?style=for-the-badge&logo=vercel&logoColor=white" alt="Live App"/></a>
  <a href="https://optraq.onrender.com/docs"><img src="https://img.shields.io/badge/API_Docs-FastAPI_Swagger-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="API Docs"/></a>
  <img src="https://img.shields.io/badge/Frontend-React_18_%2B_Vite_8-38BDF8?style=for-the-badge&logo=react&logoColor=white" alt="React 18 + Vite 8"/>
  <img src="https://img.shields.io/badge/Database-MongoDB_Atlas-47A248?style=for-the-badge&logo=mongodb&logoColor=white" alt="MongoDB Atlas"/>
  <img src="https://img.shields.io/badge/Sandbox-Docker_Rootless_Hardened-C084FC?style=for-the-badge&logo=docker&logoColor=white" alt="Docker Hardened"/>
  <img src="https://img.shields.io/badge/License-MIT-E8B84B?style=for-the-badge" alt="MIT License"/>
</p>

<p align="center">
  <a href="#why-optraq">Why OPTRAQ</a> ·
  <a href="#visual-showcase">Visual Showcase</a> ·
  <a href="#system-architecture">Architecture</a> ·
  <a href="#hybrid-synthesis-pipeline">Synthesis Pipeline</a> ·
  <a href="#feature-labs">Feature Labs</a> ·
  <a href="#security--sandbox-isolation">Security Sandbox</a> ·
  <a href="#api-reference">API</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#empirical-research--benchmarks">Research</a>
</p>

---

<a name="why-optraq"></a>
## Why OPTRAQ Is Not Just Another LLM Wrapper

Most code assistants act as thin pass-throughs to an external chat model — returning unverified suggestions, leaking hardcoded secrets, and failing silently when API keys are missing.

**OPTRAQ** combines **deterministic computer science engines** with **AST-grounded multi-provider synthesis** and **sandboxed differential verification**:

| Capability | Plain LLM Wrapper | OPTRAQ Hybrid Engineering Engine |
|---|---|---|
| **Static Intelligence** | None before prompt | Full Python/JS AST parser, SonarQube Cognitive Complexity, Cyclomatic Complexity, Halstead Metrics, Maintainability Index, Dead-Code & Call-Graph extraction (`complexity_engine.py`, `code_intelligence.py`) |
| **Offline / Key-Free Resilience** | Crashes or echoes stub | Executes deterministic AST pruning (`optraq_synthesizer.py`), singleton safety checks, bare-`except` hardening, hotspot diagnostics, and 7-axis Analysis / Bug / Refactor / Docs JSON synthesis |
| **Secret & Policy Gatekeeping** | Sends keys raw | Scans & redacts secrets at edge & at-rest (`secret_scanner.py`) and scores compliance against custom YAML/AST policy packs (`rules_engine.py`) |
| **Output Grounding** | Unstructured prose | Injects real AST metadata & static telemetry into provider prompts and attaches `optraq_verdict` before/after deltas |
| **Verification Proof** | "Trust me" code block | Runs original vs optimized implementations head-to-head in an isolated sandbox (`verification_engine.py`), proving stdout parity and runtime/memory deltas |

---

<a name="visual-showcase"></a>
## Visual Showcase

<table>
  <tr>
    <td align="center" width="50%">
      <img src="client/public/images/optraq_hero_apogee_demo_1791551710431.jpg" alt="OPTRAQ Performance Studio" width="100%"/>
      <br/>
      <sub><b>Peak Performance Studio</b> — Telemetry-first interface highlighting latency and throughput gains</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/landing_pipeline_clean.png" alt="OPTRAQ Four-Stage Proof Pipeline" width="100%"/>
      <br/>
      <sub><b>Four Stages, One Proof</b> — Sequential Analyze → Optimize → Verify → Trace workflow</sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="docs/assets/landing_proof_clean.png" alt="OPTRAQ Empirical Evidence Panel" width="82%"/>
      <br/>
      <sub><b>Measured, Not Promised</b> — Surface test evidence grounded in repository security, suite, and research runs</sub>
    </td>
  </tr>
</table>

---

<a name="system-architecture"></a>
## System Architecture

<p align="center">
  <img src="docs/assets/optraq-architecture.svg" alt="OPTRAQ Full-Stack System Architecture Blueprint" width="100%"/>
</p>

### Interactive Service & Data Topology

```mermaid
flowchart TB
    subgraph Client["Presentation Tier — React 18 · Vite 8 · Monaco · Pyodide (Vercel)"]
        UI["Studio & Feature Labs<br/>(/optimize, /analysis, /bug-detection, /debugging, /refactoring)"]
        Vis["Visualizer & Trace<br/>(/visualize, /review, /rules, /workbench)"]
        SecClient["Client Guardrails<br/>Secret Scanner + Dual Bearer & CSRF"]
    end

    subgraph Edge["API & Security Gateway — FastAPI · Uvicorn (Render)"]
        Auth["Auth & OAuth Boundary<br/>PyJWT + Google/GitHub OAuth + Trusted Proxy"]
        RL["Rate Limiter & Daily Quota<br/>Redis / In-Memory Bucket"]
        Vault["BYOK Key Vault<br/>Fernet AES-128-CBC + HMAC-SHA256"]
        Cache["Response Cache<br/>In-Memory Hot + MongoDB TTL"]
    end

    subgraph Core["OPTRAQ Synthesis Core — Deterministic CS + AI Hybrid"]
        direction LR
        Static["Pure CS Analyzers<br/>ast_analyzer · complexity_engine<br/>bug_scanner · rules_engine"]
        Synth["optraq_synthesizer.py<br/>Safe AST Optimizer · Verdict Scorer"]
        Router["Multi-Provider Router<br/>OpenAI · Claude · Gemini<br/>(Exp: DeepSeek · Grok) + SSE"]
    end

    subgraph Runtime["Proof Sandbox & Persistence"]
        Sandbox["verification_engine.py<br/>Docker (--network none, --read-only, 128MB)<br/>profiler + sys.settrace"]
        DB["MongoDB Atlas<br/>users · refresh_sessions · opt_sessions<br/>encrypted_api_keys · teams · ai_cache"]
        Exports["Report & Git Integrations<br/>PDF / HTML / Markdown · GitHub PR Diff"]
    end

    UI & Vis --> SecClient
    SecClient -->|"HTTPS JSON / SSE / WebSocket"| Auth
    Auth --> RL --> Cache
    Vault -.->|"Decrypted per-request BYOK"| Router
    Cache --> Static
    Static --> Synth
    Synth -->|"Telemetry-scaffolded prompt"| Router
    Router -->|"Live AI / Fallback AST"| Synth
    Synth -->|"Differential test & profile"| Sandbox
    Auth & Cache & Synth --> DB
    Synth --> Exports
```

<details>
<summary><strong>Explore Core Domain Data Model (ER Diagram)</strong></summary>

```mermaid
erDiagram
    USER ||--o{ REFRESH_SESSION : holds
    USER ||--o{ ENCRYPTED_API_KEY : owns
    USER ||--o{ OPT_SESSION : creates
    USER ||--o{ PROJECT : manages
    TEAM ||--o{ USER : includes
    PROJECT ||--o{ CUSTOM_RULE : enforces
    OPT_SESSION ||--o{ VERIFICATION_REPORT : attaches
    AI_CACHE_ENTRY }o--|| OPT_SESSION : accelerates

    USER {
        string id PK
        string email
        string name
        string oauth_provider
        datetime created_at
    }
    ENCRYPTED_API_KEY {
        string user_id FK
        string provider
        bytes fernet_ciphertext
        string key_fingerprint
    }
    OPT_SESSION {
        string id PK
        string user_id FK
        string language
        string task
        string provider_used
        dict optraq_verdict
        int tokens_in
        int tokens_out
    }
    VERIFICATION_REPORT {
        string engine
        boolean verified
        float speed_gain_pct
        float memory_gain_pct
        list proof_badges
    }
```

</details>

---

<a name="hybrid-synthesis-pipeline"></a>
## Hybrid Synthesis & Verification Pipeline

<p align="center">
  <img src="docs/assets/optraq-pipeline.svg" alt="OPTRAQ 5-Stage Hybrid Synthesis and Verification Pipeline" width="100%"/>
</p>

### Request Execution Flow (`/analyze-code`, `/analyze-code/stream`, `/intelligence/verify-optimization`)

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Developer
    participant FE as React Studio / Feature Lab
    participant API as FastAPI Gateway (/analyze-code)
    participant CS as Static Engines (AST/Complexity/Rules)
    participant AI as Multi-Provider Router / Fallback
    participant Box as Differential Sandbox

    Dev->>FE: Paste code + click Optimize / Scan / Analyze
    FE->>API: POST /intelligence/scan-secrets (client guardrail)
    par Parallel Telemetry & Synthesis
        FE->>API: POST /inspect-code & /analysis/complexity
        FE->>API: POST /analyze-code (or /analyze-code/stream SSE)
    end
    API->>API: Verify JWT/CSRF + Quota + Cache Lookup
    API->>CS: Extract AST, Halstead, Cognitive Complexity, Hotspots
    API->>AI: Send Telemetry-Grounded Prompt (or BYOK Key)
    alt Upstream Provider Responds
        AI-->>API: Structured Engineering Response + Code Block
    else Keys Missing / Rate-Limited / Offline Demo
        AI->>CS: Invoke optraq_synthesizer.synthesize_local_response()
        CS-->>API: AST-pruned code + Hotspot & Complexity Brief
    end
    API->>CS: Compute compute_optraq_verdict(before, after)
    API-->>FE: { optimized_code, result_text, optraq_verdict }
    FE-->>Dev: Render Engineering Delta, Code Diff, & Verdict
    opt Differential Verification Requested
        Dev->>FE: Click Verify / Compare Sandbox
        FE->>Box: Execute Original vs Optimized in Isolated Runtime
        Box-->>Dev: Stdout parity proof + Runtime ms / Peak KB delta
    end
```

---

<a name="security--sandbox-isolation"></a>
## Security & Sandbox Isolation

Unverified AI code can contain destructive payloads, infinite loops, memory bombs, or accidental credentials. OPTRAQ treats both user code and LLM output as untrusted at every boundary:

```mermaid
flowchart LR
    Input["Untrusted Source / AI Output"] --> Gate1["Edge Security<br/>PyJWT Cookie + Bearer · CSRF · Quota"]
    Gate1 --> Gate2["Secret Scanner<br/>Regex + Entropy Detection & [REDACTED_SECRET]"]
    Gate2 --> Gate3{"Execution Allowed?"}
    Gate3 -->|"Production + No Docker"| Deny["Fail-Closed 403<br/>Non-Docker Blocked"]
    Gate3 -->|"Docker Sandbox Enabled"| Container["Ephemeral Container<br/>--network none<br/>--read-only<br/>--user nobody<br/>--cap-drop=ALL<br/>no-new-privileges<br/>128MB + no swap<br/>--pids-limit=64"]
    Container --> Timeout["Timeout & Output Cap"]
    Timeout --> Proof["Differential Proof Panel<br/>Stdout Match · ms / KB Delta"]
```

### Verification State Machine

```mermaid
stateDiagram-v2
    [*] --> StaticInspection: inspect_code_quality + complexity_engine
    StaticInspection --> HybridSynthesis: AST telemetry attached
    HybridSynthesis --> AstValidation: Syntax & rule gate check
    AstValidation --> SandboxExecution: Docker / Isolated test harness
    SandboxExecution --> Verified: stdout parity across inputs & runtime OK
    SandboxExecution --> Unverified: stderr / mismatch / execution disabled
    Verified --> ExportArtifact: PDF · HTML · Markdown · GitHub PR
    Unverified --> AutoFixLoop: Feed traceback to debugger
    AutoFixLoop --> StaticInspection
```

### Execution-Engine Chaos & Escape Test Results (`server/tests/test_execution_chaos.py`, `test_sandbox_escape.py`)

| Attack / Fault Scenario | Security / Resource Control | Outcome |
|---|---|---|
| Infinite loop (`while True: pass`, 2 s limit) | Wall-clock process termination | **PASS** — cleanly killed, server healthy |
| Memory exhaustion (`200 MB bytearray`) | `--memory=128m` + `--memory-swap` cap | **PASS** — contained inside sandbox |
| Fork / PID bomb pressure | `--pids-limit=64` container policy | **PASS** — enforced structurally in Docker args |
| Arbitrary filesystem disk write | `--read-only` rootfs + `16 MB noexec /tmp` | **PASS** — write surface constrained |
| Malformed syntax (`def broken(:`) | Pre-exec parse & error capture | **PASS** — returns `ok: false` without crash |
| Sandbox escape payloads (`8` import/exfil vectors) | `_safe_import` + restricted builtins + Docker fail-closed prod gate | **PASS** — `12/12` escape & gate tests green |

---

<a name="feature-labs"></a>
## Feature Labs & Interactive Capabilities

| Module / Route | Purpose | Core Engines Invoked |
|---|---|---|
| **Optimization Studio** (`/optimize`) | Multi-mode code optimizer, SSE streaming (`tokens/sec`), multi-model compare, quick metrics & **OPTRAQ Engineering Delta** | `optraq_synthesizer`, `provider_service`, `streaming_service`, `verification_engine` |
| **Analysis Matrix** (`/analysis`) | 7-dimension quality audit (`Architecture`, `Performance`, `Security`, `Maintainability`, `Readability`, `Best Practices`, `Complexity`) | `inspect_code_quality`, `complexity_engine`, `rules_engine` |
| **Bug Detection Lab** (`/bug-detection`) | Compile-time, runtime, and logic flaw detector with severity priorities and policy violations | `bug_scanner`, `rules_engine`, `secret_scanner` |
| **Debugging Lab** (`/debugging`) | Root-cause traceback diagnostics, deterministic fixes, and in-browser Pyodide execution | `optraq_synthesizer`, `provider_service`, Pyodide Worker |
| **Refactoring Lab** (`/refactoring`) | Design pattern suggestions, dead-code elimination, and clean modular rewrites | `optraq_synthesizer`, `complexity_engine` |
| **Review Pipeline** (`/review`) | Staged static + security + AI verification pipeline ranked High-first | `review_pipeline` |
| **Visualizer & Tracer** (`/visualize`) | Line-by-line Python `sys.settrace` execution frames and complexity heatmaps | `trace_runner`, `complexity_engine` |
| **Project Workbench** (`/workspace`) | Multi-file workspace, GitHub repository browser, dependency graph & cycle detection | `project_analyzer`, `repo_scanner`, GitHub OAuth |
| **Rules Engine** (`/rules`) | Custom YAML rule packs with AST node/call/regex/metric matchers & compliance scoring | `rules_engine` |
| **Collaboration & Admin** (`/team`, `/admin`) | WebSocket pair sessions, shareable links, RBAC/audit dashboards, and BYOK API key management | `auth_routes`, `apikeys_routes`, `profile_routes`, `encryption` |

---

<a name="api-reference"></a>
## API Highlights

| Endpoint | Auth / Guard | Description |
|---|---|---|
| `POST /analyze-code` | Quota + Rate Limit | Unified AI + OPTRAQ deterministic synthesis endpoint returning code, explanation, and `optraq_verdict` |
| `POST /analyze-code/stream` | Quota + Rate Limit | Real-time Server-Sent Events (`start`, `chunk`, `done`, `error`) with cache replay & AST fallback |
| `POST /analyze-code/compare` | Auth + Quota | Parallel benchmark across OpenAI, Claude, and Gemini (plus experimental DeepSeek/Grok) |
| `POST /inspect-code` | Rate Limit | Deterministic zero-AI quality score, severity counts, quality gates, and rule compliance |
| `POST /analysis/complexity` | Rate Limit | Python AST + regex multi-language complexity report (Cyclomatic, Cognitive, Halstead, Dead Code, Call Graph) |
| `POST /intelligence/verify-optimization` | Authed + Exec Gate | Runs original vs optimized snippets to prove stdout match and runtime/memory improvement |
| `POST /intelligence/scan-secrets` / `/redact-secrets` | Public / Rate Limit | High-precision secret scanner and one-click `[REDACTED_SECRET]` sanitizer |
| `POST /intelligence/scan-repo` | Auth Optional | Multi-file health score, dependency cycles, and hotspot summary |
| `POST /intelligence/generate-tests` | Quota + Rate Limit | Generates `pytest` suites (with AST signature fallback when offline) |
| `POST /review/pipeline` | Auth + Rate Limit | Multi-stage analysis pipeline aggregating static, security, and optional AI stages |
| `POST /rules/evaluate` | Auth Optional | Evaluates code against built-in or user YAML rule packs |
| `POST /github/repos/{owner}/{repo}/apply-patch` | Authed + GitHub | Applies verified optimization diffs and opens GitHub Pull Requests |

---

<a name="empirical-research--benchmarks"></a>
## Empirical Research & Honest Feature Maturity

> [!NOTE]
> OPTRAQ documents both production-ready deterministic capabilities and experimental benchmarks transparently in [`RESEARCH.md`](RESEARCH.md) and [`ARCHITECTURE.md`](ARCHITECTURE.md).

- **Static vs Baseline Benchmark (`RESEARCH.md`, synthetic seed $n = 60$)**:
  - In-house static rules alone: Precision `0.56` · Recall `0.04` · F1 `0.08`
  - Combined static arm with Bandit baseline: Precision `0.71` · Recall `0.25` · F1 `0.37` (Security F1 `0.89`, $n = 12$)
- **Sandbox Escape Security Eval**: `12/12` escape payloads and production fail-closed container gates passing in `server/tests/test_sandbox_escape.py`.
- **Execution Chaos Suite**: `5/5` resource-exhaustion & fault-injection cases verified in `server/tests/test_execution_chaos.py`.
- **Feature Maturity Breakdown**:
  - **Production-Ready**: Static AST/complexity analysis, YAML Rules Engine, Secret Scanning & At-Rest Redaction, Docker Sandboxed Execution & Differential Proof, Auth (JWT/OAuth/CSRF), Fernet BYOK Vault, Quota/Rate Limits, PDF/HTML/Markdown Session Reports.
  - **Key-Dependent / Evolving**: Live multi-provider LLM comparison (uses deterministic OPTRAQ AST synthesis automatically when `ALLOW_FAKE_AI=1` and keys are absent), GitHub PR patch application, WebSocket collaborative editing.

---

<a name="quick-start"></a>
## Quick Start

### 1. Prerequisites

- **Python 3.12+** (tested on 3.13 / 3.14)
- **Node.js 20+ & npm**
- **MongoDB** (local instance or MongoDB Atlas URI)
- Optional: **Docker** (required for `USE_DOCKER_SANDBOX=1` in production) & **Redis**

### 2. Backend Setup (`server/`)

```powershell
git clone https://github.com/Akshat25-code/optraq.git
cd optraq/server
python -m venv .venv
.venv\Scripts\Activate.ps1      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create `server/.env`:

```env
MONGODB_URL=mongodb+srv://<user>:<password>@<cluster>.mongodb.net/ai_code_optimizer?retryWrites=true&w=majority
MONGODB_DB=ai_code_optimizer
JWT_SECRET_KEY=replace-with-at-least-32-random-characters
ALLOW_FAKE_AI=1
ENABLE_CODE_EXECUTION=0
USE_DOCKER_SANDBOX=0
```

Launch the FastAPI server:

```powershell
uvicorn main:app --reload --port 8001
```

### 3. Frontend Setup (`client/`)

```powershell
cd ../client
npm install
npm run dev
```

Open **`http://localhost:5173`** (or run both layers simultaneously from the repo root with `npm run dev` / `docker-compose up`).

### Key Environment Variables

| Variable | Default / Example | Purpose |
|---|---|---|
| `MONGODB_URL` | `mongodb://localhost:27017/...` | MongoDB / Atlas connection string |
| `MONGODB_DB` | `ai_code_optimizer` | Database name for sessions, keys, rules, and cache |
| `JWT_SECRET_KEY` | Strong 32+ char string | Signs access/refresh JWT tokens |
| `ALLOW_FAKE_AI` | `1` (dev) / `0` (strict prod) | Enables OPTRAQ deterministic AST/complexity synthesis fallback when AI keys fail or are omitted |
| `ENABLE_CODE_EXECUTION` | `0` | Enables sandboxed execution & differential comparison routes |
| `USE_DOCKER_SANDBOX` | `1` (prod mandatory) | Enforces rootless, read-only, network-disabled Docker containers |
| `REDIS_URL` | `redis://localhost:6379` | Distributed rate limiting & cache coordination |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` | Optional (supports BYOK) | External LLM provider credentials (also stored encrypted per-user in the API Key Vault) |
| `CORS_ORIGINS` | `https://optraq.vercel.app` | Comma-separated allowed frontend origins |
| `SKIP_MONGO_INIT` | `1` in unit tests | Skips database startup checks during isolated offline test runs |

---

## Repository Structure

```text
optraq/
├── client/                         # React 18 + Vite 8 + Tailwind + Monaco + Three.js frontend
│   ├── public/images/              # Verified marketing & demo visuals
│   └── src/
│       ├── components/             # Layout, CodeEditor, ProofPanel, ComplexityDashboard
│       ├── contexts/               # AuthContext, ThemeContext
│       ├── features/
│       │   ├── optimization/       # CodeOptimizerPro, useOptimizer, CodeResultPanel, Streaming
│       │   ├── analysis/           # AnalysisPage, BugDetectionPage, DebuggingPage
│       │   ├── review/             # Multi-stage ReviewPipeline & Findings UI
│       │   ├── rules/              # Custom YAML Rules Manager & Violations UI
│       │   ├── visualization/      # AlgorithmVisualizer & TraceRunner
│       │   └── workspace/          # Apogee/Ocean hero, ProjectDashboard, Collaborations
│       └── test/                   # Vitest + RTL component & contract test suites
├── server/                         # FastAPI Python backend
│   ├── api/                        # analysis_routes, streaming_routes, execution_routes, intelligence_routes, auth_routes...
│   ├── core/                       # config, ai_helpers, database, encryption, rate_limit
│   ├── models/                     # Pydantic v2 validation + language & task schemas
│   ├── services/
│   │   ├── ai/                     # provider_service, streaming_service, cache_service
│   │   ├── analysis/               # optraq_synthesizer, ast_analyzer, complexity_engine, code_intelligence, bug_scanner, rules_engine, secret_scanner, project_analyzer
│   │   ├── execution/              # verification_engine, sandbox_runner, performance_profiler, trace_runner
│   │   └── reports/                # PDF / HTML / Markdown session report builder
│   └── tests/                      # Pytest unit, integration, security escape, and chaos test suites
├── docs/                           # System assets (SVGs), DEMOS.md, DESIGN_SYSTEM.md, PRODUCTION_CHECKLIST.md
├── research/                       # Empirical static-vs-LLM ablation & complexity benchmark scripts
├── scripts/                        # Deterministic flagship demo scripts (demo_1..demo_4.ps1)
├── ARCHITECTURE.md                 # Layer responsibilities & core engineering invariants
└── RESEARCH.md                     # Research methodology, dataset, & reproducibility notes
```

---

## Quality Gates & Verification

```powershell
# Backend test suite (security, AST synthesis, complexity, chaos, integration)
cd server
$env:APP_ENV = "testing"; $env:ALLOW_FAKE_AI = "1"; $env:SKIP_MONGO_INIT = "1"
python -m pytest tests/ -q

# Frontend tests, lint & production bundle
cd ../client
npm run lint
npm test -- --run
npm run build
```

Runnable zero-key flagship demos live in [`scripts/`](scripts/) — see [`docs/DEMOS.md`](docs/DEMOS.md) for walkthroughs of `demo_1_inspect.ps1` through `demo_4_review.ps1`.

---

## License

Released under the **MIT License** — see [`LICENSE`](LICENSE) for full details.
