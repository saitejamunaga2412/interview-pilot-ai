import os
import re
import sys
import json
import time
import asyncio
import hashlib
import secrets
import logging
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from pymongo import MongoClient
from fastapi.testclient import TestClient
from fastapi import Request

# Ensure backend root is on sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app, SensitiveQueryFilter
from core.config import settings
from core.database import get_database, to_object_id
from core.security import hash_password, verify_password, create_access_token, decode_token, is_user_active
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
    orig_env = settings.ENV
    orig_frontend = settings.FRONTEND_URL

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
    settings.ENV = orig_env
    settings.FRONTEND_URL = orig_frontend


# -------------------------------------------------------------------------
# Test A: Plaintext Legacy Reset Tokens Are Rejected
# -------------------------------------------------------------------------
def test_a_plaintext_legacy_reset_tokens_rejected():
    """
    Verify that if a document in MongoDB contains a legacy plaintext 'resetPasswordToken',
    supplying that token to /api/auth/reset-password fails with 400.
    Plaintext tokens must NEVER be accepted.
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"legacy_token_{ts}@interviewpilot.io"
    old_password = "OldLegacyPassword123!"

    client.post("/api/auth/register", json={
        "name": "Legacy Tester",
        "email": email,
        "password": old_password
    })

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]

    legacy_raw_token = f"legacy_plaintext_token_{ts}"
    # Plant ONLY the plaintext field without a valid resetPasswordTokenHash
    test_db["users"].update_one(
        {"email": email},
        {"$set": {
            "resetPasswordToken": legacy_raw_token,
            "resetPasswordExpires": datetime.utcnow() + timedelta(minutes=30)
        },
        "$unset": {"resetPasswordTokenHash": ""}}
    )

    # Attempt reset using the plaintext token
    res = client.post("/api/auth/reset-password", json={
        "token": legacy_raw_token,
        "newPassword": "NewAttemptedPassword123!"
    })
    assert res.status_code == 400
    assert "Invalid, expired, or already-used reset token" in res.json()["detail"]["message"]

    # Verify password was NOT changed
    user_doc = test_db["users"].find_one({"email": email})
    assert verify_password(old_password, user_doc["password"]) is True
    assert verify_password("NewAttemptedPassword123!", user_doc["password"]) is False

    sync_client.close()


# -------------------------------------------------------------------------
# Test B: SHA-256 Reset-Token Hashes Work
# -------------------------------------------------------------------------
def test_b_sha256_reset_token_hashes_work():
    """
    Verify that when the database stores only SHA-256 hashes of reset tokens,
    submitting the corresponding plaintext token successfully updates the password,
    and clears the hash from the database.
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"sha256_test_{ts}@interviewpilot.io"
    initial_pwd = "InitialPassword123!"
    new_pwd = "NewSha256Password456!"

    client.post("/api/auth/register", json={
        "name": "SHA256 Tester",
        "email": email,
        "password": initial_pwd
    })

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    test_db["users"].update_one(
        {"email": email},
        {"$set": {
            "resetPasswordTokenHash": token_hash,
            "resetPasswordExpires": datetime.utcnow() + timedelta(minutes=30)
        },
        "$unset": {"resetPasswordToken": ""}}
    )

    res = client.post("/api/auth/reset-password", json={
        "token": raw_token,
        "newPassword": new_pwd,
        "confirmPassword": new_pwd
    })
    assert res.status_code == 200
    assert res.json()["success"] is True

    # Verify DB: token hash unset, password updated
    user_doc = test_db["users"].find_one({"email": email})
    assert user_doc.get("resetPasswordTokenHash") is None
    assert user_doc.get("resetPasswordToken") is None
    assert verify_password(new_pwd, user_doc["password"]) is True

    sync_client.close()


# -------------------------------------------------------------------------
# Test C: Production Without FRONTEND_URL Fails Safely
# -------------------------------------------------------------------------
def test_c_production_without_frontend_url_fails_safely():
    """
    Verify that in production (ENV='production'), if FRONTEND_URL is missing or empty,
    get_frontend_base_url() raises a RuntimeError instead of generating localhost or empty links.
    """
    orig_env = settings.ENV
    orig_url = settings.FRONTEND_URL
    try:
        settings.ENV = "production"
        settings.FRONTEND_URL = ""

        with pytest.raises(RuntimeError) as exc_info:
            get_frontend_base_url()
        assert "Production environment requires a valid HTTPS FRONTEND_URL" in str(exc_info.value)
    finally:
        settings.ENV = orig_env
        settings.FRONTEND_URL = orig_url


