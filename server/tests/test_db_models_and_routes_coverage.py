"""Comprehensive integration tests for database, models, and feature API routes."""
from __future__ import annotations

import io
import zipfile
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx
from bson import ObjectId
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import core.database as db_mod
from api.auth_routes import get_current_user
from main import app
from models.database import (
    MongoOAuthProvider,
    MongoPasswordResetToken,
    MongoPhoneOTP,
    MongoUser,
    MongoUserSession,
    authenticate_user,
    create_user_session,
)
from models.requests import (
    LanguageCategory,
    get_languages_by_category,
    get_popular_languages,
    is_valid_programming_language,
    validate_programming_language,
)


@pytest.fixture
def mock_db_env():
    client = AsyncMongoMockClient(tz_aware=True)
    db = client["optraq_test_db"]
    oid = ObjectId()
    user_doc = {
        "_id": oid,
        "id": str(oid),
        "name": "Route Tester",
        "email": "route@example.com",
        "is_verified": True,
        "created_at": datetime.now(timezone.utc),
    }

    prev = app.dependency_overrides.get(get_current_user)
    app.dependency_overrides[get_current_user] = lambda: user_doc

    with (
        patch("core.database.get_database", return_value=db),
        patch("models.database.get_database", return_value=db),
        patch("api.session_routes.get_database", return_value=db),
        patch("api.project_routes.get_database", return_value=db),
        patch("api.analytics_routes.get_database", return_value=db),
        patch("api.rules_routes.get_database", return_value=db),
        patch("api.team_routes.get_database", return_value=db),
        patch("api.apikeys_routes.get_database", return_value=db),
    ):
        yield TestClient(app), db, user_doc

    if prev is None:
        app.dependency_overrides.pop(get_current_user, None)
    else:
        app.dependency_overrides[get_current_user] = prev


@pytest.mark.asyncio
async def test_core_database_init_and_models():
    mock_client = AsyncMongoMockClient(tz_aware=True)
    mock_db = mock_client["optraq_init_test"]

    db_mod.mongodb.client = mock_client
    db_mod.mongodb.database = mock_db
    assert await db_mod.init_mongodb() is True
    diag = await db_mod.mongo_diagnostics()
    assert "env" in diag
    assert db_mod.serialize_doc({}) == {}
    assert db_mod.redact_user(None) is None

    with patch("models.database.get_database", return_value=mock_db):
        from core.security import PasswordManager

        u = await MongoUser.create_user({
            "name": "Model User",
            "email": "model@example.com",
            "password_hash": PasswordManager.hash_password("Pass1234!"),
            "phone": "+15550001111",
        })
        assert u["email"] == "model@example.com"
        assert (await MongoUser.find_user_by_email("model@example.com"))["id"] == u["id"]
        assert (await MongoUser.find_user_by_phone("+15550001111"))["id"] == u["id"]
        assert (await MongoUser.find_user_by_id(u["id"]))["id"] == u["id"]
        await MongoUser.update_last_login(u["id"])

        assert await authenticate_user("model@example.com", "Pass1234!") is not None
        assert await authenticate_user("model@example.com", "wrong") is None

        sess = await create_user_session(u["id"], "acc-1", "ref-1")
        assert sess["session_id"]
        from core.security import SessionManager
        assert await MongoUserSession.find_active_session(u["id"], SessionManager.hash_token("acc-1")) is not None
        assert await MongoUserSession.find_session_by_refresh_token(u["id"], SessionManager.hash_token("ref-1")) is not None
        await MongoUserSession.update_session_access_token(sess["session_id"], "new-hash")
        assert len(await MongoUserSession.get_user_sessions(u["id"])) == 1
        await MongoUserSession.deactivate_session(sess["session_id"])
        await MongoUserSession.deactivate_user_sessions(u["id"])

        await MongoPasswordResetToken.create_reset_token(u["id"], "tokhash")
        assert await MongoPasswordResetToken.find_valid_token("tokhash") is not None

        # OAuth link + rotation audit
        await MongoOAuthProvider.create_oauth_link(u["id"], "github", "gh-1", "secret-tok-1")
        await MongoOAuthProvider.create_oauth_link(u["id"], "github", "gh-2", "secret-tok-2")
        assert await MongoOAuthProvider.find_token_by_user(u["id"], "github") == "secret-tok-2"

        await MongoPhoneOTP.create_otp("+15550001111", "otphash")
        assert await MongoPhoneOTP.verify_otp("+15550001111", "otphash") is True
        assert await MongoPhoneOTP.verify_otp("+15550001111", "otphash") is False

    db_mod.mongodb.client = None
    db_mod.mongodb.database = None


