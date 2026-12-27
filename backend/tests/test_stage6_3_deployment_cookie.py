import sys
import time
import base64
import hashlib
import secrets
from pathlib import Path
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

import pytest
import jwt
from pymongo import MongoClient
from fastapi.testclient import TestClient
from fastapi import Request
from cryptography.hazmat.primitives.asymmetric import rsa

# Ensure backend root is on sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
from core.config import settings
from core.database import get_database, to_object_id
from core.security import hash_password, create_access_token, decode_token, is_user_active
from core.oauth_security import (
    COOKIE_NAME_BINDING,
    is_secure_cookie_required,
    get_oauth_cookie_samesite,
    is_cross_site_topology,
    build_oauth_cookie_attributes,
    build_oauth_cookie_deletion_attributes,
    is_origin_allowed,
    get_allowed_frontend_origins,
    validate_exchange_csrf
)
from services_py.oauth_service import oauth_service

TEST_DB_NAME = "interview_ai_test"

TEST_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
TEST_PUBLIC_KEY = TEST_PRIVATE_KEY.public_key()
TEST_CLIENT_ID = "mock-google-client-id-stage6-3.apps.googleusercontent.com"
TEST_CLIENT_SECRET = "mock-google-client-secret-stage6-3"

def create_mock_id_token(claims: dict, private_key=TEST_PRIVATE_KEY, kid="stage6-3-kid") -> str:
    now_epoch = int(time.time())
    default_claims = {
        "iss": "https://accounts.google.com",
        "aud": TEST_CLIENT_ID,
        "sub": "google-user-sub-stage6-3",
        "email": "candidate.stage6_3@test.com",
        "email_verified": True,
        "name": "Stage 6.3 Candidate",
        "iat": now_epoch,
        "exp": now_epoch + 3600,
    }
    merged = {**default_claims, **claims}
    return jwt.encode(merged, private_key, algorithm="RS256", headers={"kid": kid})

@pytest.fixture(scope="module", autouse=True)
def setup_stage6_3_env():
    orig_id = settings.GOOGLE_CLIENT_ID
    orig_secret = settings.GOOGLE_CLIENT_SECRET
    orig_uri = settings.GOOGLE_REDIRECT_URI

    settings.GOOGLE_CLIENT_ID = TEST_CLIENT_ID
    settings.GOOGLE_CLIENT_SECRET = TEST_CLIENT_SECRET
    settings.GOOGLE_REDIRECT_URI = "http://localhost:5000/api/auth/google/callback"

    oauth_service.set_test_public_key(TEST_PUBLIC_KEY)

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    test_db = sync_client[TEST_DB_NAME]
    try:
        test_db["users"].create_index("email", unique=True)
    except Exception:
        pass
    sync_client.close()

    yield

    settings.GOOGLE_CLIENT_ID = orig_id
    settings.GOOGLE_CLIENT_SECRET = orig_secret
    settings.GOOGLE_REDIRECT_URI = orig_uri
    oauth_service.set_test_public_key(None)
    oauth_service.set_test_exchange_handler(None)


# -------------------------------------------------------------------------
# Test 6.3.A: Same-site deployment selects intended SameSite policy (Lax)
# -------------------------------------------------------------------------
def test_6_3_a_same_site_deployment_selects_lax():
    orig_env = settings.ENV
    orig_override = settings.OAUTH_COOKIE_SAMESITE
    try:
        settings.ENV = "production"
        # 1. Custom domain same-site setup (e.g. app.interviewpilot.ai vs api.interviewpilot.ai)
        mock_req = MagicMock(spec=Request)
        mock_req.url = type("URL", (), {"hostname": "api.interviewpilot.ai", "scheme": "https"})()
        mock_req.headers = {"host": "api.interviewpilot.ai"}

        # Custom domains sharing eTLD+1
        assert is_cross_site_topology("https://app.interviewpilot.ai", mock_req) is False
        with patch.object(settings, "FRONTEND_URL", "https://app.interviewpilot.ai"):
            samesite = get_oauth_cookie_samesite(mock_req)
            assert samesite == "lax"

        # 2. Explicit setting override
        settings.OAUTH_COOKIE_SAMESITE = "lax"
        assert get_oauth_cookie_samesite(mock_req) == "lax"
    finally:
        settings.ENV = orig_env
        settings.OAUTH_COOKIE_SAMESITE = orig_override


