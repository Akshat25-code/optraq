"""Comprehensive critical-path tests for services/analysis/* modules."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from services.analysis.ast_analyzer import analyze_python_ast
from services.analysis.bug_scanner import _get_line, scan_javascript, scan_python, to_json
from services.analysis.code_intelligence import inspect_code_quality
from services.analysis.complexity_engine import analyze_complexity
from services.analysis.optraq_synthesizer import (
    _prune_unused_safe_imports,
    _replace_none_equality_outside_strings,
    apply_deterministic_optimizations,
    synthesize_local_response,
)
from services.analysis.project_analyzer import (
    aggregate_metrics,
    build_dependency_graph,
    detect_language,
    impact_of,
    index_files,
)
from services.analysis.repo_importer import (
    _parse_gitignore,
    _should_skip,
    compress_file_context,
    compress_js_ts,
    compress_python,
    process_imported_repo,
    read_local_directory,
)
from services.analysis.repo_scanner import scan_repository
from services.analysis.review_pipeline import (
    AIReviewStage,
    AggregationStage,
    Finding,
    PerformanceStage,
    ReviewPipeline,
    SecurityScanStage,
    Stage,
    StaticAnalysisStage,
)


def test_ast_analyzer_full_and_invalid():
    code = '''"""Module doc."""
import os
from math import sqrt

class Calculator:
    def add(self, a, b):
        if a > 0 and b > 0:
            return a + b
        return 0

async def fetch(url):
    return url
'''
    import json
    parsed = json.loads(analyze_python_ast(code))
    assert parsed["docstrings_present"] is True
    assert parsed["classes"][0]["name"] == "Calculator"
    assert "add" in parsed["classes"][0]["methods"]
    assert "os" in parsed["imports"]
    assert "math" in parsed["imports"]
    assert any(f["is_async"] for f in parsed["functions"])
    assert analyze_python_ast("def broken(:") == ""


def test_bug_scanner_edge_cases():
    assert _get_line("a\nb", None) is None
    assert _get_line("a\nb", 99) is None

    bad_syntax = scan_python("def broken(:\n  pass")
    assert bad_syntax["summary"]["Critical"] == 1
    assert "compile_time_errors" in to_json(bad_syntax)

    risky = """
x = 10 / 0
try:
    y = 1
except:
    pass
while True:
    z = 1
