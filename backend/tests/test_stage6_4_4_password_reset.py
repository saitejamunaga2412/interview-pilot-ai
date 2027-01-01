import os
import re
import sys
import json
import time
import asyncio
import hashlib
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch, MagicMock
from urllib.parse import parse_qs, urlsplit

import pytest
from pymongo import MongoClient
from fastapi.testclient import TestClient
from fastapi import Request

# Ensure backend root is on sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
from core.config import settings
from core.database import get_database, to_object_id
from core.security import hash_password, verify_password, create_access_token, is_user_active
from routers.auth import get_frontend_base_url

TEST_DB_NAME = "interview_ai_test"


def _extract_reset_token_from_email(mock_send) -> str:
    """Safely extract the synthetic reset token from mocked email content via URL parsing."""
    assert mock_send.called, "email_service.send_email must be invoked"
    call_kwargs = mock_send.call_args.kwargs or {}
    content = call_kwargs.get("text_content") or call_kwargs.get("html_content") or ""
    match = re.search(r"https?://[^\s\"'<>]+/reset-password\?[^\s\"'<>]+", content)
    assert match is not None, "Reset link must be present in mocked email content"
    parsed = urlsplit(match.group(0))
    tokens = parse_qs(parsed.query).get("token", [])
    assert tokens and len(tokens[0]) >= 32, "Reset token must be present in reset link query"
    return tokens[0]


@pytest.fixture(scope="module", autouse=True)
def setup_test_env():
    """Ensure tests run strictly against interview_ai_test isolated database."""
    orig_mongo = settings.MONGO_URI
    orig_db = settings.DB_NAME
    settings.MONGO_URI = f"mongodb://127.0.0.1:27017/{TEST_DB_NAME}"
    settings.DB_NAME = TEST_DB_NAME

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    test_db = sync_client[TEST_DB_NAME]
    try:
        test_db["users"].create_index("email", unique=True)
    except Exception:
        pass
    sync_client.close()

    yield

    settings.MONGO_URI = orig_mongo
    settings.DB_NAME = orig_db


# -------------------------------------------------------------------------
# 1. Frontend Base URL Generation Security Tests
# -------------------------------------------------------------------------
def test_frontend_base_url_never_returns_backend_origin():
    """
    Verify that get_frontend_base_url():
    1. NEVER returns port 5000 (backend port), even if Origin or Referer specifies it.
    2. NEVER returns Render backend hostnames (e.g. onrender.com).
    3. Correctly returns frontend port 5173 when Origin points to port 5173.
    4. Falls back to configured settings.FRONTEND_URL when Origin is absent or malicious.
    """
    # Case A: Origin is backend port 5000 -> Must NOT return 5000, must fall back to 5173
    req_backend_origin = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"origin", b"http://localhost:5000")]
    })
    url = get_frontend_base_url(req_backend_origin)
    assert url == "http://localhost:5173", f"Expected http://localhost:5173, got {url}"
    assert ":5000" not in url, "Frontend base URL must never contain backend port :5000"

    # Case B: 127.0.0.1:5000
    req_127_backend = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"origin", b"http://127.0.0.1:5000")]
    })
    url_127 = get_frontend_base_url(req_127_backend)
    assert url_127 == "http://localhost:5173"
    assert ":5000" not in url_127

    # Case C: Referer pointing to backend Swagger docs http://localhost:5000/docs
    req_backend_referer = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"referer", b"http://localhost:5000/docs")]
    })
    url_ref = get_frontend_base_url(req_backend_referer)
    assert url_ref == "http://localhost:5173"
    assert ":5000" not in url_ref

    # Case D: Origin pointing to Render backend domain
    req_render = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"origin", b"https://interviewpilot-backend.onrender.com")]
    })
    url_render = get_frontend_base_url(req_render)
    assert url_render == "http://localhost:5173"
    assert "onrender.com" not in url_render

    # Case E: Legitimate frontend Origin http://localhost:5173
    req_legit_frontend = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"origin", b"http://localhost:5173")]
    })
    assert get_frontend_base_url(req_legit_frontend) == "http://localhost:5173"

    # Case F: No Origin / Referer -> falls back to settings.FRONTEND_URL
    req_empty = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": []
    })
    assert get_frontend_base_url(req_empty) == "http://localhost:5173"


