"""Unit & integration tests for services/ai/*, services/reports/*, services/*, and worker.py."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from bson import ObjectId

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from services.execution.language_runners import RunResult
from mongomock_motor import AsyncMongoMockClient

import services.ai.cache_service as cache_mod
import worker as worker_mod
from services.ai.provider_service import (
    ProviderConfigError,
    _upstream_error,
    ask_ai,
    ask_claude,
    ask_deepseek,
    ask_gemini,
    ask_grok,
    ask_openai,
    build_prompt,
    count_tokens,
    pick_provider,
)
from services.ai.streaming_service import stream_ai, stream_claude, stream_gemini, stream_openai
from services.email_service import send_email, send_password_reset_email, send_welcome_email
from services.github_service import GitHubService
from services.profile_service import (
    calculate_account_age_days,
    calculate_profile_completion,
    get_avatars_dir,
    update_user_fields,
)
from unittest.mock import patch
from services.reports.pdf_report_service import pdf_export_service
from services.reports.session_report_service import (
    build_session_report,
    render_html_report,
    render_json_report,
)
from services.sms_service import check_phone_verification, send_sms, start_phone_verification


def test_prompts_tokens_and_pick_provider(monkeypatch):
    for task in ("bug_detection", "debugging", "optimization", "auto_fix", "explanation", "analysis", "refactoring", "documentation", "other"):
        p = build_prompt(task, "python", "def f(x):\n    return x\n", user_instructions="info", optimization_focus=["speed"])
        assert len(p) > 20

    assert count_tokens("") == 0
    assert count_tokens("hello world") >= 1
    assert pick_provider("optimization", "x" * 10, "python") in {"openai", "claude", "gemini"}
    assert pick_provider("documentation", "x" * 10, "python") == "claude"
    assert pick_provider("debugging", "x" * 10, "python") == "openai"
    assert pick_provider("explain", "def a(): pass", "rust") == "claude"
    assert pick_provider("bug_detection", "x = 1", "ruby") == "gemini"
    assert pick_provider("general", "async thread algorithm", "ruby") == "openai"

    monkeypatch.setenv("PRIMARY_AI_PROVIDER", "anthropic")
    assert pick_provider("optimization", "a = 1", "python") == "claude"

    r_err = httpx.Response(400, json={"error": "bad"})
    assert "400" in str(_upstream_error("Test", r_err))


@pytest.mark.asyncio
async def test_provider_service_respx_all_providers(monkeypatch):
    with patch("services.ai.provider_service.settings") as st:
        st.openai_api_key = "sk-test"
        st.openai_model = "gpt-4o-mini"
        st.anthropic_api_key = "sk-ant-test"
        st.anthropic_model = "claude-3-5-sonnet-latest"
        st.gemini_api_key = "AIza-test"
        st.gemini_model = "gemini-2.5-flash"
        st.deepseek_api_key = "sk-ds"
        st.deepseek_model = "deepseek-chat"
        st.deepseek_base_url = "https://api.deepseek.com"
        st.grok_api_key = "xai-test"
        st.groq_api_key = None
        st.grok_model = "grok-2-latest"
        st.grok_base_url = "https://api.x.ai"
        st.groq_base_url = "https://api.groq.com/openai"
        st.groq_model = "llama-3.3-70b-versatile"
        st.experimental_providers_enabled = True

        with respx.mock(assert_all_called=False) as mock_http:
            mock_http.post("https://api.openai.com/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={"choices": [{"message": {"content": "openai-ok"}}]})
            )
            mock_http.post("https://api.anthropic.com/v1/messages").mock(
                return_value=httpx.Response(200, json={"content": [{"type": "text", "text": "claude-ok"}]})
            )
            mock_http.post(url__regex=r"https://generativelanguage\.googleapis\.com/.*").mock(
                return_value=httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "gemini-ok"}]}}]})
            )
            mock_http.post("https://api.deepseek.com/chat/completions").mock(
                return_value=httpx.Response(200, json={"choices": [{"message": {"content": "deepseek-ok"}}]})
            )
            mock_http.post("https://api.x.ai/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={"choices": [{"message": {"content": "grok-ok"}}]})
            )

            assert await ask_openai("hi") == "openai-ok"
            assert await ask_claude("hi") == "claude-ok"
            assert await ask_gemini("hi") == "gemini-ok"
            assert await ask_deepseek("hi") == "deepseek-ok"
            assert await ask_grok("hi") == "grok-ok"

            for prov in ("openai", "claude", "gemini", "deepseek", "grok"):
                p_used, txt, ti, to = await ask_ai("analysis", "python", "x = 1", prov)
                assert p_used == prov and txt

        # Auto-fallback when selected fails
        with respx.mock(assert_all_called=False) as mock_http:
            mock_http.post("https://api.anthropic.com/v1/messages").mock(return_value=httpx.Response(404))
            mock_http.post("https://api.openai.com/v1/chat/completions").mock(
                return_value=httpx.Response(200, json={"choices": [{"message": {"content": "fallback-openai"}}]})
            )
            p_used, txt, _, _ = await ask_ai("documentation", "python", "x = 1", "auto")
            assert "fallback" in p_used and txt == "fallback-openai"

        st.experimental_providers_enabled = False
        with pytest.raises(ProviderConfigError):
            await ask_ai("analysis", "python", "x = 1", "deepseek")


@pytest.mark.asyncio
async def test_streaming_service_respx():
    openai_sse = 'data: {"choices":[{"delta":{"content":"Hello "}}]}\n\ndata: {"choices":[{"delta":{"content":"world"}}]}\n\ndata: [DONE]\n\n'
    claude_sse = 'data: {"type":"content_block_delta","delta":{"text":"Claude "}}\n\ndata: {"type":"message_stop"}\n\n'
    gemini_sse = 'data: {"candidates":[{"content":{"parts":[{"text":"Gemini"}]}}]}\n\n'

    with patch("services.ai.streaming_service.settings") as st:
        st.openai_api_key = "sk-test"
        st.openai_model = "gpt-4o-mini"
        st.anthropic_api_key = "sk-ant"
        st.anthropic_model = "claude-3-5-sonnet-latest"
        st.gemini_api_key = "AIza"
        st.gemini_model = "gemini-2.5-flash"

        with respx.mock(assert_all_called=False) as mock_http:
            mock_http.post("https://api.openai.com/v1/chat/completions").mock(return_value=httpx.Response(200, text=openai_sse))
            mock_http.post("https://api.anthropic.com/v1/messages").mock(return_value=httpx.Response(200, text=claude_sse))
            mock_http.post(url__regex=r"https://generativelanguage\.googleapis\.com/.*").mock(return_value=httpx.Response(200, text=gemini_sse))

            assert "".join([c async for c in stream_openai("p")]) == "Hello world"
            assert "".join([c async for c in stream_claude("p")]) == "Claude "
            assert "".join([c async for c in stream_gemini("p")]) == "Gemini"

            events = [e async for e in stream_ai("optimization", "python", "x = 1", "openai")]
            assert events[0]["type"] == "start"
            assert events[-1]["type"] == "done"
            assert events[-1]["full_text"] == "Hello world"

        # Error HTTP status on stream raises ProviderConfigError -> triggers fallback
        st.anthropic_api_key = None
        st.gemini_api_key = None
        with respx.mock(assert_all_called=False) as mock_http:
            mock_http.post("https://api.openai.com/v1/chat/completions").mock(return_value=httpx.Response(401, text="bad key"))
            events = [e async for e in stream_ai("optimization", "python", "x = 1", "openai")]
            assert events[-1]["type"] == "error"


@pytest.mark.asyncio
async def test_cache_service_with_mongomock():
    cache_mod._memory_cache.clear()
    mock_client = AsyncMongoMockClient(tz_aware=True)
    mock_db = mock_client["test_cache_db"]

    with patch("core.database.get_database", return_value=mock_db):
        key = cache_mod.make_cache_key("x=1", "optimize", "python", "openai")
        assert await cache_mod.get_cached_response(key) is None
        await cache_mod.store_cached_response(key, {"result_text": "cached"})
        assert (await cache_mod.get_cached_response(key))["result_text"] == "cached"

        # Clear memory cache so lookup hits MongoDB path and promotes back to memory
        cache_mod._memory_cache.clear()
        hit = await cache_mod.get_cached_response(key)
        assert hit and hit["result_text"] == "cached"

        await cache_mod.record_cache_hit(key)
        stats = await cache_mod.get_cache_stats()
        assert stats["entries"] >= 1


def test_reports_and_pdf_export():
    report = build_session_report(
        title="Optraq Test Report",
        language="python",
        task="optimization",
        original_code="x = 1\n",
        optimized_code="x = 2\n",
        provider_used="optraq",
        inspection={"score": 88, "findings": [{"severity": "Low", "title": "Style", "detail": "ok"}], "proof_badges": [{"label": "AST", "status": "passed"}]},
        verification={"verified": True, "proof_panel": {"speed_gain_pct": 25.0, "status": "verified", "output_match": True}},
    )
    assert "Verified optimization" in report["final_recommendation"]
    assert '"report_version": "1.0"' in render_json_report(report)
    html_out = render_html_report(report)
    assert "Optraq Test Report" in html_out

    sessions = [
        {"created_at": datetime.now(timezone.utc), "title": f"S{i}", "language": "python", "task": "optimize", "provider_used": "openai", "code": "x=1", "result": "x=2"}
        for i in range(12)
    ]
    pdf_buf = pdf_export_service.generate_comprehensive_export(
        user_data={"name": "Alice", "email": "alice@example.com", "phone_verified": True, "created_at": datetime.now(timezone.utc)},
        profile_data={"bio": "Dev", "location": {"city": "NYC", "country": "US", "timezone": "UTC"}, "professional": {"job_title": "Eng", "company": "Co", "experience_level": "Senior"}, "social_links": {"github": "https://github.com/a"}},
        sessions_data=sessions,
        analytics_data={"total_sessions": 12, "recent_sessions": 12, "total_optimizations": 10, "account_age_days": 5, "profile_completion": 100, "languages_used": {"python": 12}, "ai_providers_used": {"openai": 12}},
        login_history=[{"created_at": datetime.now(timezone.utc), "ip_address": "127.0.0.1", "device_info": {"device": "Web"}, "success": True}],
        active_sessions=[{"device_info": {"device": "Laptop"}, "ip_address": "127.0.0.1", "location": {"city": "NYC", "country": "US"}, "last_activity": datetime.now(timezone.utc)}],
    )
    assert pdf_buf.getvalue().startswith(b"%PDF")


@pytest.mark.asyncio
async def test_email_sms_github_and_profile_services(monkeypatch):
    assert await send_password_reset_email("u@example.com", "tok123") is True
    assert await send_welcome_email("u@example.com", "User") is True

    # SMTP fallback path
    with patch("services.email_service.SMTP_HOST", "smtp.test"), patch("services.email_service.SMTP_USER", "user"), patch("smtplib.SMTP") as smtp_cls:
        assert await send_email("u@example.com", "Sub", "<p>hi</p>", text="hi") is True
        smtp_cls.return_value.__enter__.return_value.send_message.assert_called_once()

    with patch("services.sms_service.USE_TWILIO_VERIFY", False), patch("services.sms_service.USE_TWILIO_MESSAGING", False):
        assert await send_sms("+15551234567", "hi") is True
        assert await start_phone_verification("+15551234567") is True
        assert await check_phone_verification("+15551234567", "123456") is True

    # Profile service helpers + DB update
    assert "avatars" in get_avatars_dir()
    assert calculate_account_age_days(None) == 0
    assert calculate_account_age_days(datetime.now(timezone.utc) - timedelta(days=3)) >= 3
    assert calculate_profile_completion({"name": "A", "email": "a@b.com"}) > 0

    mock_client = AsyncMongoMockClient(tz_aware=True)
    mock_db = mock_client["test_prof"]
    uid = ObjectId()
    await mock_db.users.insert_one({"_id": uid, "name": "Old"})
    with patch("services.profile_service.get_database", return_value=mock_db):
        assert (await update_user_fields(str(uid), {}))["message"] == "No changes"
        res = await update_user_fields(str(uid), {"name": "New"})
        assert res["message"] == "Updated successfully"

    # GitHubService with respx
    gh = GitHubService("gho_test")
    with respx.mock(assert_all_called=False) as mock_http:
        mock_http.get("https://api.github.com/user/repos?sort=updated&per_page=50").mock(return_value=httpx.Response(200, json=[{"name": "optraq"}]))
        mock_http.get("https://api.github.com/repos/a/b").mock(return_value=httpx.Response(200, json={"default_branch": "main"}))
        mock_http.get("https://api.github.com/repos/a/b/branches?per_page=30").mock(return_value=httpx.Response(200, json=[{"name": "main"}]))
        mock_http.get("https://api.github.com/repos/a/b/contents/f.py").mock(return_value=httpx.Response(200, json={"encoding": "base64", "content": "cHJpbnQoMSk=", "sha": "abc"}))
        mock_http.get("https://api.github.com/repos/a/b/contents/f.py?ref=main").mock(return_value=httpx.Response(200, json={"encoding": "base64", "content": "cHJpbnQoMSk=", "sha": "abc"}))
        mock_http.get("https://api.github.com/repos/a/b/git/ref/heads/main").mock(return_value=httpx.Response(200, json={"object": {"sha": "sha1"}}))
        mock_http.post("https://api.github.com/repos/a/b/git/refs").mock(return_value=httpx.Response(201, json={"ref": "refs/heads/aco-1"}))
        mock_http.put("https://api.github.com/repos/a/b/contents/f.py").mock(return_value=httpx.Response(200, json={"commit": {"sha": "c1"}}))
        mock_http.post("https://api.github.com/repos/a/b/pulls").mock(return_value=httpx.Response(201, json={"number": 1}))

        assert (await gh.list_repositories())[0]["name"] == "optraq"
        assert await gh.get_file_content("a/b", "f.py") == "print(1)"
        assert await gh.get_file_content_ref("a/b", "f.py", ref="main") == "print(1)"
        assert (await gh.list_branches("a/b"))[0]["name"] == "main"
        pr_res = await gh.apply_patch_and_pr("a/b", "f.py", "print(2)", title="Opt")
        assert pr_res["pull_request"]["number"] == 1


def test_worker_fastapi_endpoints(monkeypatch):
    monkeypatch.setattr(worker_mod, "EXECUTOR_API_KEY", "worker-secret")
    c = TestClient(worker_mod.app)
    assert c.get("/health").status_code == 200
    assert c.post("/execute", json={"code": "print(1)"}).status_code == 401

    with patch("services.execution.docker_runner.should_use_docker", return_value=False):
        assert c.post("/execute", json={"code": "print(1)"}, headers={"X-Executor-Key": "worker-secret"}).status_code == 503
        assert c.post("/profile", json={"code": "print(1)"}, headers={"X-Executor-Key": "worker-secret"}).status_code == 503

    with patch("services.execution.docker_runner.should_use_docker", return_value=True):
        with patch("services.execution.sandbox_runner.run_code", return_value=RunResult(ok=True, stdout="1\n", stderr="", exec_time_ms=5, peak_kb=10)):
            r = c.post("/execute", json={"code": "print(1)"}, headers={"X-Executor-Key": "worker-secret"})
            assert r.status_code == 200 and r.json()["ok"] is True
        with patch("services.execution.performance_profiler.profile_code", return_value={"ok": True, "peak_kb": 8}):
            r = c.post("/profile", json={"code": "print(1)"}, headers={"X-Executor-Key": "worker-secret"})
            assert r.status_code == 200 and r.json()["ok"] is True
