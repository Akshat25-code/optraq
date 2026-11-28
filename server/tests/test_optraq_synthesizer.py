"""Unit tests for OPTRAQ deterministic AST synthesizer and hybrid verdicts."""
import json
from services.analysis.optraq_synthesizer import synthesize_local_response, compute_optraq_verdict
from core.ai_helpers import format_analyze_response


SAMPLE_SA = """import math
import random

class SimulatedAnnealing:
    def __init__(self, initial_temp=100):
        self.temp = initial_temp
        if self.temp == None:
            self.temp = 1

    def run(self, n):
        total = 0
        for i in range(0, n):
            total += random.randint(1, 5)
        return total
"""


def test_synthesizer_optimization_preserves_dunders_and_improves_ast():
    res = synthesize_local_response("optimization", "Python", SAMPLE_SA, "keys-missing")
    assert res["provider_used"] == "optraq-ast-keys-missing"
    assert "[DEV FAKE]" not in res["result_text"]
    assert "### OPTRAQ Engineering Verdict" in res["result_text"]
    assert "def __init__" in res["optimized_code"]
    assert "import math" not in res["optimized_code"]
    assert "import random" in res["optimized_code"]
    assert "self.temp is None" in res["optimized_code"]
    assert "range(n)" in res["optimized_code"]
    verdict = res["optraq_verdict"]
    assert verdict is not None
    assert verdict["mode"] == "deterministic-ast"
    assert any(h["name"] == "__init__" for h in verdict["hotspots"])


def test_synthesizer_structured_json_tasks():
    for task_name in ("analysis", "bug_detection", "refactoring", "documentation"):
        res = synthesize_local_response(task_name, "Python", SAMPLE_SA, "keys-missing")
        parsed = json.loads(res["result_text"])
        assert isinstance(parsed, dict)
        if task_name == "analysis":
            assert "overall_score" in parsed and "detailed_scores" in parsed
        elif task_name == "bug_detection":
            assert "summary" in parsed and "top_priorities" in parsed
        elif task_name == "refactoring":
            assert "refactored_code" in parsed and "changes" in parsed
        elif task_name == "documentation":
            assert any(fn["name"] == "__init__" for fn in parsed["functions"])


def test_hybrid_verdict_enrichment_on_live_ai():
    out = format_analyze_response(
        "openai",
        "### OPTRAQ Engineering Verdict\nGood\n\n```python\ndef fast(x):\n    return x\n```\n",
        120,
        64,
        code="def slow(x):\n    return x\n",
        language="Python",
        task="optimization",
    )
    assert out["optraq_verdict"]["mode"] == "hybrid-ast-ai"
    assert out["optraq_verdict"]["provider_used"] == "openai"
    assert out["optraq_verdict"]["score_after"] >= 0