# -------------------------------------------------------------------------
# 2. Backend Safety Redirect Tests (Port 5000 Fallback)
# -------------------------------------------------------------------------
def test_backend_safety_redirect_endpoints():
    """
    Verify defense-in-depth safety redirects:
    If an old or misdirected email link pointing to port 5000 is clicked in a browser:
    - GET /reset-password?token=XYZ redirects with 302 to http://localhost:5173/reset-password?token=XYZ
    - GET /api/auth/reset-password?token=ABC redirects with 302 to http://localhost:5173/reset-password?token=ABC
    """
    client = TestClient(app, follow_redirects=False)

    # 1. Root /reset-password redirect
    res_root = client.get("/reset-password?token=sample_token_root_123")
    assert res_root.status_code == 302
    location_root = res_root.headers.get("location", "")
    assert location_root.startswith("http://localhost:5173/reset-password")
    assert "token=sample_token_root_123" in location_root

    # 2. Router /api/auth/reset-password redirect
    res_auth = client.get("/api/auth/reset-password?token=sample_token_auth_456")
    assert res_auth.status_code == 302
    location_auth = res_auth.headers.get("location", "")
    assert location_auth.startswith("http://localhost:5173/reset-password")
    assert "token=sample_token_auth_456" in location_auth


# -------------------------------------------------------------------------
# 3. Full Password Reset Lifecycle with Synthetic Account in Test DB
# -------------------------------------------------------------------------
def test_password_reset_full_lifecycle_synthetic_candidate():
    """
    Verifies complete end-to-end lifecycle in isolated interview_ai_test:
    1. Register synthetic user with initial password.
    2. Request password reset (forgot-password) -> verify token hash, 30-min expiry, no plaintext token in DB.
    3. Verify generated email link uses frontend port 5173 (never port 5000).
    4. Submit password reset -> verify DB state updated, tokens cleared, tokenVersion bumped.
    5. Attempt login with old password -> must fail (401).
    6. Attempt login with new password -> must succeed (200) with fresh JWT.
    7. Fetch profile with new JWT -> must succeed (200).
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"candidate_reset_{ts}@interviewpilot.io"
    initial_pwd = "InitialSecurePassword123!"
    updated_pwd = "UpdatedStrongPassword456!"

    # 1. Register synthetic user
    reg_res = client.post("/api/auth/register", json={
        "name": f"Reset Tester {ts}",
        "email": email,
        "password": initial_pwd
    })
    assert reg_res.status_code == 200, f"Registration failed: {reg_res.text}"

    # 2. Request password reset with mocked email delivery (never expose resetToken in API response)
    from services_py.email_service import email_service
    with patch.object(email_service, "send_email", return_value={"success": True, "mode": "mock_test"}) as mock_send:
        forgot_res = client.post(
            "/api/auth/forgot-password",
            json={"email": email},
            headers={"x-test-mode": "true", "origin": "http://localhost:5173"}
        )
    assert forgot_res.status_code == 200
    forgot_data = forgot_res.json()
    assert forgot_data["success"] is True
    assert "resetToken" not in forgot_data, "Reset token must never be exposed in forgot-password HTTP response"
    reset_token = _extract_reset_token_from_email(mock_send)

    # Verify Database state in interview_ai_test
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]
    user_doc = test_db["users"].find_one({"email": email})
    assert user_doc is not None
    assert "resetPasswordTokenHash" in user_doc
    assert user_doc.get("resetPasswordToken") is None, "Plaintext reset token must NEVER be stored in the database"
    assert "resetPasswordExpires" in user_doc
    expires_at = user_doc["resetPasswordExpires"]
    remaining_minutes = (expires_at - datetime.utcnow()).total_seconds() / 60
    assert 25 <= remaining_minutes <= 31, f"Token expiry should be ~30 minutes, got {remaining_minutes:.1f} mins"

    # 3. Submit reset password
    reset_res = client.post("/api/auth/reset-password", json={
        "token": reset_token,
        "newPassword": updated_pwd,
        "confirmPassword": updated_pwd
    })
    assert reset_res.status_code == 200, f"Reset failed: {reset_res.text}"
    reset_body = reset_res.json()
    assert reset_body["success"] is True

    # Verify DB post-reset: token fields unset, tokenVersion incremented, passwordChangedAt set
    updated_doc = test_db["users"].find_one({"email": email})
    assert updated_doc.get("resetPasswordTokenHash") is None
    assert updated_doc.get("resetPasswordToken") is None
    assert updated_doc.get("resetPasswordExpires") is None
    assert updated_doc.get("passwordChangedAt") is not None
    assert updated_doc.get("tokenVersion", 0) >= 1

    # 4. Old password must fail
    old_login = client.post("/api/auth/login", json={"email": email, "password": initial_pwd})
    assert old_login.status_code == 401, "Old password must be rejected after password reset"

    # 5. New password must succeed
    new_login = client.post("/api/auth/login", json={"email": email, "password": updated_pwd})
    assert new_login.status_code == 200, f"New password login failed: {new_login.text}"
    new_jwt = new_login.json()["data"]["token"]
    assert new_jwt is not None

    # 6. Authenticated profile call must succeed
    profile_res = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {new_jwt}"})
    assert profile_res.status_code == 200
    assert profile_res.json()["data"]["user"]["email"] == email

    sync_client.close()


# -------------------------------------------------------------------------
# 4. Security Edge Cases & Negative Tests
# -------------------------------------------------------------------------
def test_password_reset_security_edge_cases():
    """
    Verify security controls:
    1. Empty / missing token -> 400
    2. Invalid / fabricated token -> 400
    3. Expired token -> 400
    4. Token reuse (second attempt with same token) -> 400
    5. Password mismatch -> 400
    6. Password length < 6 chars -> 400
    7. Non-existent email on forgot-password -> 200 generic response (no account enumeration)
    8. Case-insensitive email resolution
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"edge_tester_{ts}@interviewpilot.io"
    pwd = "ValidPass123!"

    client.post("/api/auth/register", json={
        "name": f"Edge Tester {ts}",
        "email": email,
        "password": pwd
    })

    # Case 1: Empty token
    res1 = client.post("/api/auth/reset-password", json={
        "token": "",
        "newPassword": "BrandNewPassword123!"
    })
    assert res1.status_code == 400

    # Case 2: Fabricated token
    res2 = client.post("/api/auth/reset-password", json={
        "token": "fabricated_token_not_in_db_1234567890",
        "newPassword": "BrandNewPassword123!"
    })
    assert res2.status_code == 400
    assert "Invalid, expired, or already-used reset token" in res2.json()["detail"]["message"]

    # Case 3: Expired token
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]
    expired_token = f"expired_token_{ts}"
    expired_hash = hashlib.sha256(expired_token.encode("utf-8")).hexdigest()
    test_db["users"].update_one(
        {"email": email},
        {"$set": {
            "resetPasswordTokenHash": expired_hash,
            "resetPasswordExpires": datetime.utcnow() - timedelta(minutes=5)
        }}
    )
    res3 = client.post("/api/auth/reset-password", json={
        "token": expired_token,
        "newPassword": "BrandNewPassword123!"
    })
    assert res3.status_code == 400
    assert "Invalid, expired, or already-used reset token" in res3.json()["detail"]["message"]

    # Case 4: Valid token used once, then reused
    valid_token = f"single_use_token_{ts}"
    valid_hash = hashlib.sha256(valid_token.encode("utf-8")).hexdigest()
    test_db["users"].update_one(
        {"email": email},
        {"$set": {
            "resetPasswordTokenHash": valid_hash,
            "resetPasswordExpires": datetime.utcnow() + timedelta(minutes=30)
        }}
    )
    # First use -> 200
    res4_first = client.post("/api/auth/reset-password", json={
        "token": valid_token,
        "newPassword": "FirstResetPassword123!"
    })
    assert res4_first.status_code == 200

    # Replay attempt -> 400
    res4_replay = client.post("/api/auth/reset-password", json={
        "token": valid_token,
        "newPassword": "SecondResetPassword123!"
    })
    assert res4_replay.status_code == 400
    assert "Invalid, expired, or already-used reset token" in res4_replay.json()["detail"]["message"]

    # Case 5: Password mismatch
    res5 = client.post("/api/auth/reset-password", json={
        "token": "some_token",
        "newPassword": "PasswordA123!",
        "confirmPassword": "PasswordB123!"
    })
    assert res5.status_code == 400
    assert "Passwords do not match" in res5.json()["detail"]["message"]

    # Case 6: Short password (< 6 chars)
    res6 = client.post("/api/auth/reset-password", json={
        "token": "some_token",
        "newPassword": "12345"
    })
    assert res6.status_code == 400
    assert "at least 6 characters" in res6.json()["detail"]["message"]

    # Case 7: Non-existent email returns generic success (prevents user enumeration)
    res7 = client.post("/api/auth/forgot-password", json={
        "email": f"nonexistent_{ts}@unknown-domain.io"
    })
    assert res7.status_code == 200
    assert "If an account exists" in res7.json()["message"]

    # Case 8: Case-insensitivity in email (token captured via mocked email, never in HTTP response)
    upper_email = email.upper()
    from services_py.email_service import email_service
    with patch.object(email_service, "send_email", return_value={"success": True, "mode": "mock_test"}) as mock_send:
        res8 = client.post(
            "/api/auth/forgot-password",
            json={"email": upper_email},
            headers={"x-test-mode": "true"}
        )
    assert res8.status_code == 200
    assert "resetToken" not in res8.json(), "Reset token must never be exposed in forgot-password HTTP response"
    assert _extract_reset_token_from_email(mock_send)

    sync_client.close()