# -------------------------------------------------------------------------
# Test D: Production Reset Links Always Use HTTPS
# -------------------------------------------------------------------------
def test_d_production_reset_links_always_use_https():
    """
    Verify that in production, get_frontend_base_url() strictly enforces HTTPS.
    If an HTTP URL is supplied, it is rejected and fails safely.
    """
    orig_env = settings.ENV
    orig_url = settings.FRONTEND_URL
    try:
        settings.ENV = "production"

        # Case 1: Insecure HTTP URL in production -> Rejected
        settings.FRONTEND_URL = "http://insecure.interviewpilot.ai"
        with pytest.raises(RuntimeError):
            get_frontend_base_url()

        # Case 2: Secure HTTPS URL in production -> Accepted
        settings.FRONTEND_URL = "https://app.interviewpilot.ai"
        resolved = get_frontend_base_url()
        assert resolved == "https://app.interviewpilot.ai"
        assert resolved.startswith("https://")
    finally:
        settings.ENV = orig_env
        settings.FRONTEND_URL = orig_url


# -------------------------------------------------------------------------
# Test E: Production Reset Links Never Use Localhost
# -------------------------------------------------------------------------
def test_e_production_reset_links_never_use_localhost():
    """
    Verify that in production, localhost or 127.0.0.1 is strictly rejected.
    """
    orig_env = settings.ENV
    orig_url = settings.FRONTEND_URL
    try:
        settings.ENV = "production"
        settings.FRONTEND_URL = "https://localhost:5173"
        with pytest.raises(RuntimeError):
            get_frontend_base_url()

        settings.FRONTEND_URL = "https://127.0.0.1:5173"
        with pytest.raises(RuntimeError):
            get_frontend_base_url()
    finally:
        settings.ENV = orig_env
        settings.FRONTEND_URL = orig_url


# -------------------------------------------------------------------------
# Test F: Backend Origins and Ports Are Rejected
# -------------------------------------------------------------------------
def test_f_backend_origins_and_ports_are_rejected():
    """
    Verify that neither backend port :5000 nor backend Render domains can be returned
    as the frontend base URL, regardless of Origin or Referer.
    """
    # 1. Origin with port 5000
    req_5000 = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"origin", b"http://localhost:5000")]
    })
    assert get_frontend_base_url(req_5000) == "http://localhost:5173"
    assert ":5000" not in get_frontend_base_url(req_5000)

    # 2. Origin with backend Render domain
    req_render = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"origin", b"https://interviewpilot-backend.onrender.com")]
    })
    assert "onrender.com" not in get_frontend_base_url(req_render)

    # 3. Referer with port 5000 docs
    req_docs = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"referer", b"http://localhost:5000/docs")]
    })
    assert ":5000" not in get_frontend_base_url(req_docs)


# -------------------------------------------------------------------------
# Test G: Arbitrary Origin and Referer Cannot Control Reset Links
# -------------------------------------------------------------------------
def test_g_arbitrary_origin_and_referer_cannot_control_reset_links():
    """
    Verify that an attacker supplying an arbitrary Origin or Referer cannot poison
    the password-reset link destination.
    """
    # 1. Attacker domain in dev
    req_evil_dev = Request({
        "type": "http",
        "method": "POST",
        "path": "/api/auth/forgot-password",
        "headers": [(b"origin", b"https://evil-phishing-attacker.com")]
    })
    resolved_dev = get_frontend_base_url(req_evil_dev)
    assert "evil-phishing-attacker.com" not in resolved_dev
    assert resolved_dev == "http://localhost:5173"

    # 2. Attacker domain in prod
    orig_env = settings.ENV
    orig_url = settings.FRONTEND_URL
    try:
        settings.ENV = "production"
        settings.FRONTEND_URL = "https://placement.interviewpilot.ai"

        req_evil_prod = Request({
            "type": "http",
            "method": "POST",
            "path": "/api/auth/forgot-password",
            "headers": [(b"origin", b"https://evil-phishing-attacker.com")]
        })
        resolved_prod = get_frontend_base_url(req_evil_prod)
        assert resolved_prod == "https://placement.interviewpilot.ai"
        assert "evil-phishing-attacker.com" not in resolved_prod
    finally:
        settings.ENV = orig_env
        settings.FRONTEND_URL = orig_url