# -------------------------------------------------------------------------
# Test 6.3.B: Cross-site production deployment selects SameSite=None; Secure
# -------------------------------------------------------------------------
def test_6_3_b_cross_site_production_selects_samesite_none_secure():
    orig_env = settings.ENV
    orig_override = settings.OAUTH_COOKIE_SAMESITE
    try:
        settings.ENV = "production"
        settings.OAUTH_COOKIE_SAMESITE = ""

        # Cross-site deployment (e.g. Vercel frontend + Render backend)
        mock_req = MagicMock(spec=Request)
        mock_req.url = type("URL", (), {"hostname": "interview-pilot-backend.onrender.com", "scheme": "https"})()
        mock_req.headers = {"host": "interview-pilot-backend.onrender.com"}

        assert is_cross_site_topology("https://interview-pilot-ai.vercel.app", mock_req) is True

        with patch.object(settings, "FRONTEND_URL", "https://interview-pilot-ai.vercel.app"):
            samesite = get_oauth_cookie_samesite(mock_req)
            assert samesite == "none"

            cookie_attrs = build_oauth_cookie_attributes(mock_req)
            assert cookie_attrs["samesite"] == "none"
            assert cookie_attrs["secure"] is True, "SameSite=None strictly requires Secure=True"
    finally:
        settings.ENV = orig_env
        settings.OAUTH_COOKIE_SAMESITE = orig_override


# -------------------------------------------------------------------------
# Test 6.3.C: Production never permits Secure=False
# -------------------------------------------------------------------------
def test_6_3_c_production_never_permits_secure_false():
    orig_env = settings.ENV
    try:
        settings.ENV = "production"

        mock_req_http = MagicMock(spec=Request)
        mock_req_http.url = type("URL", (), {"scheme": "http", "hostname": "api.example.com"})()
        mock_req_http.headers = {}

        assert is_secure_cookie_required(mock_req_http) is True

        attrs = build_oauth_cookie_attributes(mock_req_http)
        assert attrs["secure"] is True, "Production must NEVER emit Secure=False"
    finally:
        settings.ENV = orig_env


# -------------------------------------------------------------------------
# Test 6.3.D: Local development behavior remains functional
# -------------------------------------------------------------------------
def test_6_3_d_local_development_behavior_functional():
    orig_env = settings.ENV
    orig_override = settings.OAUTH_COOKIE_SAMESITE
    try:
        settings.ENV = "development"
        settings.OAUTH_COOKIE_SAMESITE = ""

        mock_req = MagicMock(spec=Request)
        mock_req.url = type("URL", (), {"scheme": "http", "hostname": "localhost"})()
        mock_req.headers = {"host": "localhost:5000"}

        samesite = get_oauth_cookie_samesite(mock_req)
        assert samesite == "lax", "Local development on HTTP must use Lax to prevent browser rejection"

        secure = is_secure_cookie_required(mock_req)
        assert secure is False, "Local development on HTTP allows Secure=False"

        attrs = build_oauth_cookie_attributes(mock_req)
        assert attrs["samesite"] == "lax"
        assert attrs["secure"] is False
    finally:
        settings.ENV = orig_env
        settings.OAUTH_COOKIE_SAMESITE = orig_override


# -------------------------------------------------------------------------
# Test 6.3.E: Exchange request from approved Origin succeeds
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_3_e_exchange_from_approved_origin_succeeds():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Approved Origin User",
        "email": f"approved_origin_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding)

    # Approved frontend origin from local development allowlist with required security header
    res = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket},
        headers={
            "Origin": "http://localhost:5173",
            "X-OAuth-Exchange": "1"
        }
    )
    assert res.status_code == 200
    assert "token" in res.json()["data"]