def test_language_helpers_and_static_routes(mock_db_env):
    client, _, _ = mock_db_env
    assert len(get_popular_languages()) > 0
    assert len(get_languages_by_category(LanguageCategory.POPULAR)) > 0
    assert is_valid_programming_language("Python") is True
    assert validate_programming_language("js") is not None

    assert client.get("/").status_code == 200
    assert client.get("/providers").status_code == 200
    assert client.get("/debug/db").status_code == 200
    assert client.get("/rules/packs").status_code == 200

    # Rules user + evaluate
    assert client.get("/rules/user").status_code == 200
    assert client.put("/rules/user", json={"active_packs": ["security-owasp"], "custom_rules": []}).status_code == 200
    eval_r = client.post("/rules/evaluate", json={"code": "eval(x)\n", "language": "python", "active_rules": []})
    assert eval_r.status_code == 200 and "compliance_score" in eval_r.json()

    # Review & Visualization routes
    rev_r = client.post("/review/pipeline", json={"code": "x = 1 / 0\n", "language": "python", "skip_ai": True})
    assert rev_r.status_code == 200 and rev_r.json()["total_findings"] >= 1
    vis_r = client.post("/sandbox/trace", json={"code": "x = 1 + 2\nprint(x)"})
    assert vis_r.status_code == 200 and vis_r.json()["ok"] is True


def test_sessions_projects_teams_analytics_routes(mock_db_env):
    client, db, user_doc = mock_db_env

    # Sessions CRUD + export + stats
    cs = client.post("/opt-sessions/", json={"title": "S1", "code": "API_KEY = 'sk-1234567890abcdef'\n", "language": "python", "provider_used": "openai", "tokens_in": 10, "tokens_out": 20})
    assert cs.status_code == 201
    sid = cs.json()["id"]
    assert len(client.get("/opt-sessions/").json()) == 1
    assert client.get(f"/opt-sessions/{sid}").status_code == 200
    assert client.get("/opt-sessions/export").status_code == 200
    assert len(client.get("/opt-sessions/analytics/stats").json()) >= 1
    assert client.delete(f"/opt-sessions/{sid}").status_code == 204
    assert client.get("/opt-sessions/bad-id").status_code == 400

    # Projects CRUD + analysis + dependencies + impact
    cp = client.post("/projects/", json={"name": "Demo", "files": [{"path": "main.py", "content": "import helper\nprint(helper.hi())\n"}, {"path": "helper.py", "content": "def hi(): return 1\n"}]})
    assert cp.status_code == 201
    pid = cp.json()["id"]
    assert len(client.get("/projects/").json()) == 1
    assert client.get(f"/projects/{pid}").status_code == 200
    assert client.get(f"/projects/{pid}/tree").status_code == 200
    assert client.get(f"/projects/{pid}/files/main.py").status_code == 200
    assert client.put(f"/projects/{pid}/files/main.py", json={"content": "print(1)\n"}).status_code == 200
    assert client.get(f"/projects/{pid}/analysis").status_code == 200
    assert client.get(f"/projects/{pid}/dependencies").status_code == 200
    assert client.get(f"/projects/{pid}/impact/helper.py").status_code == 200
    assert client.delete(f"/projects/{pid}").status_code == 204

    # Analytics routes with seeded snapshots
    import asyncio
    async def _seed_snaps():
        s1 = await db.quality_snapshots.insert_one({"user_id": str(user_doc["_id"]), "score": 72, "tech_debt_hours": 4.0, "ts": datetime.now(timezone.utc) - timedelta(days=2), "metrics": {"max_complexity": 8, "functions": 2}})
        s2 = await db.quality_snapshots.insert_one({"user_id": str(user_doc["_id"]), "score": 88, "tech_debt_hours": 1.5, "ts": datetime.now(timezone.utc), "metrics": {"max_complexity": 4, "functions": 2}})
        await db.users.insert_one({"_id": ObjectId(), "email": "peer@example.com"})
        return str(s1.inserted_id), str(s2.inserted_id)

    id1, id2 = asyncio.run(_seed_snaps())
    assert client.get("/analytics/trends?range=30d").status_code == 200
    assert client.get("/analytics/debt").status_code == 200
    assert client.get(f"/analytics/compare?from={id1}&to={id2}").status_code == 200
    assert client.get("/analytics/leaderboard").status_code == 200
    assert len(client.get("/analytics/history").json()["snapshots"]) == 2

    # Teams & Share routes
    ct = client.post("/teams/", json={"name": "Core"})
    assert ct.status_code == 200
    tid = ct.json()["team_id"]
    assert len(client.get("/teams/mine").json()) == 1
    assert client.post(f"/teams/{tid}/invite", json={"email": "peer@example.com", "role": "editor"}).status_code == 200
    assert client.get(f"/teams/{tid}/analytics").status_code == 200
    sh = client.post("/share/", json={"session_id": "s1", "expires_in_hours": 2, "read_only": True, "snapshot_data": {"code": "x=1"}})
    assert sh.status_code == 200
    tok = sh.json()["token"]
    assert client.get(f"/share/{tok}").status_code == 200
    assert client.get("/share/nonexistent-token").status_code == 404


