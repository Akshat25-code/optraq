"""Comprehensive critical-path tests for security/* and core/* modules."""
from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from starlette.requests import Request

import core.encryption as enc_mod
import core.rate_limit as rl_mod
from core.config import check_required_secrets, is_production_env
from core.security import (
    JWTManager,
    PasswordManager,
    SessionManager,
    create_tokens_for_user,
    extract_user_from_token,
    get_token_expiry,
    is_token_valid,
)
from core.websocket import CollaborationManager, EditOperation, transform_operation
from security.crypto import _derive_fernet_key, decrypt_str, encrypt_str


def _make_request(
    client_host: str = "10.0.0.5",
    headers: dict[str, str] | None = None,
    cookies: dict[str, str] | None = None,
    query: str = "",
) -> Request:
    raw_headers = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    if cookies:
        cookie_str = "; ".join(f"{k}={v}" for k, v in cookies.items())
        raw_headers.append((b"cookie", cookie_str.encode()))
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/analyze-code",
        "headers": raw_headers,
        "query_string": query.encode(),
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_security_crypto_and_core_encryption(monkeypatch):
    with pytest.raises(ValueError):
        _derive_fernet_key("")
    none_input: Any = None
    assert encrypt_str(none_input) is None
    assert decrypt_str("") is None
    assert decrypt_str("not-valid-fernet-token") is None

    # Core encryption fallback & rotation failure
    enc_mod._fernet = None
    monkeypatch.setenv("ENCRYPTION_KEY", "not-base64-fernet")
    cipher = enc_mod._get_fernet()
    assert cipher is not None
    tok = enc_mod.encrypt_value("my-secret")
    assert enc_mod.decrypt_value(tok) == "my-secret"
    with pytest.raises(ValueError):
        enc_mod.decrypt_value("invalid-ciphertext")
    enc_mod._fernet = None


def test_config_and_jwt_security_helpers():
    assert is_production_env("staging") is True
    assert is_production_env("testing") is False

    with patch("core.config.settings") as mock_settings:
        mock_settings.app_env = "production"
        mock_settings.jwt_secret_key = "short"
        with pytest.raises(RuntimeError):
            check_required_secrets(strict=True)
        mock_settings.jwt_secret_key = "change_me"
        with pytest.raises(RuntimeError):
            check_required_secrets(strict=True)

    pair = create_tokens_for_user("u1", "u1@example.com", "User One")
    assert pair["expires_in"] > 0
    assert is_token_valid(pair["access_token"], "access") is True
    assert is_token_valid(pair["refresh_token"], "access") is False
    assert is_token_valid("garbage.jwt.token", "access") is False
    assert extract_user_from_token("garbage") is None
    assert get_token_expiry(pair["access_token"]) is not None
    assert get_token_expiry("garbage") is None

    expired = JWTManager.create_access_token({"sub": "u1"}, expires_delta=timedelta(seconds=-5))
    assert JWTManager.verify_token(expired, "access") is None

    hashed = PasswordManager.hash_password("Pass1234!")
    assert PasswordManager.verify_password("Pass1234!", hashed) is True
    assert PasswordManager.verify_password("Pass1234!", "bad-hash") is False
    assert len(PasswordManager.generate_reset_token()) >= 32
    assert len(PasswordManager.generate_verification_token()) >= 32
    assert len(SessionManager.generate_session_id()) >= 32