# -------------------------------------------------------------------------
# Test H: Legacy Backend-Port Redirects Use No-Store and No-Referrer
# -------------------------------------------------------------------------
def test_h_legacy_backend_port_redirects_security_headers():
    """
    Verify that GET /reset-password and GET /api/auth/reset-password:
    1. Returns HTTP 302 Found redirecting to the frontend.
    2. Enforces Cache-Control: no-store, no-cache, must-revalidate, max-age=0.
    3. Enforces Referrer-Policy: no-referrer.
    4. Enforces Pragma: no-cache.
    5. Safely forwards the token query parameter without allowing open redirects.
    """
    client = TestClient(app, follow_redirects=False)

    # 1. Root /reset-password
    res1 = client.get("/reset-password?token=sec_token_redirect_123")
    assert res1.status_code == 302
    assert "no-store" in res1.headers.get("cache-control", "").lower()
    assert res1.headers.get("referrer-policy") == "no-referrer"
    assert res1.headers.get("pragma") == "no-cache"
    assert res1.headers.get("location") == "http://localhost:5173/reset-password?token=sec_token_redirect_123"

    # 2. Router /api/auth/reset-password
    res2 = client.get("/api/auth/reset-password?token=sec_token_redirect_456")
    assert res2.status_code == 302
    assert "no-store" in res2.headers.get("cache-control", "").lower()
    assert res2.headers.get("referrer-policy") == "no-referrer"
    assert res2.headers.get("pragma") == "no-cache"
    assert res2.headers.get("location") == "http://localhost:5173/reset-password?token=sec_token_redirect_456"

    # 3. Open-redirect attack attempt via query parameter is not honored
    res3 = client.get("/reset-password?redirect=https://evil.com&token=safe_token")
    assert res3.status_code == 302
    assert "evil.com" not in res3.headers.get("location")
    assert res3.headers.get("location").startswith("http://localhost:5173/reset-password")


# -------------------------------------------------------------------------
# Test I: Reset Tokens Are Not Exposed in Application Logs
# -------------------------------------------------------------------------
def test_i_reset_tokens_not_exposed_in_logs():
    """
    Verify that SensitiveQueryFilter redacts sensitive parameters (token, code, ticket, state)
    from log records, and that error responses do not echo secret tokens.
    """
    filt = SensitiveQueryFilter()

    # Create dummy LogRecord simulating Uvicorn access log
    record = logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg='%s - "%s" %s',
        args=("127.0.0.1:51234", "GET /reset-password?token=SUPER_SECRET_TOKEN_999 HTTP/1.1", 302),
        exc_info=None
    )

    filt.filter(record)
    formatted = record.msg % record.args
    assert "SUPER_SECRET_TOKEN_999" not in formatted
    assert "token=[REDACTED]" in formatted

    # Verify endpoint error response does not echo the token back
    client = TestClient(app)
    bad_token = "SECRET_TOKEN_NOT_IN_DB_XYZ"
    res = client.post("/api/auth/reset-password", json={
        "token": bad_token,
        "newPassword": "ValidPassword123!"
    })
    assert res.status_code == 400
    assert bad_token not in res.text


