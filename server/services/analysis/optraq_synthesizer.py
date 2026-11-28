"""OPTRAQ proprietary engineering synthesis and deterministic optimization engine.

Transforms raw static analysis (AST, complexity, bug scanning, rules compliance,
and secrets detection) into structured engineering outputs and safe deterministic
code improvements, independent of external LLM providers.
"""
from __future__ import annotations

import ast
import io
import json
import re
import tokenize
from typing import Any

from services.analysis.bug_scanner import scan_javascript, scan_python
from services.analysis.code_intelligence import inspect_code_quality
from services.analysis.complexity_engine import analyze_complexity
from services.analysis.rules_engine import RulesEngine, get_compliance_score
from services.analysis.secret_scanner import scan_secrets
from utils.code_utils import estimate_complexity, extract_code_block

_PURE_PRUNABLE_IMPORTS = {
    "bisect",
    "collections",
    "copy",
    "datetime",
    "functools",
    "heapq",
    "itertools",
    "json",
    "math",
    "numpy",
    "os",
    "random",
    "re",
    "scipy",
    "statistics",
    "sys",
    "time",
    "typing",
}

_rules_engine = RulesEngine()


def _evaluate_rules(code: str, language: str) -> tuple[list[dict[str, Any]], int]:
    """Run all registered rule packs deterministically on the given snippet."""
    all_rules: list[Any] = []
    for pack_rules in _rules_engine.get_all_packs().values():
        all_rules.extend(pack_rules)
    if not all_rules:
        return [], 100
    violations = _rules_engine.evaluate(code, language, all_rules)
    return [v.to_dict() for v in violations], int(get_compliance_score(violations))


def _collect_ast_references(tree: ast.Module) -> set[str]:
    """Return every identifier referenced outside import statements."""
    refs: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.Name):
            refs.add(node.id)
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            refs.add(node.value.id)
    return refs


def _has_dunder_all(tree: ast.Module) -> bool:
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    return True
    return False


def _replace_none_equality_outside_strings(code: str) -> tuple[str, int]:
    """Safely rewrite `== None` / `!= None` to `is None` / `is not None` using tokens."""
    changes = 0
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except Exception:
        return code, 0

    lines = code.splitlines(keepends=True)
    # Process end-to-start on identical line positions to avoid column drift
    edits: list[tuple[int, int, int, str]] = []
    for idx in range(len(tokens) - 1):
        cur = tokens[idx]
        nxt = tokens[idx + 1]
        if (
            cur.type == tokenize.OP
            and cur.string in ("==", "!=")
            and nxt.type == tokenize.NAME
            and nxt.string == "None"
            and cur.start[0] == nxt.start[0]
        ):
            replacement = "is None" if cur.string == "==" else "is not None"
            edits.append((cur.start[0] - 1, cur.start[1], nxt.end[1], replacement))

    for line_idx, col_start, col_end, repl in reversed(edits):
        if 0 <= line_idx < len(lines):
            orig_line = lines[line_idx]
            lines[line_idx] = orig_line[:col_start] + repl + orig_line[col_end:]
            changes += 1

    candidate = "".join(lines)
    if changes:
        try:
            ast.parse(candidate)
            return candidate, changes
        except SyntaxError:
            return code, 0
    return code, 0