@pytest.mark.asyncio
async def test_rate_limiter_identities_redis_and_quota(monkeypatch):
    # Trusted proxy vs untrusted peer
    req_untrusted = _make_request(client_host="203.0.113.9", headers={"x-forwarded-for": "1.2.3.4"})
    assert rl_mod.get_client_ip(req_untrusted) == "203.0.113.9"

    req_trusted = _make_request(client_host="127.0.0.1", headers={"x-forwarded-for": "1.2.3.4, 127.0.0.1"})
    assert rl_mod.get_client_ip(req_trusted) == "1.2.3.4"

    # API key identity + JWT Bearer + JWT cookie
    req_apikey = _make_request(headers={"x-api-key": "my-secret-api-key"})
    ident, _ = rl_mod._extract_identity(req_apikey)
    assert ident.startswith("apikey:")

    tok = create_tokens_for_user("user-99", "u99@test.com", "U99")["access_token"]
    req_bearer = _make_request(headers={"authorization": f"Bearer {tok}"})
    assert rl_mod._extract_identity(req_bearer)[0] == "user:user-99"

    req_cookie = _make_request(cookies={"aco_access": tok})
    assert rl_mod._extract_identity(req_cookie)[0] == "user:user-99"

    # Redis rate-limit path (under limit + 429 + fallback on error)
    pipe = MagicMock()
    redis_ok = MagicMock()
    redis_ok.get.return_value = "0"
    redis_ok.pipeline.return_value = pipe
    rl_mod._check_key("k1", 100.0, redis_ok)
    pipe.execute.assert_called_once()

    redis_full = MagicMock()
    redis_full.get.return_value = str(rl_mod.AI_RATE_LIMIT)
    with pytest.raises(HTTPException) as exc:
        rl_mod._check_key("k1", 100.0, redis_full)
    assert exc.value.status_code == 429

    # rate_limit_ai calls both user and IP checks
    with patch("core.rate_limit._get_redis", return_value=None):
        rl_mod.rate_limit_ai(req_bearer)
        assert any(k.startswith("user:user-99") for k in rl_mod._requests)
        assert any(k.startswith("ip:") for k in rl_mod._requests)

    # Daily quota enforcement (anonymous -> noop; authed -> count + 429 at limit)
    await rl_mod.enforce_daily_quota(req_untrusted)
    monkeypatch.setattr(rl_mod, "FREE_TIER_LIMIT", 1)
    await rl_mod.enforce_daily_quota(req_cookie)
    with pytest.raises(HTTPException) as qexc:
        await rl_mod.enforce_daily_quota(req_bearer)
    assert qexc.value.status_code == 429


@pytest.mark.asyncio
async def test_websocket_collaboration_ot_and_rooms():
    op_ins = transform_operation(
        EditOperation(op_type="insert", position=5, text="X", user_id="u2"),
        EditOperation(op_type="insert", position=5, text="AB", user_id="u1"),
    )
    assert op_ins.position == 7

    op_del = transform_operation(
        EditOperation(op_type="insert", position=6, text="X", user_id="u2"),
        EditOperation(op_type="delete", position=2, length=3, user_id="u1"),
    )
    assert op_del.position == 3

    mgr = CollaborationManager()
    ws1 = AsyncMock()
    ws2 = AsyncMock()
    await mgr.connect("room-1", ws1, {"id": "u1", "name": "Alice"})
    await mgr.connect("room-1", ws2, None)
    assert len(mgr.rooms["room-1"]) == 2

    # Edit transform + op log cap (>1000 ops)
    mgr._op_log["room-1"] = [EditOperation("insert", 0, "a", user_id="u1", revision=i) for i in range(1001)]
    res_op = await mgr.handle_edit("room-1", ws1, {"op_type": "insert", "position": 0, "text": "Z", "revision": 999})
    assert res_op is not None
    assert len(mgr._op_log["room-1"]) <= 1000

    await mgr.handle_comment("room-1", ws1, {"line": 3, "text": "Check this"})
    await mgr.update_cursor("room-1", ws1, {"line": 3, "col": 1}, selection={"start": 0, "end": 4})

    # Missing room returns None safely
    assert await mgr.handle_edit("missing", ws1, {}) is None

    # send_personal_message & broadcast tolerate failed websocket
    ws2.send_json.side_effect = RuntimeError("closed")
    await mgr.send_personal_message({"hi": 1}, ws2)
    await mgr.broadcast_to_room("room-1", {"hi": 1})

    await mgr.disconnect("room-1", ws1)
    assert "room-1" in mgr.rooms
    await mgr.disconnect("room-1", ws2)
    assert "room-1" not in mgr.rooms
