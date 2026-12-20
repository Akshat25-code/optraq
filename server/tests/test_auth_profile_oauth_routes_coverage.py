"""Integration tests for auth, profile, and OAuth routes using mongomock-motor + respx."""
from __future__ import annotations

import io
from unittest.mock import patch

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from mongomock_motor import AsyncMongoMockClient

import api.auth_routes as auth_mod
from main import app


@pytest.fixture
def auth_client():
    mock_client = AsyncMongoMockClient(tz_aware=True)
    db = mock_client["optraq_auth_test"]
    prev_override = app.dependency_overrides.pop(auth_mod.get_current_user, None)
    with (
        patch("core.database.get_database", return_value=db),
        patch("models.database.get_database", return_value=db),
        patch("api.auth_routes.get_database", return_value=db),
        patch("api.profile_routes.get_database", return_value=db),
        patch("services.email_service.send_email", return_value=True),
        patch("services.sms_service.USE_TWILIO_VERIFY", False),
        patch("services.sms_service.USE_TWILIO_MESSAGING", False),
        patch("api.auth_routes.USE_TWILIO_VERIFY", False),
    ):
        yield TestClient(app), db
    if prev_override is not None:
        app.dependency_overrides[auth_mod.get_current_user] = prev_override


def test_full_auth_lifecycle(auth_client, monkeypatch):
    client, db = auth_client

    # Register
    reg = client.post("/auth/register", json={
        "name": "Alice Dev",
        "email": "alice@example.com",
        "password": "Password123",
    })
    assert reg.status_code == 201, reg.text
    tokens = reg.json()
    access = tokens["access_token"]
    headers = {"Authorization": f"Bearer {access}"}

    # Me & sessions
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert len(client.get("/auth/sessions", headers=headers).json()["sessions"]) == 1

    # Login
    login_r = client.post("/auth/login", json={"email": "alice@example.com", "password": "Password123"})
    assert login_r.status_code == 200
    new_refresh = login_r.json()["refresh_token"]

    # Refresh with CSRF cookie + header
    csrf_tok = login_r.cookies.get("aco_csrf") or "test-csrf"
    ref_r = client.post(
        "/auth/refresh",
        json={"refresh_token": new_refresh},
        headers={"X-CSRF-Token": csrf_tok},
        cookies={"aco_csrf": csrf_tok},
    )
    assert ref_r.status_code == 200, ref_r.text
    rotated_refresh = ref_r.json()["refresh_token"]
    rotated_access = ref_r.json()["access_token"]

    # set-cookie upgrade
    sc = client.post("/auth/set-cookie", json={"refresh_token": rotated_refresh})
    assert sc.status_code == 200 and sc.json()["ok"] is True

    # Forgot + reset password
    fp = client.post("/auth/forgot-password", data={"email": "alice@example.com"})
    assert fp.status_code == 200
    # Invalid reset token -> 400
    assert client.post("/auth/reset-password", json={"token": "bad", "new_password": "NewPassword123"}).status_code == 400

    # Phone OTP flow (enable flag for test)
    monkeypatch.setattr(auth_mod, "PHONE_LOGIN_ENABLED", True)
    req_otp = client.post("/auth/phone/request-otp", json={"phone": "+15551234567"})
    assert req_otp.status_code == 200
    assert client.post("/auth/phone/verify-otp", json={"phone": "+15551234567", "otp": "000000"}).status_code == 400

    # Logout
    assert client.post("/auth/logout", headers={"Authorization": f"Bearer {rotated_access}"}).status_code == 200
    assert client.get("/auth/health").status_code == 200