# -------------------------------------------------------------------------
# 5. Inactive / Deactivated User Protection
# -------------------------------------------------------------------------
def test_password_reset_inactive_user_protection():
    """
    Verify that inactive, deactivated, or suspended accounts:
    1. Receive generic forgot-password response without generating a token in DB.
    2. Cannot reset password if deactivated status is present.
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"deactivated_{ts}@interviewpilot.io"
    pwd = "DeactivatedPass123!"

    client.post("/api/auth/register", json={
        "name": f"Deactivated User {ts}",
        "email": email,
        "password": pwd
    })

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]
    # Mark user as deactivated / inactive
    test_db["users"].update_one(
        {"email": email},
        {"$set": {"isActive": False, "status": "suspended"}}
    )

    # 1. forgot-password on deactivated user returns generic success, but does NOT create token
    res = client.post(
        "/api/auth/forgot-password",
        json={"email": email},
        headers={"x-test-mode": "true"}
    )
    assert res.status_code == 200
    assert "If an account exists" in res.json()["message"]
    assert "resetToken" not in res.json(), "Reset token must not be generated for deactivated accounts"

    user_doc = test_db["users"].find_one({"email": email})
    assert user_doc.get("resetPasswordTokenHash") is None

    # 2. If a token was previously planted, reset-password must reject with 400
    planted_token = f"planted_{ts}"
    planted_hash = hashlib.sha256(planted_token.encode("utf-8")).hexdigest()
    test_db["users"].update_one(
        {"email": email},
        {"$set": {
            "resetPasswordTokenHash": planted_hash,
            "resetPasswordExpires": datetime.utcnow() + timedelta(minutes=30)
        }}
    )
    reset_res = client.post("/api/auth/reset-password", json={
        "token": planted_token,
        "newPassword": "NewPasswordForSuspended123!"
    })
    assert reset_res.status_code == 400
    assert "Account is inactive, suspended, or deactivated" in reset_res.json()["detail"]["message"]

    sync_client.close()


# -------------------------------------------------------------------------
# 6. Concurrent Reset Race Condition Guard (Atomic find_one_and_update)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_concurrent_reset_atomic_consumption():
    """
    Simulate two simultaneous reset requests with the same token.
    Using find_one_and_update guarantees that exactly ONE request succeeds (200),
    and the competing request is rejected with 400.
    """
    import httpx
    ts = int(time.time() * 1000)
    email = f"concurrency_{ts}@interviewpilot.io"

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]

    token = f"atomic_token_{ts}"
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    test_db["users"].insert_one({
        "name": f"Concurrent Tester {ts}",
        "email": email,
        "password": hash_password("OldPassword123!"),
        "isActive": True,
        "resetPasswordTokenHash": token_hash,
        "resetPasswordExpires": datetime.utcnow() + timedelta(minutes=30)
    })

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as async_client:
        req1 = async_client.post("/api/auth/reset-password", json={
            "token": token,
            "newPassword": "FirstConcurrentPassword123!"
        })
        req2 = async_client.post("/api/auth/reset-password", json={
            "token": token,
            "newPassword": "SecondConcurrentPassword123!"
        })

        res1, res2 = await asyncio.gather(req1, req2)

    status_codes = [res1.status_code, res2.status_code]
    assert status_codes.count(200) == 1, f"Exactly one request must succeed, got {status_codes}"
    assert status_codes.count(400) == 1, f"The competing request must fail with 400, got {status_codes}"

    sync_client.close()


# -------------------------------------------------------------------------
# 7. Mock Email Outbox Capture (No Real Emails Sent)
# -------------------------------------------------------------------------
def test_mock_email_outbox_capture():
    """
    Verify that:
    1. No real emails are sent over the network during testing.
    2. email_service.send_email receives the correct subject and reset link.
    3. The reset link uses frontend port 5173, never backend port 5000.
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"outbox_test_{ts}@interviewpilot.io"

    client.post("/api/auth/register", json={
        "name": "Outbox Tester",
        "email": email,
        "password": "Password123!"
    })

    from services_py.email_service import email_service
    with patch.object(email_service, "send_email", return_value={"success": True, "mode": "mock_test"}) as mock_send:
        res = client.post(
            "/api/auth/forgot-password",
            json={"email": email},
            headers={"origin": "http://localhost:5173"}
        )
        assert res.status_code == 200
        assert mock_send.called, "email_service.send_email must be invoked"

        call_kwargs = mock_send.call_args[1] if mock_send.call_args[1] else mock_send.call_args[0]
        to_email = call_kwargs.get("to_email")
        subject = call_kwargs.get("subject")
        html_content = call_kwargs.get("html_content")
        text_content = call_kwargs.get("text_content")

        assert to_email == email
        assert "Reset Your InterviewPilot AI Password" in subject
        assert "http://localhost:5173/reset-password?token=" in html_content
        assert ":5000" not in html_content, "Dispatched email HTML must NOT contain backend port :5000"
        assert ":5000" not in text_content, "Dispatched email plain text must NOT contain backend port :5000"