def test_apikeys_github_streaming_analysis_intelligence_routes(mock_db_env):
    client, db, user_doc = mock_db_env

    # API Keys CRUD + test
    assert client.put("/api-keys/openai", json={"api_key": "sk-1234567890abcdef"}).status_code == 200
    assert len(client.get("/api-keys").json()["keys"]) == 1
    with respx.mock(assert_all_called=False) as mock_http:
        mock_http.get("https://api.openai.com/v1/models").mock(return_value=httpx.Response(200))
        assert client.post("/api-keys/openai/test").status_code == 200
    assert client.delete("/api-keys/openai").status_code == 200

    # Streaming SSE route
    async def _fake_stream(*args, **kwargs):
        yield {"type": "start", "provider": "openai", "tokens_in": 5}
        yield {"type": "chunk", "text": "```python\nx = 2\n```"}
        yield {"type": "done", "tokens_out": 5, "full_text": "```python\nx = 2\n```"}

    with patch("api.streaming_routes.stream_ai", side_effect=_fake_stream):
        r_sse = client.post("/analyze-code/stream", json={"code": "x = 1", "language": "python", "task": "optimization"})
        assert r_sse.status_code == 200
        assert "done" in r_sse.text

    # Compare models + inspect-report + intelligence zip upload
    r_cmp = client.post("/analyze-code/compare", json={"code": "def f(x):\n    return x\n", "language": "python", "task": "optimization", "providers": ["openai"]})
    assert r_cmp.status_code == 200
    r_rep = client.post("/inspect-code/report", json={"code": "def f(x):\n    return x\n", "language": "python"})
    assert r_rep.status_code == 200

    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("app.py", "def hi():\n    return 'ok'\n")
    zbuf.seek(0)
    r_zip = client.post("/intelligence/import-repo/zip", files={"file": ("repo.zip", zbuf, "application/zip")})
    assert r_zip.status_code == 200 and r_zip.json()["file_count"] == 1

    # GitHub routes (mocked OAuth token + GitHubService)
    with patch("models.database.MongoOAuthProvider.find_token_by_user", new=AsyncMock(return_value="gho_tok")):
        with patch("api.github_routes.GitHubService.list_repositories", new=AsyncMock(return_value=[{"name": "optraq"}])):
            assert client.get("/github/repos").status_code == 200
        with patch("api.github_routes.GitHubService.get_default_branch", new=AsyncMock(return_value="main")), \
             patch("api.github_routes.GitHubService.get_file_content_ref", new=AsyncMock(return_value="x = 1\n")):
            diff_r = client.post("/github/repos/a/b/diff-preview", json={"file_path": "a.py", "new_content": "x = 2\n"})
            assert diff_r.status_code == 200 and diff_r.json()["has_changes"] is True
        with patch("api.github_routes.GitHubService.apply_patch_and_pr", new=AsyncMock(return_value={"pull_request": {"number": 7}})):
            pr_r = client.post("/github/repos/a/b/apply-patch", json={"file_path": "a.py", "content": "x = 2\n"})
            assert pr_r.status_code == 200