def test_profile_routes_crud_export_and_delete(auth_client, tmp_path, monkeypatch):
    client, db = auth_client

    reg = client.post("/auth/register", json={
        "name": "Bob Profile",
        "email": "bob@example.com",
        "password": "Password123",
    })
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    hdrs = {"Authorization": f"Bearer {token}"}

    assert client.get("/profile/me", headers=hdrs).status_code == 200
    assert client.put("/profile/me", headers=hdrs, json={"name": "Bobby", "bio": "Systems engineer"}).status_code == 200
    assert client.put("/profile/location", headers=hdrs, json={"city": "Austin", "country": "US", "timezone": "CST"}).status_code == 200
    assert client.put("/profile/professional", headers=hdrs, json={"job_title": "Staff Eng", "company": "Optraq", "experience_level": "Senior"}).status_code == 200
    assert client.put("/profile/social-links", headers=hdrs, json={"github": "bobby", "linkedin": "bobby", "twitter": "bobby", "website": "optraq.dev"}).status_code == 200
    assert client.patch("/profile/preferences", headers=hdrs, json={"theme": "dark"}).status_code == 200
    assert client.post("/profile/change-password", headers=hdrs, json={"current_password": "Password123", "new_password": "Password456"}).status_code == 200

    # Phone set/resend + connected accounts
    assert client.post("/profile/phone/set", headers=hdrs, json={"phone": "+15559876543"}).status_code == 200
    assert client.post("/profile/phone/resend", headers=hdrs).status_code == 200
    assert client.get("/profile/connected-accounts", headers=hdrs).status_code == 200
    assert client.get("/profile/login-history", headers=hdrs).status_code == 200
    assert client.get("/profile/analytics", headers=hdrs).status_code == 200
    assert client.get("/profile/active-sessions", headers=hdrs).status_code == 200

    # Avatar upload
    monkeypatch.setattr("api.profile_routes._avatars_dir", lambda: str(tmp_path))
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    up = client.post("/profile/avatar", headers=hdrs, files={"file": ("avatar.png", io.BytesIO(png_bytes), "image/png")})
    assert up.status_code in (200, 404)
    up2 = client.post("/profile/upload-avatar", headers=hdrs, files={"file": ("avatar.png", io.BytesIO(png_bytes), "image/png")})
    assert up2.status_code == 200

    # Exports (JSON + PDF + demo PDF)
    assert client.get("/profile/export", headers=hdrs).status_code == 200
    pdf_r = client.get("/profile/export-pdf", headers=hdrs)
    assert pdf_r.status_code == 200 and pdf_r.content.startswith(b"%PDF")
    demo_r = client.get("/profile/export-pdf-demo")
    assert demo_r.status_code == 200 and demo_r.content.startswith(b"%PDF")

    # Delete account
    assert client.delete("/profile/me", headers=hdrs).status_code == 204


def test_oauth_routes_dev_and_callbacks(auth_client, monkeypatch):
    client, db = auth_client

    # Dev mock start flows (Google & GitHub) + disabled providers (Facebook & LinkedIn)
    monkeypatch.setenv("APP_ENV", "testing")
    assert client.get("/auth/oauth/google/start?dev_mock=1").status_code == 200
    assert client.get("/auth/oauth/github/start?dev_mock=1&mode=popup").status_code == 200
    assert client.get("/auth/oauth/facebook/start").status_code == 404
    assert client.get("/auth/oauth/linkedin/start").status_code == 404

    # Real Google & GitHub callback flows with mocked HTTP responses
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "gid-1")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "gsec-1")
    monkeypatch.setenv("GITHUB_CLIENT_ID", "ghid-1")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "ghsec-1")

    with respx.mock(assert_all_called=False) as mock_http:
        mock_http.post("https://oauth2.googleapis.com/token").mock(
            return_value=httpx.Response(200, json={"id_token": "idt", "access_token": "gat"})
        )
        mock_http.get("https://oauth2.googleapis.com/tokeninfo").mock(
            return_value=httpx.Response(200, json={"aud": "gid-1", "email": "g@example.com", "name": "G User", "sub": "gsub1"})
        )
        gr = client.get("/auth/oauth/google/callback?code=abc")
        assert gr.status_code == 200 and "access_token" in gr.json()

        mock_http.post("https://github.com/login/oauth/access_token").mock(
            return_value=httpx.Response(200, json={"access_token": "ghat"})
        )
        mock_http.get("https://api.github.com/user").mock(
            return_value=httpx.Response(200, json={"id": 99, "login": "octo", "email": None})
        )
        mock_http.get("https://api.github.com/user/emails").mock(
            return_value=httpx.Response(200, json=[{"email": "gh@example.com", "primary": True, "verified": True}])
        )
        ghr = client.get("/auth/oauth/github/callback?code=xyz")
        assert ghr.status_code == 200 and "access_token" in ghr.json()