# -------------------------------------------------------------------------
# Test J & K: Session Invalidation (Old JWT Rejected, New JWT Works)
# -------------------------------------------------------------------------
def test_j_and_k_jwt_session_invalidation_after_reset():
    """
    Verify that resetting a password increments tokenVersion and invalidates old sessions:
    1. Register synthetic user.
    2. Save old JWT.
    3. Old JWT accesses /api/auth/profile successfully (200).
    4. Reset the user's password via /api/auth/reset-password.
    5. Old JWT accesses /api/auth/profile again -> REJECTED with 401 Unauthorized.
    6. Log in with new password -> new JWT accesses /api/auth/profile -> SUCCEEDS (200).
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"jwt_inval_{ts}@interviewpilot.io"
    old_pwd = "OldPassword123!"
    new_pwd = "NewPassword456!"

    # 1. Register and get initial JWT
    reg_res = client.post("/api/auth/register", json={
        "name": f"Session Tester {ts}",
        "email": email,
        "password": old_pwd
    })
    assert reg_res.status_code == 200
    old_jwt = reg_res.json()["data"]["token"]

    # 2. Access protected route with old JWT -> 200
    p1 = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {old_jwt}"})
    assert p1.status_code == 200
    assert p1.json()["data"]["user"]["email"] == email

    # 3. Request reset token via mocked email delivery (never exposed in HTTP response)
    from services_py.email_service import email_service
    with patch.object(email_service, "send_email", return_value={"success": True, "mode": "mock_test"}) as mock_send:
        forgot_res = client.post(
            "/api/auth/forgot-password",
            json={"email": email},
            headers={"x-test-mode": "true"}
        )
    assert forgot_res.status_code == 200
    assert "resetToken" not in forgot_res.json()
    reset_token = _extract_reset_token_from_email(mock_send)

    # 4. Perform password reset
    reset_res = client.post("/api/auth/reset-password", json={
        "token": reset_token,
        "newPassword": new_pwd,
        "confirmPassword": new_pwd
    })
    assert reset_res.status_code == 200

    # 5. Access protected route with old JWT -> MUST BE REJECTED with 401
    p2 = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {old_jwt}"})
    assert p2.status_code == 401, f"Expected 401 for invalidated session, got {p2.status_code}: {p2.text}"
    assert "Session has been invalidated" in p2.json()["detail"]["message"]

    # 6. Log in with new password
    login_res = client.post("/api/auth/login", json={
        "email": email,
        "password": new_pwd
    })
    assert login_res.status_code == 200
    new_jwt = login_res.json()["data"]["token"]

    # 7. Access protected route with new JWT -> MUST SUCCEED with 200
    p3 = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {new_jwt}"})
    assert p3.status_code == 200
    assert p3.json()["data"]["user"]["email"] == email


# -------------------------------------------------------------------------
# Test L: Inactive and Deactivated Accounts Cannot Reset Passwords
# -------------------------------------------------------------------------
@pytest.mark.parametrize("status_variant", ["SUSPENDED", "inActive", "Deactivated", "BLOCKED"])
def test_l_inactive_accounts_cannot_reset_passwords(status_variant):
    """
    Verify that accounts with inactive/suspended/deactivated status in mixed casing:
    1. Cannot generate a reset token via /forgot-password (returns generic 200, no token generated).
    2. Cannot redeem a reset token via /reset-password (returns 400).
    3. Do not receive a JWT or get reactivated.
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"inactive_{status_variant.lower()}_{ts}@interviewpilot.io"

    client.post("/api/auth/register", json={
        "name": f"Inactive User {status_variant}",
        "email": email,
        "password": "Password123!"
    })

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]
    test_db["users"].update_one(
        {"email": email},
        {"$set": {"status": status_variant, "isActive": False}}
    )

    # 1. forgot-password does not issue a token
    forgot_res = client.post(
        "/api/auth/forgot-password",
        json={"email": email},
        headers={"x-test-mode": "true"}
    )
    assert forgot_res.status_code == 200
    assert "resetToken" not in forgot_res.json()

    # 2. Plant a valid token hash directly in DB and verify reset-password still rejects it
    raw_tok = f"tok_{status_variant}_{ts}"
    tok_hash = hashlib.sha256(raw_tok.encode("utf-8")).hexdigest()
    test_db["users"].update_one(
        {"email": email},
        {"$set": {
            "resetPasswordTokenHash": tok_hash,
            "resetPasswordExpires": datetime.utcnow() + timedelta(minutes=30)
        }}
    )

    reset_res = client.post("/api/auth/reset-password", json={
        "token": raw_tok,
        "newPassword": "AttemptedNewPassword123!"
    })
    assert reset_res.status_code == 400
    assert "Account is inactive, suspended, or deactivated" in reset_res.json()["detail"]["message"]

    # 3. Account must remain inactive
    user_after = test_db["users"].find_one({"email": email})
    assert user_after.get("isActive") is False
    assert user_after.get("status") == status_variant

    sync_client.close()


