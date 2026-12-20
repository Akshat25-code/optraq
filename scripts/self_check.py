"""OPTRAQ deterministic self-check script for CI and local verification.

Runs OPTRAQ's static analysis, complexity, rules, secret-scanning, local AST
synthesis, and repository-scanning engines against both a deterministic test
fixture and OPTRAQ's own codebase, then verifies FastAPI endpoints in-process.
Exits non-zero if any output is empty or fails invariants.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER_DIR = ROOT / "server"
sys.path.insert(0, str(SERVER_DIR))

os.environ.setdefault("SKIP_MONGO_INIT", "1")
os.environ.setdefault("ALLOW_FAKE_AI", "1")
os.environ.setdefault("APP_ENV", "testing")
os.environ.setdefault("JWT_SECRET_KEY", "self-check-secret-key-for-ci-only")

from fastapi.testclient import TestClient
from main import app
from services.analysis.code_intelligence import inspect_code_quality
from services.analysis.complexity_engine import analyze_complexity
from services.analysis.optraq_synthesizer import synthesize_local_response
from services.analysis.repo_scanner import scan_repository
from services.analysis.rules_engine import RulesEngine

SAMPLE_FIXTURE = '''
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)


def find_duplicates(items):
    dups = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i] == items[j] and items[i] not in dups:
                dups.append(items[i])
    return dups
'''.strip()


def main() -> int:
    # 1. Inspect deterministic fixture
    inspect_res = inspect_code_quality(SAMPLE_FIXTURE, "python")
    assert inspect_res and "score" in inspect_res, "Empty inspect_code_quality output"
    assert inspect_res.get("findings"), "Expected static findings on fixture"

    # 2. Complexity report on fixture
    cx_res = analyze_complexity(SAMPLE_FIXTURE, "python")
    assert cx_res and cx_res.get("functions"), "Empty complexity_engine report"

    # 3. Custom rules engine check
    rules_engine = RulesEngine()
    all_rules = [r for pack in rules_engine.get_all_packs().values() for r in pack]
    assert all_rules, "Expected built-in rule packs"
    violations = rules_engine.evaluate(SAMPLE_FIXTURE, "python", all_rules)
    assert isinstance(violations, list), "RulesEngine.evaluate must return a list"

    # 4. Deterministic AST synthesis fallback
    synth_res = synthesize_local_response("optimize", "python", SAMPLE_FIXTURE, "self-check")
    assert synth_res and synth_res.get("result_text"), "Empty synthesizer output"

    # 5. Repository scan against OPTRAQ's own static analysis directory
    analysis_dir = SERVER_DIR / "services" / "analysis"
    repo_files = [
        {
            "path": f"services/analysis/{p.name}",
            "content": p.read_text(encoding="utf-8", errors="replace"),
        }
        for p in sorted(analysis_dir.glob("*.py"))
    ]
    assert repo_files, "No analysis modules found for self-scan"
    repo_scan = scan_repository(repo_files)
    assert repo_scan.get("summary", {}).get("file_count", 0) == len(repo_files)

    # 6. FastAPI endpoint smoke check
    with TestClient(app) as client:
        r_health = client.get("/health")
        assert r_health.status_code == 200, r_health.text
        r_inspect = client.post("/inspect-code", json={"code": SAMPLE_FIXTURE, "language": "python"})
        assert r_inspect.status_code == 200, r_inspect.text
        inspect_json = r_inspect.json()
        assert inspect_json.get("score") is not None

    summary = {
        "self_check": "ok",
        "fixture_score": inspect_res["score"],
        "fixture_findings": len(inspect_res["findings"]),
        "fixture_functions": len(cx_res["functions"]),
        "repo_files_scanned": repo_scan["summary"]["file_count"],
        "repo_health_score": repo_scan["summary"]["health_score"],
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