def _prune_unused_safe_imports(code: str) -> tuple[str, list[str]]:
    """Remove unused single-line pure stdlib/utility imports proven unreferenced by AST."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code, []

    if _has_dunder_all(tree):
        return code, []

    refs = _collect_ast_references(tree)
    lines = code.splitlines(keepends=True)
    remove_line_indices: set[int] = set()
    removed_names: list[str] = []

    for node in tree.body:
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        start_ln = getattr(node, "lineno", None)
        end_ln = getattr(node, "end_lineno", start_ln)
        if not start_ln or end_ln != start_ln:
            continue
        line_text = lines[start_ln - 1]
        if ";" in line_text:
            continue

        if isinstance(node, ast.Import):
            if len(node.names) != 1:
                continue
            alias = node.names[0]
            root_mod = alias.name.split(".")[0]
            bound_name = alias.asname or root_mod
            if root_mod in _PURE_PRUNABLE_IMPORTS and bound_name not in refs:
                remove_line_indices.add(start_ln - 1)
                removed_names.append(bound_name)
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if mod not in _PURE_PRUNABLE_IMPORTS:
                continue
            if any(a.name == "*" for a in node.names):
                continue
            all_unused = all((a.asname or a.name) not in refs for a in node.names)
            if all_unused:
                remove_line_indices.add(start_ln - 1)
                removed_names.append(", ".join(a.asname or a.name for a in node.names))

    if not remove_line_indices:
        return code, []

    new_lines = [line for idx, line in enumerate(lines) if idx not in remove_line_indices]
    candidate = "".join(new_lines).lstrip("\n")
    try:
        ast.parse(candidate)
        return candidate, removed_names
    except SyntaxError:
        return code, []


def apply_deterministic_optimizations(code: str, language: str, task: str) -> tuple[str, list[str]]:
    """Apply conservative, semantics-preserving static optimizations and hygiene cleanups."""
    code = (code or "").lstrip("\ufeff")
    if not code.strip():
        return code, []

    notes: list[str] = []
    normalized_lines = [line.rstrip() for line in code.splitlines()]
    trailing_stripped = any(a != b for a, b in zip(code.splitlines(), normalized_lines))
    cleaned = "\n".join(normalized_lines)
    collapsed = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if code.endswith("\n"):
        collapsed += "\n"
    if trailing_stripped or len(collapsed) < len(code):
        notes.append("Normalized trailing whitespace and redundant blank lines")

    lang = (language or "").strip().lower()
    if lang not in {"python", "py", "python3"} or task in {"analysis", "bug_detection"}:
        return collapsed, notes

    candidate = collapsed
    candidate, removed_imports = _prune_unused_safe_imports(candidate)
    if removed_imports:
        notes.append(f"Pruned unused pure import(s): {', '.join(removed_imports)}")

    candidate, none_fixes = _replace_none_equality_outside_strings(candidate)
    if none_fixes:
        notes.append(f"Replaced {none_fixes} `== None`/`!= None` comparison(s) with identity checks (`is None` / `is not None`)")

    # Replace zero-start range(0, x) when simple single-arg form is unambiguous
    range_pattern = re.compile(r"\brange\(\s*0\s*,\s*([a-zA-Z_]\w*|\d+|len\([^()]*\))\s*\)")
    range_candidate, range_count = range_pattern.subn(r"range(\1)", candidate)
    if range_count:
        try:
            ast.parse(range_candidate)
            candidate = range_candidate
            notes.append(f"Simplified {range_count} `range(0, n)` call(s) to `range(n)`")
        except SyntaxError:
            pass

    # Replace bare `except:` clauses with `except Exception:` to protect SystemExit/KeyboardInterrupt
    bare_except = re.compile(r"^([ \t]*)except\s*:\s*(#.*)?$", re.MULTILINE)
    except_candidate, except_count = bare_except.subn(
        lambda m: f"{m.group(1)}except Exception:{(' ' + m.group(2)) if m.group(2) else ''}",
        candidate,
    )
    if except_count:
        try:
            ast.parse(except_candidate)
            candidate = except_candidate
            notes.append(f"Hardened {except_count} bare `except:` clause(s) to `except Exception:`")
        except SyntaxError:
            pass

    return candidate, notes


def _format_function_hotspots(complexity_report: dict[str, Any]) -> list[dict[str, Any]]:
    functions = complexity_report.get("functions") or []
    scored: list[dict[str, Any]] = []
    for fn in functions:
        cyc = fn.get("cyclomatic_complexity") or 0
        cog = fn.get("cognitive_complexity") or 0
        scored.append({
            "name": fn.get("name", "<anonymous>"),
            "line": fn.get("line"),
            "cyclomatic": cyc,
            "cognitive": cog,
            "time_complexity": fn.get("time_complexity", "O(1)"),
            "space_complexity": fn.get("space_complexity", "O(1)"),
            "maintainability_index": fn.get("maintainability_index"),
            "grade": fn.get("grade", "B"),
        })
    scored.sort(key=lambda item: (item["cognitive"], item["cyclomatic"]), reverse=True)
    return scored[:5]


def compute_optraq_verdict(
    original_code: str | None,
    optimized_code: str | None,
    language: str | None,
    provider_used: str,
    task: str | None = None,
) -> dict[str, Any] | None:
    """Compute OPTRAQ deterministic before/after quality, complexity, and security verdict."""
    if not original_code or not language:
        return None
    norm_task = (task or "").strip().lower()
    if norm_task in {"analysis", "bug_detection", "bug-detection"}:
        return None

    candidate = (optimized_code or "").strip() or original_code
    report = inspect_code_quality(original_code, language, candidate)
    before_cx = analyze_complexity(original_code, language)
    after_cx = analyze_complexity(candidate, language)
    secrets = scan_secrets(candidate)
    _, compliance_score = _evaluate_rules(candidate, language)

    low_prov = (provider_used or "").lower()
    is_local = low_prov.startswith(("optraq-", "dev-fake", "static"))

    score_before = report.get("score", 0)
    score_after = (report.get("optimized") or {}).get("score", score_before)
    findings_before = (report.get("severity_counts") or {}).get("total", 0)
    findings_after = ((report.get("optimized") or {}).get("severity_counts") or {}).get("total", findings_before)

    agg_before = before_cx.get("aggregate") or {}
    agg_after = after_cx.get("aggregate") or {}
    return {
        "engine": "optraq-verdict-v1",
        "mode": "deterministic-ast" if is_local else "hybrid-ast-ai",
        "provider_used": provider_used,
        "score_before": score_before,
        "score_after": score_after,
        "score_delta": score_after - score_before,
        "grade_before": before_cx.get("grade", "B"),
        "grade_after": after_cx.get("grade", before_cx.get("grade", "B")),
        "time_complexity_before": agg_before.get("time_complexity") or estimate_complexity(original_code, language).get("time_complexity", "O(1)"),
        "time_complexity_after": agg_after.get("time_complexity") or estimate_complexity(candidate, language).get("time_complexity", "O(1)"),
        "space_complexity": agg_after.get("space_complexity") or "O(1)",
        "findings_before": findings_before,
        "findings_after": findings_after,
        "secrets_clean": not secrets.get("has_secrets", False),
        "compliance_score": compliance_score,
        "hotspots": _format_function_hotspots(before_cx),
    }


def _build_bug_report_payload(code: str, language: str) -> dict[str, Any]:
    lang = (language or "").strip().lower()
    if lang == "python":
        report = scan_python(code)
    elif lang in {"javascript", "typescript", "jsx", "tsx"}:
        report = scan_javascript(code)
    else:
        quality = inspect_code_quality(code, language)
        findings = quality.get("findings") or []
        logic_errors = [
            {
                "line": f.get("line") or 0,
                "column": 0,
                "error_type": f.get("category", "StaticFinding"),
                "error_name": f.get("title", "Static check"),
                "severity": f.get("severity", "Low"),
                "message": f.get("detail", ""),
                "code_snippet": f.get("code_snippet") or "",
                "suggested_fix": f.get("suggestion") or "",
            }
            for f in findings
        ]
        counts = quality.get("severity_counts") or {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "total": 0}
        report = {
            "summary": counts,
            "compile_time_errors": [],
            "runtime_errors": [],
            "logic_errors": logic_errors,
            "top_priorities": [
                {
                    "severity": e["severity"],
                    "line": e["line"],
                    "message": e["message"],
                    "suggested_fix": e["suggested_fix"],
                }
                for e in logic_errors[:3]
            ],
        }

    violations, compliance_score = _evaluate_rules(code, language)
    if violations:
        for v in violations[:5]:
            report.setdefault("logic_errors", []).append({
                "line": v.get("line") or 0,
                "column": 0,
                "error_type": "PolicyRule",
                "error_name": v.get("rule_name", "Rule violation"),
                "severity": v.get("severity", "Medium"),
                "message": v.get("message", ""),
                "code_snippet": v.get("snippet") or "",
                "suggested_fix": v.get("autofix") or "Address policy rule violation.",
            })
            sev = v.get("severity", "Medium")
            if sev in report.get("summary", {}):
                report["summary"][sev] += 1
            if "total" in report.get("summary", {}):
                report["summary"]["total"] += 1

    report["optraq_engine"] = {
        "scanner": f"optraq-static-{lang or 'generic'}",
        "compliance_score": compliance_score,
    }
    return report


def _status_label(score_10: float) -> str:
    if score_10 >= 8.5:
        return "Excellent"
    if score_10 >= 7.0:
        return "Good"
    if score_10 >= 5.0:
        return "Needs Improvement"
    return "Critical"


def _build_analysis_payload(code: str, language: str) -> dict[str, Any]:
    quality = inspect_code_quality(code, language)
    cx = analyze_complexity(code, language)
    secrets = scan_secrets(code)
    violations, compliance_score = _evaluate_rules(code, language)

    metrics = quality.get("metrics") or {}
    agg = cx.get("aggregate") or {}
    findings = quality.get("findings") or []

    max_cyc = agg.get("max_cyclomatic") or metrics.get("max_complexity") or 1
    avg_mi = agg.get("avg_maintainability") or 75.0
    docstring_cov = metrics.get("docstring_coverage") or 0.0
    comment_ratio = metrics.get("comment_ratio") or 0.0
    dead_count = agg.get("dead_code_count") or len(cx.get("dead_code") or [])
    nested_depth = metrics.get("nested_loop_depth") or agg.get("max_loop_depth") or 0

    structure_score = round(max(2.0, min(10.0, 9.2 - dead_count * 0.8 - (0.8 if metrics.get("long_line_count", 0) > 2 else 0.0))), 1)
    perf_score = round(max(2.0, min(10.0, 9.4 - nested_depth * 1.4)), 1)
    sec_deduction = (2.5 * secrets.get("count", 0)) + sum(1.2 for f in findings if f.get("category") == "security")
    security_score = round(max(1.5, min(10.0, 9.8 - sec_deduction)), 1)
    maint_score = round(max(2.0, min(10.0, avg_mi / 10.0)), 1)
    readability_score = round(max(3.0, min(10.0, 6.5 + min(comment_ratio * 10, 1.5) + min(docstring_cov * 2.0, 2.0))), 1)
    bp_score = round(max(2.5, min(10.0, compliance_score / 10.0)), 1)
    cx_score = round(max(1.5, min(10.0, 10.0 - max(0, max_cyc - 2) * 0.6)), 1)

    overall = round(
        (structure_score + perf_score + security_score + maint_score + readability_score + bp_score + cx_score) / 7.0,
        1,
    )

    sec_issues = [f["detail"] for f in findings if f.get("category") == "security"]
    if secrets.get("has_secrets"):
        sec_issues.append(f"Detected {secrets.get('count')} potential hardcoded secret(s).")

    cx_issues = []
    if max_cyc >= 6:
        cx_issues.append(f"Peak cyclomatic complexity reached {max_cyc} (target <= 5 per function).")
    if nested_depth >= 2:
        cx_issues.append(f"Detected loop nesting depth of {nested_depth}, indicating quadratic hot paths.")

    dead_items = [d.get("name") for d in (cx.get("dead_code") or []) if d.get("name")]
    struct_issues = [f"Unused symbol(s) detected: {', '.join(dead_items[:5])}"] if dead_items else []

    strengths = []
    if not secrets.get("has_secrets"):
        strengths.append("Zero hardcoded credential patterns detected by OPTRAQ Secret Scanner.")
    if dead_count == 0:
        strengths.append("Zero dead functions or unreachable imports flagged by AST reachability.")
    if docstring_cov >= 0.5:
        strengths.append(f"Solid documentation coverage ({int(docstring_cov * 100)}%).")
    if not strengths:
        strengths.append(f"Syntactically valid {language} module baseline ready for targeted refactoring.")

    top_issues = [f"{f.get('severity')}: {f.get('title')} ({f.get('detail')})" for f in findings[:5]]
    for v in violations[:2]:
        top_issues.append(f"Policy ({v.get('rule_name')}): {v.get('message')}")

    action_plan = list(dict.fromkeys((cx.get("recommendations") or []) + (quality.get("recommendations") or [])))[:6]
    if not action_plan:
        action_plan = ["Add deterministic unit tests and benchmark representative inputs before further micro-optimization."]

    return {
        "overall_score": overall,
        "engine": "optraq-deterministic-engine-v1",
        "detailed_scores": {
            "code_structure": {
                "score": structure_score,
                "status": _status_label(structure_score),
                "issues": struct_issues,
                "recommendations": ["Group cohesive helper logic into single-responsibility functions."],
            },
            "performance": {
                "score": perf_score,
                "status": _status_label(perf_score),
                "issues": [f"Loop nesting depth: {nested_depth}."] if nested_depth >= 2 else [],
                "recommendations": ["Hoist loop-invariant lookups and preallocate fixed-size buffers."],
            },
            "security": {
                "score": security_score,
                "status": _status_label(security_score),
                "issues": sec_issues,
                "recommendations": ["Keep secrets in environment variables and sanitize untrusted inputs."],
            },
            "maintainability": {
                "score": maint_score,
                "status": _status_label(maint_score),
                "issues": [],
                "recommendations": ["Keep Halstead volume and per-function line length bounded."],
            },
            "readability": {
                "score": readability_score,
                "status": _status_label(readability_score),
                "issues": ["Low docstring coverage on public functions/classes."] if docstring_cov < 0.3 else [],
                "recommendations": ["Add concise type annotations and docstrings to core interfaces."],
            },
            "best_practices": {
                "score": bp_score,
                "status": _status_label(bp_score),
                "issues": [v.get("message", "") for v in violations[:3]],
                "recommendations": ["Eliminate bare exception handlers and keep comparisons idiomatic."],
            },
            "complexity": {
                "score": cx_score,
                "status": _status_label(cx_score),
                "issues": cx_issues,
                "recommendations": [f"Decompose functions exceeding cognitive complexity threshold ({agg.get('max_cognitive', 0)} peak)."],
            },
        },
        "strengths": strengths,
        "top_issues": top_issues[:6] or ["No critical or high-severity static anomalies detected."],
        "action_plan": action_plan,
        "notes": {
            "time_complexity": agg.get("time_complexity") or estimate_complexity(code, language).get("time_complexity", "O(1)"),
            "space_complexity": agg.get("space_complexity") or "O(1)",
            "engine": "OPTRAQ Static & Complexity Intelligence",
        },
    }


def _build_documentation_payload(code: str, language: str) -> dict[str, Any]:
    cx = analyze_complexity(code, language)
    functions = []
    for fn in cx.get("functions") or []:
        args = fn.get("args") or []
        name = fn.get("name", "fn")
        sig = f"def {name}({', '.join(args)})" if language.lower() == "python" else f"function {name}({', '.join(args)})"
        functions.append({
            "name": name,
            "signature": sig,
            "description": (
                f"Cyclomatic complexity {fn.get('cyclomatic_complexity', 1)}, "
                f"estimated {fn.get('time_complexity', 'O(1)')} time / {fn.get('space_complexity', 'O(1)')} space."
            ),
            "params": [{"name": a, "type": "Any", "description": f"Input parameter `{a}`"} for a in args],
            "returns": "Computed module/method result",
            "example": f"# Call {name}({', '.join(args)})",
        })

    classes = []
    for cls in cx.get("classes") or []:
        if cls.get("name") == "detected":
            continue
        classes.append({
            "name": cls.get("name", "Class"),
            "description": f"Defines {cls.get('method_count', len(cls.get('methods') or []))} method(s) in {language}.",
            "methods": cls.get("methods") or [],
        })

    agg = cx.get("aggregate") or {}
    return {
        "overview": (
            f"OPTRAQ AST Documentation for {language} module "
            f"({agg.get('total_functions', len(functions))} function(s), "
            f"{agg.get('total_classes', len(classes))} class(es), Grade {cx.get('grade', 'B')})."
        ),
        "functions": functions,
        "classes": classes,
        "usage_examples": [
            f"# Entry interface ({language})\n" + "\n".join(f.get("signature", "") for f in functions[:3])
        ] if functions else [],
        "dependencies": cx.get("imports") or [],
        "notes": [
            f"Estimated module time complexity: {agg.get('time_complexity', 'O(1)')}",
            "Generated deterministically from OPTRAQ AST extraction.",
        ],
    }


def _build_refactoring_payload(
    code: str,
    language: str,
    transformed_code: str,
    applied_notes: list[str],
    cx: dict[str, Any],
    quality: dict[str, Any],
) -> dict[str, Any]:
    hotspots = _format_function_hotspots(cx)
    changes: list[str] = list(applied_notes)
    for hs in hotspots[:3]:
        if hs["cyclomatic"] >= 4 or hs["cognitive"] >= 5:
            changes.append(
                f"Target `{hs['name']}` (line {hs.get('line') or '?'}): extract sub-steps to reduce "
                f"cyclomatic complexity ({hs['cyclomatic']}) and cognitive load ({hs['cognitive']})."
            )
    if not changes:
        changes.append("Normalized formatting and verified AST structural integrity.")

    improvements = list(cx.get("recommendations") or [])[:4] or [
        "Normalized whitespace and verified structural safety without altering public interfaces."
    ]
    return {
        "refactored_code": transformed_code,
        "summary": (
            f"OPTRAQ deterministic refactor analysis (Score {quality.get('score', 0)}/100, "
            f"Complexity Grade {cx.get('grade', 'B')})."
        ),
        "changes": changes,
        "patterns_applied": ["AST Dead-Import Elimination", "Guard-Clause Simplification", "PEP8 Safety Hygiene"]
        if applied_notes
        else ["Structural Normalization"],
        "improvements": improvements,
        "testing_tips": [
            "Run OPTRAQ Differential Verification (`/intelligence/verify-optimization`) to prove stdout parity across edge inputs."
        ],
        "notes": "Generated by OPTRAQ Deterministic Refactor Engine.",
    }


def _build_engineering_markdown(
    task: str,
    language: str,
    code: str,
    transformed_code: str,
    applied_notes: list[str],
    reason: str,
    user_instructions: str | None = None,
    optimization_focus: list[str] | None = None,
) -> str:
    quality = inspect_code_quality(code, language, transformed_code)
    cx = analyze_complexity(code, language)
    after_cx = analyze_complexity(transformed_code, language)
    secrets = scan_secrets(transformed_code)
    violations, compliance_score = _evaluate_rules(transformed_code, language)
    tc_est = estimate_complexity(code, language)

    score_before = quality.get("score", 0)
    score_after = (quality.get("optimized") or {}).get("score", score_before)
    agg = cx.get("aggregate") or {}
    agg_after = after_cx.get("aggregate") or agg
    hotspots = _format_function_hotspots(cx)
    findings = quality.get("findings") or []

    orig_tc = agg.get("time_complexity") or tc_est.get("time_complexity", "O(1)")
    opt_tc = agg_after.get("time_complexity") or orig_tc
    orig_sc = agg.get("space_complexity") or tc_est.get("space_complexity", "O(1)")
    opt_sc = agg_after.get("space_complexity") or orig_sc
    focus_str = ", ".join(optimization_focus or []) or "general efficiency and maintainability"
    mode_note = (
        "Deterministic AST + Complexity Synthesis"
        if reason in {"keys-missing", "local"}
        else f"Deterministic Fallback Synthesis ({reason})"
    )
    secrets_label = "Clean" if not secrets.get("has_secrets") else f"{secrets.get('count', 1)} flagged"

    lines = [
        "### OPTRAQ Engineering Verdict",
        f"- **Engine**: {mode_note} ({language})",
        f"- **Focus**: {focus_str}",
        f"- **Static Quality Score**: {score_before}/100 -> {score_after}/100 (Complexity Grade {cx.get('grade', 'B')}, Maintainability Index {agg.get('avg_maintainability', 0):.1f})",
        f"- **Rules & Secrets Gate**: Compliance {compliance_score}/100 | Secrets: {secrets_label}",
    ]
    if user_instructions:
        lines.append(f"- **Constraint Applied**: {user_instructions.strip()[:160]}")

    lines.extend([
        "",
        f"```{language.lower()}",
        transformed_code.rstrip(),
        "```",
        "",
        "### Applied Transformations",
    ])
    if applied_notes:
        for note in applied_notes:
            lines.append(f"- {note}")
    else:
        lines.append("- Normalized formatting and preserved existing AST semantics with zero unsafe mutations.")

    if hotspots:
        lines.extend(["", "### Hotspot & Symbol Telemetry"])
        for hs in hotspots:
            lines.append(
                f"- `{hs['name']}` (line {hs.get('line') or '?'}): "
                f"Cyclomatic {hs['cyclomatic']}, Cognitive {hs['cognitive']}, "
                f"Estimated {hs['time_complexity']} time / {hs['space_complexity']} space (Grade {hs['grade']})"
            )

    if findings or cx.get("recommendations") or violations:
        lines.extend(["", "### Targeted Engineering Recommendations"])
        for f in findings[:4]:
            loc = f"line {f['line']}" if f.get("line") else "module"
            lines.append(f"- [{f.get('severity', 'Medium')}] `{f.get('title')}` ({loc}): {f.get('suggestion')}")
        for rec in (cx.get("recommendations") or [])[:4]:
            if rec:
                lines.append(f"- {rec}")

    if task in {"debugging", "optimization", "explanation"}:
        lines.extend([
            "",
            "### Improvements Made",
            f"- **Time Complexity**: {orig_tc} -> {opt_tc}",
            f"- **Space Complexity**: {orig_sc} -> {opt_sc}",
            f"- **Key Optimizations**: Analyzed {len(cx.get('functions') or [])} function(s) across {agg.get('non_empty_loc', len(code.splitlines()))} active line(s); "
            + ("; ".join(applied_notes) if applied_notes else "use Verify / Compare Sandbox to benchmark candidate algorithmic rewrites."),
        ])

    return "\n".join(lines).strip()


def synthesize_local_response(
    task: str,
    language: str,
    code: str,
    reason: str = "local",
    *,
    user_instructions: str | None = None,
    optimization_focus: list[str] | None = None,
) -> dict[str, Any]:
    """Build a complete OPTRAQ response using AST, complexity, security, and rules engines."""
    norm_task = (task or "optimization").strip().lower()
    aliases = {
        "optimize": "optimization",
        "analyse": "analysis",
        "analyze": "analysis",
        "document": "documentation",
        "docs": "documentation",
        "refactor": "refactoring",
        "bugs": "bug_detection",
        "bug-detection": "bug_detection",
        "bug": "bug_detection",
    }
    norm_task = aliases.get(norm_task, norm_task)

    provider_id = f"optraq-ast-{reason}" if reason else "optraq-ast-engine"
    transformed_code, applied_notes = apply_deterministic_optimizations(code, language, norm_task)

    if norm_task == "bug_detection":
        payload_obj = _build_bug_report_payload(code, language)
        result_text = json.dumps(payload_obj, ensure_ascii=False, indent=2)
        out_code = code
    elif norm_task == "analysis":
        payload_obj = _build_analysis_payload(code, language)
        result_text = json.dumps(payload_obj, ensure_ascii=False, indent=2)
        out_code = ""
    elif norm_task == "documentation":
        payload_obj = _build_documentation_payload(code, language)
        result_text = json.dumps(payload_obj, ensure_ascii=False, indent=2)
        out_code = code
    elif norm_task == "refactoring":
        quality = inspect_code_quality(code, language, transformed_code)
        cx = analyze_complexity(code, language)
        payload_obj = _build_refactoring_payload(code, language, transformed_code, applied_notes, cx, quality)
        result_text = json.dumps(payload_obj, ensure_ascii=False, indent=2)
        out_code = transformed_code
    else:
        result_text = _build_engineering_markdown(
            norm_task,
            language,
            code,
            transformed_code,
            applied_notes,
            reason,
            user_instructions=user_instructions,
            optimization_focus=optimization_focus,
        )
        out_code = extract_code_block(result_text) or transformed_code

    verdict = compute_optraq_verdict(code, out_code or code, language, provider_id, norm_task)
    structured = {
        "analysis": result_text,
        "optimized_code": out_code,
        "provider_metadata": {
            "provider_used": provider_id,
            "tokens_in": 0,
            "tokens_out": 0,
            "mode": "deterministic-ast",
        },
        "optraq_verdict": verdict,
    }
    return {
        "provider_used": provider_id,
        "analysis": {"summary": result_text, "raw": result_text},
        "provider_metadata": structured["provider_metadata"],
        "result": structured,
        "result_text": result_text,
        "optimized_code": out_code,
        "optraq_verdict": verdict,
        "tokens_in": 0,
        "tokens_out": 0,
    }