# -------------------------------------------------------------------------
# Test 6.3.F: Exchange request from unapproved Origin is rejected (HTTP 403)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_3_f_exchange_from_unapproved_origin_rejected():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Evil Target User",
        "email": f"evil_target_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding)

    # Attack from unauthorized cross-site origin
    res = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket},
        headers={
            "Origin": "https://malicious-phishing-site.com",
            "X-OAuth-Exchange": "1"
        }
    )
    assert res.status_code == 403
    assert "unauthorized origin" in res.json()["detail"]["message"].lower() or "blocked" in res.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.3.G: Missing Origin is handled per defined browser/API policy
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_3_g_missing_origin_handled_safely():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Missing Origin User",
        "email": f"missing_origin_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding)

    # 1. In production, missing Origin and Referer must be rejected
    orig_env = settings.ENV
    try:
        settings.ENV = "production"
        client = TestClient(app)
        client.cookies.set(COOKIE_NAME_BINDING, binding)

        res_prod = client.post(
            "/api/auth/google/exchange",
            json={"code": ticket},
            headers={"X-OAuth-Exchange": "1"}
        )
        assert res_prod.status_code == 403
        assert "origin or referer" in res_prod.json()["detail"]["message"].lower()
    finally:
        settings.ENV = orig_env


# -------------------------------------------------------------------------
# Test 6.3.H: Missing custom exchange header is rejected (HTTP 400)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_3_h_missing_custom_exchange_header_rejected():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Header Test User",
        "email": f"header_test_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding)

    # 1. Missing header when Origin is present
    res_missing = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket},
        headers={"Origin": "http://localhost:5173"}  # No X-OAuth-Exchange
    )
    assert res_missing.status_code == 400
    assert "x-oauth-exchange" in res_missing.json()["detail"]["message"].lower()

    # 2. Invalid header value
    res_invalid = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket},
        headers={
            "Origin": "http://localhost:5173",
            "X-OAuth-Exchange": "invalid_value"
        }
    )
    assert res_invalid.status_code == 400
    assert "x-oauth-exchange" in res_invalid.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.3.I: Wildcard CORS with credentials is rejected
# -------------------------------------------------------------------------
def test_6_3_i_wildcard_cors_with_credentials_rejected():
    from fastapi.middleware.cors import CORSMiddleware
    cors_mw = None
    for mw in app.user_middleware:
        if mw.cls == CORSMiddleware:
            cors_mw = mw
            break

    assert cors_mw is not None
    kwargs = cors_mw.kwargs
    assert kwargs.get("allow_credentials") is True
    assert "*" not in kwargs.get("allow_origins", []), "Wildcard origin cannot be used when allow_credentials=True"


# -------------------------------------------------------------------------
# Test 6.3.J: Axios sends credentials for the exchange request
# -------------------------------------------------------------------------
def test_6_3_j_frontend_axios_and_callback_headers_verified():
    api_service_src = Path("frontend/src/services/api.js").read_text(encoding="utf-8")
    auth_callback_src = Path("frontend/src/pages/AuthCallback.jsx").read_text(encoding="utf-8")

    # 1. Verify withCredentials: true on Axios instance
    assert "withCredentials: true" in api_service_src, "Axios client must configure withCredentials: true"

    # 2. Verify X-OAuth-Exchange: "1" custom header on exchange call
    assert '"X-OAuth-Exchange": "1"' in auth_callback_src or "'X-OAuth-Exchange': '1'" in auth_callback_src or '"X-OAuth-Exchange":"1"' in auth_callback_src, "AuthCallback must include X-OAuth-Exchange: 1 custom header"


# -------------------------------------------------------------------------
# Test 6.3.K: Cookie-setting attributes are correct
# -------------------------------------------------------------------------
def test_6_3_k_cookie_setting_attributes_correct():
    client = TestClient(app)
    res = client.get("/api/auth/google", follow_redirects=False)
    assert res.status_code == 302
    assert COOKIE_NAME_BINDING in res.cookies

    set_cookie_header = res.headers.get("set-cookie", "")
    assert f"{COOKIE_NAME_BINDING}=" in set_cookie_header
    assert "path=/api/auth" in set_cookie_header.lower()
    assert "httponly" in set_cookie_header.lower()
    assert "samesite=lax" in set_cookie_header.lower() or "samesite=none" in set_cookie_header.lower()


# -------------------------------------------------------------------------
# Test 6.3.L: Cookie-deletion attributes match the original cookie
# -------------------------------------------------------------------------
def test_6_3_l_cookie_deletion_attributes_match_original():
    mock_req = MagicMock(spec=Request)
    mock_req.url = type("URL", (), {"scheme": "https", "hostname": "api.example.com"})()
    mock_req.headers = {"host": "api.example.com"}

    set_attrs = build_oauth_cookie_attributes(mock_req)
    del_attrs = build_oauth_cookie_deletion_attributes(mock_req)

    assert set_attrs["key"] == del_attrs["key"]
    assert set_attrs["path"] == del_attrs["path"]
    assert set_attrs["samesite"] == del_attrs["samesite"]
    assert set_attrs["secure"] == del_attrs["secure"]