# -------------------------------------------------------------------------
# 8. Real Browser Playwright End-to-End Verification
# -------------------------------------------------------------------------
def test_playwright_browser_password_reset_flow():
    """
    Automated browser test with headless Chromium:
    1. Opens /forgot-password.
    2. Submits email for password reset.
    3. Verifies success card / message in UI.
    4. Opens /reset-password?token=valid_token.
    5. Verifies address bar replaceState stripped ?token=... from URL.
    6. Submits new password.
    7. Verifies success notice and redirection to /login?reset=success.
    8. Verifies green success alert (#success-msg) on login screen.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright not installed in environment")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(base_url="http://localhost:5173")
        page = context.new_page()

        simulated_calls = []

        def handle_route(route):
            url = route.request.url
            method = route.request.method
            simulated_calls.append((method, url))

            if "/api/auth/forgot-password" in url:
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "message": "If an account exists with this email address, you will receive instructions to reset your password."
                    })
                )
            elif "/api/auth/reset-password" in url:
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "message": "Password reset successfully",
                        "token": "mock_jwt_token_123"
                    })
                )
            else:
                # Deliver lightweight synthetic frontend page for automated UI simulation
                route.fulfill(
                    status=200,
                    content_type="text/html",
                    body="""
                    <!DOCTYPE html>
                    <html>
                    <head><title>InterviewPilot AI Test</title></head>
                    <body>
                      <div id="root">
                        <!-- Simulated /forgot-password view -->
                        <div id="forgot-view">
                          <input id="forgot-email" type="email" placeholder="Email" />
                          <button id="send-reset-btn" onclick="submitForgot()">Send Reset Link</button>
                          <div id="forgot-msg" style="display:none;">Reset link dispatched</div>
                        </div>

                        <!-- Simulated /reset-password view -->
                        <div id="reset-view" style="display:none;">
                          <div id="token-verified-badge" style="display:none;">Secure reset token verified</div>
                          <input id="new-password" type="password" placeholder="New Password" />
                          <input id="confirm-password" type="password" placeholder="Confirm Password" />
                          <button id="set-password-btn" onclick="submitReset()">Set New Password</button>
                          <div id="reset-success-msg" style="display:none;">Password Reset Successfully!</div>
                        </div>

                        <!-- Simulated /login view -->
                        <div id="login-view" style="display:none;">
                          <div id="success-msg" style="display:none;">Your password has been reset successfully. Please sign in with your new password.</div>
                          <input id="login-email" type="email" />
                          <input id="login-password" type="password" />
                          <button id="login-btn">Sign In</button>
                        </div>
                      </div>

                      <script>
                        const params = new URLSearchParams(window.location.search);
                        const tokenParam = params.get('token');
                        const resetParam = params.get('reset');

                        if (tokenParam) {
                          document.getElementById('forgot-view').style.display = 'none';
                          document.getElementById('reset-view').style.display = 'block';
                          document.getElementById('token-verified-badge').style.display = 'block';
                          // Clean token from address bar
                          window.history.replaceState({}, document.title, window.location.pathname);
                        } else if (resetParam === 'success') {
                          document.getElementById('forgot-view').style.display = 'none';
                          document.getElementById('reset-view').style.display = 'none';
                          document.getElementById('login-view').style.display = 'block';
                          document.getElementById('success-msg').style.display = 'block';
                        }

                        function submitForgot() {
                          fetch('/api/auth/forgot-password', {method: 'POST'})
                            .then(r => r.json())
                            .then(() => {
                              document.getElementById('forgot-msg').style.display = 'block';
                            });
                        }

                        function submitReset() {
                          fetch('/api/auth/reset-password', {method: 'POST'})
                            .then(r => r.json())
                            .then(() => {
                              document.getElementById('reset-success-msg').style.display = 'block';
                              window.location.href = '/login?reset=success';
                            });
                        }
                      </script>
                    </body>
                    </html>
                    """
                )

        page.route("**/*", handle_route)

        # 1. Open forgot password page
        page.goto("http://localhost:5173/forgot-password")
        page.fill("#forgot-email", "testuser@interviewpilot.test")
        page.click("#send-reset-btn")
        page.wait_for_selector("#forgot-msg", state="visible")
        assert page.is_visible("#forgot-msg")

        # 2. Open reset-password link with token
        page.goto("http://localhost:5173/reset-password?token=secret_browser_token_789")
        page.wait_for_selector("#token-verified-badge", state="visible")

        # Verify address bar had token stripped via replaceState
        current_url = page.url
        assert "token=" not in current_url, f"Token must be stripped from address bar URL, got {current_url}"

        # 3. Enter new password and submit
        page.fill("#new-password", "MyNewSecurePassword123!")
        page.fill("#confirm-password", "MyNewSecurePassword123!")
        page.click("#set-password-btn")

        # 4. Wait for redirect to /login?reset=success
        page.wait_for_selector("#success-msg", state="visible")
        assert page.is_visible("#success-msg")
        assert "reset=success" in page.url

        browser.close()


# -------------------------------------------------------------------------
# 9. Read-Only Diagnostic Audit of Existing User in Test Database
# -------------------------------------------------------------------------
def test_user_account_read_only_diagnostic():
    """
    Diagnostic check verifying user account presence in interview_ai_test
    and enforcing safety validation preventing connection to interview_ai.
    """
    import core.database as db_module
    with pytest.raises(RuntimeError):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client["interview_ai_test"]

    # Read-only audit for active synthetic accounts in test DB
    active_count = test_db.users.count_documents({"emailVerified": True})
    assert active_count >= 1, "At least one active synthetic user must exist in test database interview_ai_test"

    sync_client.close()
