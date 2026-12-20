"""Comprehensive critical-path tests for services/execution/* modules."""
from __future__ import annotations

import subprocess
from unittest.mock import MagicMock, patch

import pytest

from services.execution.docker_runner import _safe_subprocess_run, get_image, run_in_docker, should_use_docker
from services.execution.language_runners import (
    RunResult,
    run_cpp,
    run_go,
    run_java,
    run_javascript,
    run_php,
    run_python,
    run_ruby,
    run_typescript,
)
from services.execution.performance_profiler import profile_code, profile_javascript, profile_python
from services.execution.sandbox_runner import run_code
from services.execution.trace_runner import trace_python
from services.execution.worker_client import execute_via_worker, profile_via_worker, worker_configured


def _cp(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(args=["cmd"], returncode=returncode, stdout=stdout, stderr=stderr)


def test_docker_runner_flags_and_images(monkeypatch, tmp_path):
    monkeypatch.setenv("USE_DOCKER_SANDBOX", "1")
    with patch("shutil.which", return_value="/usr/bin/docker"):
        assert should_use_docker() is True
    monkeypatch.setenv("SANDBOX_IMAGE_PYTHON", "python:custom")
    assert get_image("python") == "python:custom"

    with patch("services.execution.docker_runner._safe_subprocess_run", return_value=_cp(0, "ok")) as mock_run:
        res = run_in_docker("python:3.12-alpine", ["python", "a.py"], str(tmp_path), 5.0, stdin_text="in")
        assert res.stdout == "ok"
        cmd = mock_run.call_args[0][0]
        assert "--network" in cmd and "none" in cmd
        assert "--read-only" in cmd
        assert "--cap-drop=ALL" in cmd
        assert "--pids-limit=64" in cmd

    # Real local _safe_subprocess_run with cwd & stdin
    out = _safe_subprocess_run(["python", "-c", "import sys; print(sys.stdin.read().strip())"], 5.0, cwd=str(tmp_path), stdin_text="hello")
    assert out.returncode == 0
    assert "hello" in out.stdout


def test_worker_client_all_branches(monkeypatch):
    monkeypatch.delenv("EXECUTOR_URL", raising=False)
    assert worker_configured() is False
    assert execute_via_worker("print(1)", "python") is None
    assert profile_via_worker("print(1)", "python") is None

    monkeypatch.setenv("EXECUTOR_URL", "http://executor:8002")
    monkeypatch.setenv("EXECUTOR_API_KEY", "secret-key")
    assert worker_configured() is True

    ok_resp = MagicMock(status_code=200)
    ok_resp.json.return_value = {"ok": True, "stdout": "42", "stderr": "", "exec_time_ms": 12, "peak_kb": 100}
    with patch("httpx.post", return_value=ok_resp):
        rr = execute_via_worker("print(42)", "python")
        assert rr and rr.ok is True and rr.stdout == "42"

    prof_resp = MagicMock(status_code=200)
    prof_resp.json.return_value = {"ok": True, "peak_kb": 64}
    with patch("httpx.post", return_value=prof_resp):
        pr = profile_via_worker("print(42)", "python")
        assert pr == {"ok": True, "peak_kb": 64}

    for status in (401, 503):
        err_resp = MagicMock(status_code=status, text="denied")
        with patch("httpx.post", return_value=err_resp):
            with pytest.raises(RuntimeError):
                execute_via_worker("print(1)", "python")
            with pytest.raises(RuntimeError):
                profile_via_worker("print(1)", "python")

    bad_json = MagicMock(status_code=500)
    bad_json.json.side_effect = ValueError("not json")
    with patch("httpx.post", return_value=bad_json):
        with pytest.raises(RuntimeError):
            execute_via_worker("print(1)", "python")
        with pytest.raises(RuntimeError):
            profile_via_worker("print(1)", "python")

    with patch("httpx.post", side_effect=OSError("down")):
        with pytest.raises(RuntimeError):
            execute_via_worker("print(1)", "python")
        with pytest.raises(RuntimeError):
            profile_via_worker("print(1)", "python")


def test_sandbox_runner_dispatch_and_worker_fallback(monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("EXECUTOR_URL", "http://executor:8002")
    with patch("services.execution.worker_client.execute_via_worker", return_value=RunResult(True, "w", "", 1)):
        assert run_code("print(1)", "python").stdout == "w"

    with patch("services.execution.worker_client.execute_via_worker", side_effect=RuntimeError("down")):
        with patch("services.execution.docker_runner.is_production", return_value=True):
            res_prod = run_code("print(1)", "python")
            assert res_prod.ok is False and "Refused" in res_prod.stderr
        with patch("services.execution.docker_runner.is_production", return_value=False):
            with patch("services.execution.sandbox_runner.run_python", return_value=RunResult(True, "local", "", 1)):
                assert run_code("print(1)", "python").stdout == "local"

    monkeypatch.delenv("EXECUTOR_URL", raising=False)
    for lang, target in [
        ("javascript", "services.execution.sandbox_runner.run_javascript"),
        ("typescript", "services.execution.sandbox_runner.run_typescript"),
        ("java", "services.execution.sandbox_runner.run_java"),
        ("cpp", "services.execution.sandbox_runner.run_cpp"),
        ("go", "services.execution.sandbox_runner.run_go"),
        ("ruby", "services.execution.sandbox_runner.run_ruby"),
        ("php", "services.execution.sandbox_runner.run_php"),
    ]:
        with patch(target, return_value=RunResult(True, lang, "", 1)):
            assert run_code("code", lang).stdout == lang

    unknown = run_code("x", "brainfuck")
    assert unknown.ok is False and "not installed" in unknown.stderr


def test_language_runners_mocked_subprocesses(monkeypatch):
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("USE_DOCKER_SANDBOX", "0")

    # Python raw refused without docker
    raw_refused = run_python("print(1)", raw=True)
    assert raw_refused.ok is False and "Docker sandbox" in raw_refused.stderr

    # Python raw with docker mocked
    with patch("services.execution.language_runners.should_use_docker", return_value=True):
        with patch("services.execution.language_runners.run_in_docker", return_value=_cp(0, "raw-ok")):
            assert run_python("print(1)", raw=True).stdout == "raw-ok"
        with patch("services.execution.language_runners.run_in_docker", side_effect=subprocess.TimeoutExpired("cmd", 1)):
            assert run_python("print(1)", raw=True).stderr == "Timeout"
        with patch("services.execution.language_runners.run_in_docker", return_value=_cp(0, "not-json")):
            assert run_python("print(1)", raw=False).ok is False

    # JS / TS / Java / C++ / Go / Ruby / PHP local mocked paths
    with patch("services.execution.language_runners.should_use_docker", return_value=False):
        with patch("services.execution.language_runners._safe_subprocess_run", return_value=_cp(0, "js-ok")):
            assert run_javascript("console.log(1)").stdout == "js-ok"
            assert run_typescript("const x: number = 1").stdout == "js-ok"
            assert run_go("package main").stdout == "js-ok"
            assert run_ruby("puts 1").stdout == "js-ok"
            assert run_php("<?php echo 1;").stdout == "js-ok"

        with patch("services.execution.language_runners._safe_subprocess_run", side_effect=FileNotFoundError()):
            assert "not found" in run_javascript("").stderr.lower()
            assert "ts-node" in run_typescript("").stderr
            assert "not found" in run_java("").stderr.lower()
            assert "not found" in run_go("").stderr.lower()
            assert "not found" in run_ruby("").stderr.lower()
            assert "not found" in run_php("").stderr.lower()

        with patch("services.execution.language_runners._safe_subprocess_run", side_effect=subprocess.TimeoutExpired("cmd", 1)):
            assert run_javascript("").stderr == "Timeout"
            assert run_java("").stderr == "Timeout"
            assert run_go("").stderr == "Timeout"
            assert run_ruby("").stderr == "Timeout"
            assert run_php("").stderr == "Timeout"

        # Java compile error & success
        with patch("services.execution.language_runners._safe_subprocess_run", side_effect=[_cp(1, "", "err"), _cp(0, "compiled"), _cp(0, "ran")]):
            assert "Compilation error" in run_java("public class A {}").stderr
            assert run_java("public class A {}").stdout == "ran"

        # C++ missing compiler & success
        with patch("shutil.which", return_value=None):
            assert "No C/C++ compiler" in run_cpp("int main(){}", "cpp").stderr
        with patch("shutil.which", return_value="g++"):
            with patch("services.execution.language_runners._safe_subprocess_run", side_effect=[_cp(0, ""), _cp(0, "cpp-out")]):
                assert run_cpp("int main(){}", "cpp").stdout == "cpp-out"

    # Docker-enabled branches for JS/TS/Java/C++/Go/Ruby/PHP
    with patch("services.execution.language_runners.should_use_docker", return_value=True):
        with patch("services.execution.language_runners.run_in_docker", return_value=_cp(0, "dock-ok")):
            assert run_javascript("console.log(1)").stdout == "dock-ok"
            assert run_typescript("const x = 1").stdout == "dock-ok"
            assert run_java("public class Main {}").stdout == "dock-ok"
            assert run_cpp("int main(){}", "cpp").stdout == "dock-ok"
            assert run_go("package main").stdout == "dock-ok"
            assert run_ruby("puts 1").stdout == "dock-ok"
            assert run_php("<?php echo 1;").stdout == "dock-ok"
        with patch("services.execution.language_runners.run_in_docker", return_value=_cp(1, "", "compile fail")):
            assert "Compilation error" in run_java("public class Main {}").stderr
            assert "Compilation error" in run_cpp("int main(){}", "cpp").stderr


def test_profiler_and_tracer_branches():
    assert profile_code("x", "rust")["ok"] is False
    with patch("services.execution.performance_profiler.should_use_docker", return_value=False):
        with patch("services.execution.performance_profiler._safe_subprocess_run", side_effect=subprocess.TimeoutExpired("p", 1)):
            assert profile_python("x = 1")["error"] == "Timeout"
        with patch("services.execution.performance_profiler._safe_subprocess_run", return_value=_cp(0, "bad-json")):
            assert profile_python("x = 1")["error"] == "Parse error"
        with patch("services.execution.performance_profiler._safe_subprocess_run", return_value=_cp(0, '{"ok": true, "peak_kb": 12}')):
            assert profile_code("console.log(1)", "javascript")["ok"] is True
        with patch("services.execution.performance_profiler._safe_subprocess_run", side_effect=FileNotFoundError()):
            assert "Node.js not found" in profile_javascript("console.log(1)")["error"]

    with patch("services.execution.trace_runner.should_use_docker", return_value=True):
        with patch("services.execution.trace_runner.run_in_docker", side_effect=subprocess.TimeoutExpired("t", 1)):
            assert trace_python("x = 1")["error"] == "Timeout"
        with patch("services.execution.trace_runner.run_in_docker", return_value=_cp(0, "bad-json")):
            assert trace_python("x = 1")["error"] == "Parse error"