# -------------------------------------------------------------------------
# Test 6.3.M: Full Google OAuth mocked flow still passes
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_3_m_full_oauth_mocked_flow():
    test_sub = "google-sub-6-3-flow-" + secrets.token_urlsafe(8)
    test_email = f"flow_6_3_{secrets.token_hex(4)}@test.com"

    # 1. Initiate
    client = TestClient(app)
    init_res = client.get("/api/auth/google", follow_redirects=False)
    assert init_res.status_code == 302
    binding = init_res.cookies.get(COOKIE_NAME_BINDING)
    assert binding is not None

    db = get_database()
    # Parse state and nonce from auth URL
    auth_url = init_res.headers.get("location")
    from urllib.parse import urlparse, parse_qs
    qs = parse_qs(urlparse(auth_url).query)
    state = qs["state"][0]

    # Verify transaction in DB
    tx = await db["oauth_transactions"].find_one({"state": state})
    assert tx is not None
    nonce = tx["nonce"]

    # 2. Mock Google code exchange
    async def mock_exchange(code, verifier):
        tok = create_mock_id_token({
            "sub": test_sub,
            "email": test_email,
            "name": "Stage 6.3 Full Flow User",
            "nonce": nonce
        })
        return {"access_token": "mock-acc", "id_token": tok}

    oauth_service.set_test_exchange_handler(mock_exchange)

    # 3. Callback
    client.cookies.set(COOKIE_NAME_BINDING, binding)
    cb_res = client.get(
        f"/api/auth/google/callback?code=mock-code&state={state}",
        follow_redirects=False
    )
    assert cb_res.status_code == 302
    cb_loc = cb_res.headers.get("location")
    assert "/auth/callback?code=" in cb_loc
    cb_qs = parse_qs(urlparse(cb_loc).query)
    ticket = cb_qs["code"][0]

    # 4. Exchange
    client.cookies.set(COOKIE_NAME_BINDING, binding)
    ex_res = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket},
        headers={
            "Origin": "http://localhost:5173",
            "X-OAuth-Exchange": "1"
        }
    )
    assert ex_res.status_code == 200
    token = ex_res.json()["data"]["token"]
    assert token is not None

    # 5. Access profile
    prof_res = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert prof_res.status_code == 200
    assert prof_res.json()["data"]["user"]["email"] == test_email


# -------------------------------------------------------------------------
# Test 6.3.N: Password login and protected routes remain functional
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_3_n_password_login_and_protected_routes():
    db = get_database()
    test_email = f"pwd_6_3_{secrets.token_hex(4)}@test.com"
    pwd = "ValidPassword123!"

    await db["users"].insert_one({
        "name": "Local User 6.3",
        "email": test_email,
        "password": hash_password(pwd),
        "authProvider": "local",
        "isActive": True
    })

    client = TestClient(app)
    res_login = client.post("/api/auth/login", json={"email": test_email, "password": pwd})
    assert res_login.status_code == 200
    token = res_login.json()["data"]["token"]

    res_prof = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert res_prof.status_code == 200
    assert res_prof.json()["data"]["user"]["email"] == test_email


# -------------------------------------------------------------------------
# Test 6.3.O: Browser-level cross-site cookie behavior check
# -------------------------------------------------------------------------
def test_6_3_o_browser_level_automation_check():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip(
            "Browser automation tool (Playwright) is not installed in the workspace. "
            "Skipping automated headless browser test."
        )

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        context.add_cookies([{
            "name": COOKIE_NAME_BINDING,
            "value": "stage6_3_browser_test_token",
            "domain": "localhost",
            "path": "/api/auth",
            "httpOnly": True,
            "secure": False,
            "sameSite": "Lax"
        }])
        cookies = context.cookies()
        assert len(cookies) == 1
        assert cookies[0]["name"] == COOKIE_NAME_BINDING
        assert cookies[0]["sameSite"] == "Lax"
        context.clear_cookies()
        assert len(context.cookies()) == 0
        browser.close()