# -------------------------------------------------------------------------
# Test M: Complete Password Reset Lifecycle Works
# -------------------------------------------------------------------------
def test_m_complete_password_reset_lifecycle():
    """
    Comprehensive lifecycle:
    Register -> Request Forgot Password -> Reset Password -> Old password fails ->
    New password succeeds -> Profile accessible with new token.
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"lifecycle_{ts}@interviewpilot.io"
    old_p = "InitialLifecyclePass123!"
    new_p = "NewLifecyclePass456!"

    client.post("/api/auth/register", json={
        "name": "Lifecycle Candidate",
        "email": email,
        "password": old_p
    })

    from services_py.email_service import email_service
    with patch.object(email_service, "send_email", return_value={"success": True, "mode": "mock_test"}) as mock_send:
        f_res = client.post(
            "/api/auth/forgot-password",
            json={"email": email},
            headers={"x-test-mode": "true"}
        )
    assert f_res.status_code == 200
    assert "resetToken" not in f_res.json()
    token = _extract_reset_token_from_email(mock_send)

    r_res = client.post("/api/auth/reset-password", json={
        "token": token,
        "newPassword": new_p,
        "confirmPassword": new_p
    })
    assert r_res.status_code == 200

    # Old password fails
    l_old = client.post("/api/auth/login", json={"email": email, "password": old_p})
    assert l_old.status_code == 401

    # New password succeeds
    l_new = client.post("/api/auth/login", json={"email": email, "password": new_p})
    assert l_new.status_code == 200
    jwt_tok = l_new.json()["data"]["token"]

    # Profile succeeds
    prof = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {jwt_tok}"})
    assert prof.status_code == 200


# -------------------------------------------------------------------------
# Test N: Invalid and Expired Reset Tokens Do Not Change Passwords
# -------------------------------------------------------------------------
def test_n_invalid_and_expired_tokens_do_not_change_password():
    """
    Verify that neither invalid nor expired tokens can modify password state.
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"invalid_test_{ts}@interviewpilot.io"
    pwd = "OriginalPassword123!"

    client.post("/api/auth/register", json={
        "name": "Expiry Tester",
        "email": email,
        "password": pwd
    })

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]

    # Expired token
    exp_tok = f"expired_{ts}"
    exp_hash = hashlib.sha256(exp_tok.encode("utf-8")).hexdigest()
    test_db["users"].update_one(
        {"email": email},
        {"$set": {
            "resetPasswordTokenHash": exp_hash,
            "resetPasswordExpires": datetime.utcnow() - timedelta(minutes=10)
        }}
    )

    res = client.post("/api/auth/reset-password", json={
        "token": exp_tok,
        "newPassword": "HackedPassword123!"
    })
    assert res.status_code == 400

    # Verify original password unchanged
    user_doc = test_db["users"].find_one({"email": email})
    assert verify_password(pwd, user_doc["password"]) is True
    assert verify_password("HackedPassword123!", user_doc["password"]) is False

    sync_client.close()


# -------------------------------------------------------------------------
# Test O: Concurrent Reset Requests Allow Only One Password Update
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_o_concurrent_reset_requests_allow_only_one_update():
    """
    Verify atomic single-use: simultaneous competing requests with the same token
    result in exactly ONE 200 OK and ONE 400 Bad Request.
    """
    import httpx
    ts = int(time.time() * 1000)
    email = f"concur_{ts}@interviewpilot.io"

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = sync_client[TEST_DB_NAME]

    raw_token = f"atomic_concurrency_tok_{ts}"
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    test_db["users"].insert_one({
        "name": f"Concurrency Tester {ts}",
        "email": email,
        "password": hash_password("OldPassword123!"),
        "isActive": True,
        "resetPasswordTokenHash": token_hash,
        "resetPasswordExpires": datetime.utcnow() + timedelta(minutes=30)
    })

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as async_client:
        req1 = async_client.post("/api/auth/reset-password", json={
            "token": raw_token,
            "newPassword": "PasswordWinner123!"
        })
        req2 = async_client.post("/api/auth/reset-password", json={
            "token": raw_token,
            "newPassword": "PasswordLoser123!"
        })

        res1, res2 = await asyncio.gather(req1, req2)

    status_codes = [res1.status_code, res2.status_code]
    assert status_codes.count(200) == 1, f"Expected exactly one 200, got {status_codes}"
    assert status_codes.count(400) == 1, f"Expected exactly one 400, got {status_codes}"

    sync_client.close()