"""
    rep = scan_python(risky)
    assert rep["summary"]["High"] >= 2
    assert rep["summary"]["Medium"] >= 1
    assert len(rep["top_priorities"]) <= 3

    js_rep = scan_javascript("// comment\nconst a = 1\nif (a) {\n  return a;\n}\n")
    assert js_rep["summary"]["Low"] == 1


def test_complexity_engine_deep_branches_and_non_python():
    complex_py = '''
import unused_mod

def empty_fn():
    pass

async def nested_monster(a, b, c):
    total = 0
    fn = lambda x: x + 1 if x > 0 else 0
    try:
        if a and b or c:
            for i in range(10):
                if i > 2:
                    for j in range(5):
                        total += fn(j)
    except Exception:
        total = -1
    def inner():
        return total
    return inner()

def long_uncommented_fn(x):
    # single comment
''' + "\n".join(f"    x += {i}" for i in range(85)) + "\n    return x\n"

    def_res = analyze_complexity(complex_py, "python")
    assert def_res["functions"]
    assert def_res["dead_code"]
    assert def_res["recommendations"]
    assert def_res["grade"] in ("A", "B", "C", "D", "F")

    syn_err = analyze_complexity("def x(:", "python")
    assert syn_err["grade"] == "F"

    for lang, snippet in [
        ("javascript", "function f(x) { if (x) { return x; } }"),
        ("java", "public int add(int a) { return a; }"),
        ("go", "func add(a int) int { return a }"),
        ("rust", "fn add(a: i32) -> i32 { a }"),
        ("ruby", "def add(a)\n  a\nend"),
    ]:
        out = analyze_complexity(snippet, lang)
        assert out["language"] == lang


def test_optraq_synthesizer_optimizations_and_tasks():
    assert _prune_unused_safe_imports("def broken(:")[1] == []
    assert _prune_unused_safe_imports("__all__ = ['os']\nimport os\n")[1] == []

    code_imports = "import json\nimport os\nfrom math import sqrt\nprint(os.getcwd())\n"
    pruned, names = _prune_unused_safe_imports(code_imports)
    assert "json" in names and "sqrt" in names and "os" not in names

    code_none = 's = "x == None"\nif x == None and y != None:\n    pass\n'
    fixed_none, cnt = _replace_none_equality_outside_strings(code_none)
    assert cnt == 2
    assert '"x == None"' in fixed_none
    assert "x is None" in fixed_none

    raw = "import json\nif x == None:\n    for i in range(0, 5):\n        try:\n            pass\n        except:\n            pass\n"
    opt, notes = apply_deterministic_optimizations(raw, "python", "optimization")
    assert "is None" in opt
    assert "range(5)" in opt
    assert "except Exception:" in opt
    assert len(notes) >= 3

    for task in ("optimization", "bug_detection", "analysis", "documentation", "refactoring", "debugging"):
        res = synthesize_local_response(task, "python", raw, "reason")
        assert res["result_text"]
        assert "optraq_verdict" in res

    js_res = synthesize_local_response("bug_detection", "javascript", "const a = 1\n", "reason")
    assert js_res["result_text"]


def test_repo_importer_compression_and_walk(tmp_path):
    (tmp_path / ".gitignore").write_text("*.tmp\n# comment\nignored_dir\n", encoding="utf-8")
    (tmp_path / "app.py").write_text("class Svc:\n    async def run(self, x):\n        return x\n", encoding="utf-8")
    (tmp_path / "ui.js").write_text("export function render(a) { return a; }\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("\n".join(f"Line {i}" for i in range(30)), encoding="utf-8")
    (tmp_path / "skip.tmp").write_text("temp", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text("ignored", encoding="utf-8")

    patterns = _parse_gitignore(str(tmp_path / ".gitignore"))
    assert "*.tmp" in patterns
    assert _should_skip("x.tmp", patterns) is True
    assert _should_skip("a.png", []) is True
    assert "class Svc:" in compress_python((tmp_path / "app.py").read_text(encoding="utf-8"))
    assert "broken" in compress_python("def broken(:") or compress_python("def broken(:") == ""
    assert "export function render" in compress_js_ts((tmp_path / "ui.js").read_text(encoding="utf-8"))
    assert "... (omitted)" in compress_file_context("README.md", "line1\nline2")

    files = read_local_directory(str(tmp_path))
    paths = {f["path"] for f in files}
    assert {"app.py", "ui.js", "README.md"}.issubset(paths)
    assert "skip.tmp" not in paths

    compressed = process_imported_repo(files, compress=True)
    raw_bundle = process_imported_repo(files, compress=False)
    assert compressed["file_count"] == len(files)
    assert raw_bundle["total_compressed_lines"] >= compressed["total_compressed_lines"]


def test_repo_scanner_and_project_analyzer_and_code_intelligence():
    dup_block = "\n".join(f"x_{i} = {i} * 2" for i in range(8))
    files = [
        {"path": "a.py", "content": f"{dup_block}\nAPI_KEY = 'sk-test-secret-12345678'\n"},
        {"path": "b.py", "content": f"{dup_block}\ndef ok():\n    return 1\n"},
        {"path": "test_b.py", "content": "def test_ok():\n    assert True\n"},
    ]
    scan = scan_repository(files)
    assert scan["summary"]["file_count"] == 3
    assert scan["issues"]["duplicated_blocks"]
    assert scan["issues"]["possible_secrets"]

    indexed = index_files(files)
    assert indexed["total_files"] == 3
    graph = build_dependency_graph(files)
    metrics = aggregate_metrics(files)
    assert metrics["total_files"] == 3
    assert detect_language("x.rs") == "rust"
    assert isinstance(impact_of("a.py", graph["reverse_graph"]), list)

    # Multi-language dependency resolution (Java, C/C++, Go) & complex quality inspection
    poly_files = [
        {"path": "com/example/App.java", "content": "import com.example.Helper;\nclass App {}\n"},
        {"path": "com/example/Helper.java", "content": "class Helper {}\n"},
        {"path": "src/main.c", "content": '#include "hdr.h"\nint main(){return 0;}\n'},
        {"path": "src/hdr.h", "content": "int helper();\n"},
        {"path": "pkg/main.go", "content": 'import "fmt"\nfunc main(){}\n'},
    ]
    poly_graph = build_dependency_graph(poly_files)
    assert "com/example/Helper.java" in poly_graph["graph"]["com/example/App.java"]

    long_fn = (
        "import subprocess\n"
        "def huge_fn(x):\n"
        "    subprocess.run('echo hi', shell=True)\n"
        "    for a in range(2):\n"
        "        for b in range(2):\n"
        "            for c in range(2):\n"
        "                pass\n"
        + "\n".join(f"    if x == {i}: return {i}" for i in range(12))
        + "\n"
        + "\n".join(f"    y_{i} = {i}" for i in range(55))
        + "\n    return 0\n"
    )
    qi_long = inspect_code_quality(long_fn, "python", optimized_code="def huge_fn(x):\n    return x\n")
    assert qi_long["findings"]
    assert inspect_code_quality("def broken(:", "python")["metrics"]["syntax_valid"] is False
    js_sec = inspect_code_quality("eval(x); el.innerHTML = x; localStorage.getItem('token');", "javascript")
    assert any(f["category"] == "security" for f in js_sec["findings"])

    qi_js = inspect_code_quality("for (var i = 0; i < 5; i++) { for (var j = 0; j < 5; j++) { console.log(i) } }", "javascript")
    assert qi_js["language"] == "javascript"


@pytest.mark.asyncio
async def test_review_pipeline_all_stages():
    with pytest.raises(NotImplementedError):
        await Stage().execute("x = 1", "python")

    bad_py = "def broken(:\n"
    assert await StaticAnalysisStage().execute(bad_py, "python") == []
    assert await StaticAnalysisStage().execute("const x = 1;", "javascript") == []

    # High cyclomatic complexity > 20 + dead code
    branches = "\n".join(f"    if x == {i}: return {i}" for i in range(22))
    high_cc = f"def unused_helper():\n    return 1\n\ndef big(x):\n{branches}\n    return 0\n"
    static_findings = await StaticAnalysisStage().execute(high_cc, "python")
    assert any(f.severity == "High" for f in static_findings)
    assert any(f.category == "dead_code" for f in static_findings)

    sec_findings = await SecurityScanStage().execute("x = 1 / 0\nwhile True:\n    pass\n", "python")
    assert sec_findings

    perf_code = "for i in range(10):\n    for j in range(10):\n        print(i, j)\n"
    perf_findings = await PerformanceStage().execute(perf_code, "python")
    assert perf_findings

    fake_ai_json = '```json\n[{"category": "logic", "severity": "Critical", "line": 2, "message": "Null deref", "autofix": "Check None"}]\n```'
    with patch("services.analysis.review_pipeline.ask_ai", new=AsyncMock(return_value=("openai", fake_ai_json, 10, 20))):
        ai_findings = await AIReviewStage().execute("x = None", "python", prior_findings=static_findings)
        assert len(ai_findings) == 1
        assert ai_findings[0].severity == "Critical"

    # Aggregation merges matching (line, category) and keeps highest severity
    f1 = Finding(stage="S1", category="logic", severity="Low", confidence=0.5, line=10, message="m1")
    f2 = Finding(stage="S2", category="logic", severity="High", confidence=0.8, line=10, message="m2")
    agg = AggregationStage().execute([f1, f2])
    assert len(agg) == 1
    assert agg[0].severity == "High"
    assert agg[0].confidence > 0.8

    with patch("services.analysis.review_pipeline.ask_ai", new=AsyncMock(return_value=("openai", fake_ai_json, 10, 20))):
        pipe = ReviewPipeline(session_id="sess-1")
        out = await pipe.run(perf_code, "python", skip_ai=False)
        assert out["total_findings"] >= 1
        assert "ranked_findings" in out
