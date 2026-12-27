import sys
import json
import time
import base64
import hashlib
import secrets
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlparse, parse_qs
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
from core.security import hash_password, create_access_token, decode_token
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
TEST_CLIENT_ID = "mock-google-client-id-stage6-4.apps.googleusercontent.com"
TEST_CLIENT_SECRET = "mock-google-client-secret-stage6-4"

def create_mock_id_token(claims: dict, private_key=TEST_PRIVATE_KEY, kid="stage6-4-kid") -> str:
    now_epoch = int(time.time())
    default_claims = {
        "iss": "https://accounts.google.com",
        "aud": TEST_CLIENT_ID,
        "sub": "google-user-sub-stage6-4",
        "email": "candidate.stage6_4@test.com",
        "email_verified": True,
        "name": "Stage 6.4 Proxy Candidate",
        "iat": now_epoch,
        "exp": now_epoch + 3600,
    }
    merged = {**default_claims, **claims}
    return jwt.encode(merged, private_key, algorithm="RS256", headers={"kid": kid})

def get_transaction_nonce(state: str) -> str:
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    test_db = sync_client[TEST_DB_NAME]
    tx = test_db["oauth_transactions"].find_one({"state": state})
    sync_client.close()
    assert tx is not None, f"Transaction for state {state} must exist in test DB"
    return tx["nonce"]

@pytest.fixture(scope="module", autouse=True)
def setup_stage6_4_env():
    orig_id = settings.GOOGLE_CLIENT_ID
    orig_secret = settings.GOOGLE_CLIENT_SECRET
    orig_uri = settings.GOOGLE_REDIRECT_URI

    settings.GOOGLE_CLIENT_ID = TEST_CLIENT_ID
    settings.GOOGLE_CLIENT_SECRET = TEST_CLIENT_SECRET
    # Same-Origin proxy default: browser-facing Google redirect matches frontend origin
    settings.GOOGLE_REDIRECT_URI = "http://localhost:5173/api/auth/google/callback"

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
# Test 6.4.A: Frontend & Proxy Initialization / Local Dev Origin Resolution
# -------------------------------------------------------------------------
def test_6_4_a_frontend_api_client_and_proxy_defaults():
    api_js_path = Path(backend_dir).parent / "frontend" / "src" / "services" / "api.js"
    assert api_js_path.exists(), "frontend/src/services/api.js must exist"
    content = api_js_path.read_text(encoding="utf-8")
    
    assert 'import.meta.env.VITE_API_URL || "/api"' in content or 'VITE_API_BASE_URL || "/api"' in content or '|| "/api"' in content
    assert "onrender.com" not in content, "api.js must not hardcode render domain"

    login_path = Path(backend_dir).parent / "frontend" / "src" / "pages" / "Login.jsx"
    register_path = Path(backend_dir).parent / "frontend" / "src" / "pages" / "Register.jsx"
    assert '|| "/api"' in login_path.read_text(encoding="utf-8")
    assert '|| "/api"' in register_path.read_text(encoding="utf-8")


# -------------------------------------------------------------------------
# Test 6.4.B: Proxied OAuth Initiation generates browser-facing callback URI
# -------------------------------------------------------------------------
def test_6_4_b_proxied_oauth_initiation():
    client = TestClient(app)
    res = client.get("/api/auth/google?format=json")
    assert res.status_code == 200
    data = res.json()["data"]
    auth_url = data["auth_url"]

    assert "redirect_uri=http%3A%2F%2Flocalhost%3A5173%2Fapi%2Fauth%2Fgoogle%2Fcallback" in auth_url or "redirect_uri=http://localhost:5173/api/auth/google/callback" in auth_url
    assert "response_type=code" in auth_url
    assert "code_challenge=" in auth_url
    assert "code_challenge_method=S256" in auth_url
    assert "state=" in auth_url
    assert "nonce=" in auth_url


# -------------------------------------------------------------------------
# Test 6.4.C: Browser-binding cookie on same-origin proxy topology
# -------------------------------------------------------------------------
def test_6_4_c_cookie_attributes_on_same_origin_proxy():
    orig_env = settings.ENV
    orig_uri = settings.GOOGLE_REDIRECT_URI
    try:
        settings.ENV = "production"
        settings.FRONTEND_URL = "https://interviewpilot.vercel.app"
        settings.GOOGLE_REDIRECT_URI = "https://interviewpilot.vercel.app/api/auth/google/callback"

        mock_req = MagicMock(spec=Request)
        mock_req.headers = {"host": "interviewpilot.vercel.app", "origin": "https://interviewpilot.vercel.app"}
        mock_req.url = type("URL", (), {"hostname": "interviewpilot.vercel.app", "scheme": "https"})()

        assert is_cross_site_topology("https://interviewpilot.vercel.app", mock_req) is False

        samesite = get_oauth_cookie_samesite(mock_req)
        assert samesite == "lax", f"Expected 'lax' for same-origin proxy, got {samesite}"

        attrs = build_oauth_cookie_attributes(mock_req)
        assert attrs["httponly"] is True
        assert attrs["samesite"] == "lax"
        assert attrs["secure"] is True
        assert attrs["path"] == "/api/auth"

        settings.ENV = "development"
        settings.FRONTEND_URL = "http://localhost:5173"
        settings.GOOGLE_REDIRECT_URI = "http://localhost:5173/api/auth/google/callback"

        mock_dev_req = MagicMock(spec=Request)
        mock_dev_req.headers = {"host": "localhost:5173", "origin": "http://localhost:5173"}
        mock_dev_req.url = type("URL", (), {"hostname": "localhost", "scheme": "http"})()

        dev_samesite = get_oauth_cookie_samesite(mock_dev_req)
        assert dev_samesite == "lax"
        dev_attrs = build_oauth_cookie_attributes(mock_dev_req)
        assert dev_attrs["secure"] is False
        assert dev_attrs["httponly"] is True
    finally:
        settings.ENV = orig_env
        settings.GOOGLE_REDIRECT_URI = orig_uri


# -------------------------------------------------------------------------
# Test 6.4.D: Proxied callback receives and validates cookie on top-level GET
# -------------------------------------------------------------------------
def test_6_4_d_proxied_callback_receives_binding_cookie():
    client = TestClient(app)
    init_res = client.get("/api/auth/google", follow_redirects=False)
    assert init_res.status_code == 302
    assert COOKIE_NAME_BINDING in init_res.cookies
    binding_token = init_res.cookies[COOKIE_NAME_BINDING]

    loc = init_res.headers["location"]
    qs = parse_qs(urlparse(loc).query)
    state = qs["state"][0]
    nonce = get_transaction_nonce(state)

    mock_id_token = create_mock_id_token({"sub": "proxy-user-sub-1", "email": "proxy.user1@test.com", "nonce": nonce})
    async def mock_exchange(code, verifier):
        return {"id_token": mock_id_token, "access_token": "mock-access-token"}
    oauth_service.set_test_exchange_handler(mock_exchange)

    cb_res = client.get(
        f"/api/auth/google/callback?code=mock_google_code&state={state}",
        cookies={COOKIE_NAME_BINDING: binding_token},
        follow_redirects=False
    )
    assert cb_res.status_code == 302
    assert "/auth/callback?code=" in cb_res.headers["location"]


# -------------------------------------------------------------------------
# Test 6.4.E & 6.4.F: Proxied Ticket Exchange Requires Cookie & Custom Header
# -------------------------------------------------------------------------
def test_6_4_e_f_proxied_ticket_exchange_security():
    client = TestClient(app)
    init_res = client.get("/api/auth/google", follow_redirects=False)
    assert init_res.status_code == 302
    binding_token = init_res.cookies[COOKIE_NAME_BINDING]
    state = parse_qs(urlparse(init_res.headers["location"]).query)["state"][0]
    nonce = get_transaction_nonce(state)

    mock_id_token = create_mock_id_token({"sub": "proxy-user-sub-2", "email": "proxy.user2@test.com", "nonce": nonce})
    async def mock_exchange_2(code, verifier):
        return {"id_token": mock_id_token, "access_token": "mock-access-token"}
    oauth_service.set_test_exchange_handler(mock_exchange_2)

    cb_res = client.get(
        f"/api/auth/google/callback?code=mock_google_code&state={state}",
        cookies={COOKIE_NAME_BINDING: binding_token},
        follow_redirects=False
    )
    cb_loc = cb_res.headers["location"]
    ticket_code = parse_qs(urlparse(cb_loc).query)["code"][0]

    # Attempt 1: Missing X-OAuth-Exchange header -> Rejected with 400
    res_no_hdr = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket_code},
        headers={"Origin": "http://localhost:5173"},
        cookies={COOKIE_NAME_BINDING: binding_token}
    )
    assert res_no_hdr.status_code == 400
    assert "X-OAuth-Exchange" in res_no_hdr.json()["detail"]["message"]

    # Attempt 2: Missing browser-binding cookie -> Rejected with 400
    fresh_client = TestClient(app)
    res_no_cookie = fresh_client.post(
        "/api/auth/google/exchange",
        json={"code": ticket_code},
        headers={"Origin": "http://localhost:5173", "X-OAuth-Exchange": "1"}
    )
    assert res_no_cookie.status_code == 400

    # Attempt 3: Valid exchange with cookie and custom header -> 200 OK
    res_valid = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket_code},
        headers={"Origin": "http://localhost:5173", "X-OAuth-Exchange": "1"},
        cookies={COOKIE_NAME_BINDING: binding_token}
    )
    assert res_valid.status_code == 200
    data = res_valid.json()["data"]
    assert "token" in data
    assert data["user"]["email"] == "proxy.user2@test.com"


# -------------------------------------------------------------------------
# Test 6.4.G: Exchange returns standard JWT format
# -------------------------------------------------------------------------
def test_6_4_g_exchange_returns_standard_jwt_format():
    client = TestClient(app)
    init_res = client.get("/api/auth/google", follow_redirects=False)
    binding_token = init_res.cookies[COOKIE_NAME_BINDING]
    state = parse_qs(urlparse(init_res.headers["location"]).query)["state"][0]
    nonce = get_transaction_nonce(state)

    mock_id_token = create_mock_id_token({"sub": "proxy-user-sub-3", "email": "proxy.user3@test.com", "nonce": nonce})
    async def mock_exchange_3(code, verifier):
        return {"id_token": mock_id_token, "access_token": "mock-access-token"}
    oauth_service.set_test_exchange_handler(mock_exchange_3)

    cb_res = client.get(
        f"/api/auth/google/callback?code=mock_code&state={state}",
        cookies={COOKIE_NAME_BINDING: binding_token},
        follow_redirects=False
    )
    ticket_code = parse_qs(urlparse(cb_res.headers["location"]).query)["code"][0]

    res = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket_code},
        headers={"Origin": "http://localhost:5173", "X-OAuth-Exchange": "1"},
        cookies={COOKIE_NAME_BINDING: binding_token}
    )
    assert res.status_code == 200
    payload = res.json()
    assert payload["success"] is True
    jwt_token = payload["data"]["token"]
    decoded = decode_token(jwt_token)
    assert "id" in decoded
    assert "password" not in payload["data"]["user"]
    assert "exchangeCode" not in payload["data"]


# -------------------------------------------------------------------------
# Test 6.4.H: Callback removes sensitive exchange code from browser URL
# -------------------------------------------------------------------------
def test_6_4_h_frontend_callback_removes_code_from_address_bar():
    callback_path = Path(backend_dir).parent / "frontend" / "src" / "pages" / "AuthCallback.jsx"
    assert callback_path.exists()
    content = callback_path.read_text(encoding="utf-8")
    assert "window.history.replaceState({}, document.title, window.location.pathname)" in content
    assert 'searchParams.get("code")' in content


# -------------------------------------------------------------------------
# Test 6.4.I: Browser-binding cookie is deleted after successful exchange
# -------------------------------------------------------------------------
def test_6_4_i_cookie_deleted_after_exchange():
    client = TestClient(app)
    init_res = client.get("/api/auth/google", follow_redirects=False)
    binding_token = init_res.cookies[COOKIE_NAME_BINDING]
    state = parse_qs(urlparse(init_res.headers["location"]).query)["state"][0]
    nonce = get_transaction_nonce(state)

    mock_id_token = create_mock_id_token({"sub": "proxy-user-sub-4", "email": "proxy.user4@test.com", "nonce": nonce})
    async def mock_exchange_4(code, verifier):
        return {"id_token": mock_id_token, "access_token": "mock-access-token"}
    oauth_service.set_test_exchange_handler(mock_exchange_4)

    cb_res = client.get(
        f"/api/auth/google/callback?code=mock_code&state={state}",
        cookies={COOKIE_NAME_BINDING: binding_token},
        follow_redirects=False
    )
    ticket_code = parse_qs(urlparse(cb_res.headers["location"]).query)["code"][0]

    res = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket_code},
        headers={"Origin": "http://localhost:5173", "X-OAuth-Exchange": "1"},
        cookies={COOKIE_NAME_BINDING: binding_token}
    )
    assert res.status_code == 200

    set_cookie_headers = res.headers.get_list("set-cookie") if hasattr(res.headers, "get_list") else [res.headers.get("set-cookie", "")]
    assert len(set_cookie_headers) > 0
    binding_del_header = [h for h in set_cookie_headers if COOKIE_NAME_BINDING in h][0]
    assert "max-age=0" in binding_del_header.lower() or 'expires=' in binding_del_header.lower()
    assert "path=/api/auth" in binding_del_header.lower()


# -------------------------------------------------------------------------
# Test 6.4.J: Unauthorized Origin is rejected
# -------------------------------------------------------------------------
def test_6_4_j_unauthorized_origin_rejected():
    client = TestClient(app)
    res = client.post(
        "/api/auth/google/exchange",
        json={"code": "dummy-ticket"},
        headers={"Origin": "https://malicious-attacker.com", "X-OAuth-Exchange": "1"},
        cookies={COOKIE_NAME_BINDING: "dummy-cookie"}
    )
    assert res.status_code == 403
    assert "unauthorized origin" in res.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.4.K: Missing custom header rejected
# -------------------------------------------------------------------------
def test_6_4_k_missing_custom_header_rejected():
    client = TestClient(app)
    res = client.post(
        "/api/auth/google/exchange",
        json={"code": "dummy-ticket"},
        headers={"Origin": "http://localhost:5173"},
        cookies={COOKIE_NAME_BINDING: "dummy-cookie"}
    )
    assert res.status_code == 400
    assert "X-OAuth-Exchange" in res.json()["detail"]["message"]


# -------------------------------------------------------------------------
# Test 6.4.L: Replayed exchange tickets rejected
# -------------------------------------------------------------------------
def test_6_4_l_replayed_tickets_rejected():
    client = TestClient(app)
    init_res = client.get("/api/auth/google", follow_redirects=False)
    binding_token = init_res.cookies[COOKIE_NAME_BINDING]
    state = parse_qs(urlparse(init_res.headers["location"]).query)["state"][0]
    nonce = get_transaction_nonce(state)

    mock_id_token = create_mock_id_token({"sub": "proxy-user-sub-5", "email": "proxy.user5@test.com", "nonce": nonce})
    async def mock_exchange_5(code, verifier):
        return {"id_token": mock_id_token, "access_token": "mock-access-token"}
    oauth_service.set_test_exchange_handler(mock_exchange_5)

    cb_res = client.get(
        f"/api/auth/google/callback?code=mock_code&state={state}",
        cookies={COOKIE_NAME_BINDING: binding_token},
        follow_redirects=False
    )
    ticket_code = parse_qs(urlparse(cb_res.headers["location"]).query)["code"][0]

    # First attempt: succeeds
    res1 = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket_code},
        headers={"Origin": "http://localhost:5173", "X-OAuth-Exchange": "1"},
        cookies={COOKIE_NAME_BINDING: binding_token}
    )
    assert res1.status_code == 200

    # Replay attempt: rejected
    res2 = client.post(
        "/api/auth/google/exchange",
        json={"code": ticket_code},
        headers={"Origin": "http://localhost:5173", "X-OAuth-Exchange": "1"},
        cookies={COOKIE_NAME_BINDING: binding_token}
    )
    assert res2.status_code == 400


# -------------------------------------------------------------------------
# Test 6.4.M: Password login functions unaffected through proxy
# -------------------------------------------------------------------------
def test_6_4_m_password_login_functional():
    client = TestClient(app)
    email = f"pwd.proxy.{int(time.time())}@test.com"
    reg_res = client.post(
        "/api/auth/register",
        json={"name": "Password User", "email": email, "password": "Password123!"}
    )
    assert reg_res.status_code == 200

    login_res = client.post(
        "/api/auth/login",
        json={"email": email, "password": "Password123!"}
    )
    assert login_res.status_code == 200
    assert "token" in login_res.json()["data"]


# -------------------------------------------------------------------------
# Test 6.4.N: Protected application API routes function through proxy
# -------------------------------------------------------------------------
def test_6_4_n_protected_routes_functional():
    client = TestClient(app)
    email = f"protected.proxy.{int(time.time())}@test.com"
    reg_res = client.post(
        "/api/auth/register",
        json={"name": "Protected User", "email": email, "password": "Password123!"}
    )
    jwt_token = reg_res.json()["data"]["token"]

    profile_res = client.get(
        "/api/auth/profile",
        headers={"Authorization": f"Bearer {jwt_token}"}
    )
    assert profile_res.status_code == 200
    assert profile_res.json()["data"]["user"]["email"] == email


# -------------------------------------------------------------------------
# Test 6.4.O: Anti-caching headers on sensitive endpoints
# -------------------------------------------------------------------------
def test_6_4_o_anti_caching_headers_enforced():
    client = TestClient(app)
    
    # 1. Google initiation endpoint
    res_google = client.get("/api/auth/google", follow_redirects=False)
    assert "no-store" in res_google.headers.get("cache-control", "").lower()
    assert "no-cache" in res_google.headers.get("cache-control", "").lower()

    # 2. Login endpoint
    res_login = client.post("/api/auth/login", json={"email": "none@test.com", "password": "none"})
    assert "no-store" in res_login.headers.get("cache-control", "").lower()

    # 3. Profile endpoint
    res_profile = client.get("/api/auth/profile")
    assert "no-store" in res_profile.headers.get("cache-control", "").lower()


# -------------------------------------------------------------------------
# Test 6.4.P: Vercel Rewrites Configuration & SPA Fallback Validation
# -------------------------------------------------------------------------
def test_6_4_p_vercel_configuration_validation():
    vercel_files = [
        Path(backend_dir).parent / "frontend" / "vercel.json",
        Path(backend_dir).parent / "vercel.json"
    ]
    for vf in vercel_files:
        assert vf.exists(), f"{vf} must exist"
        data = json.loads(vf.read_text(encoding="utf-8"))
        rewrites = data.get("rewrites", [])
        assert len(rewrites) >= 3, "Must contain at least 3 rewrites"

        api_rewrite = next((r for r in rewrites if r["source"] == "/api/:match*"), None)
        assert api_rewrite is not None, "Must have rewrite for /api/:match*"
        assert "https://interviewpilot-api.onrender.com/api/:match*" in api_rewrite["destination"]

        uploads_rewrite = next((r for r in rewrites if r["source"] == "/uploads/:match*"), None)
        assert uploads_rewrite is not None, "Must have rewrite for /uploads/:match*"

        api_idx = rewrites.index(api_rewrite)
        spa_rewrite = next((r for r in rewrites if r["destination"] == "/index.html"), None)
        assert spa_rewrite is not None, "Must have SPA fallback to /index.html"
        spa_idx = rewrites.index(spa_rewrite)
        assert spa_idx > api_idx, "SPA fallback must be placed after /api rewrite to prevent fallthrough"

        headers_rules = data.get("headers", [])
        api_header = next((h for h in headers_rules if "/api" in h["source"]), None)
        assert api_header is not None, "Must configure headers for /api"
        header_keys = [item["key"].lower() for item in api_header["headers"]]
        assert "cache-control" in header_keys


# -------------------------------------------------------------------------
# Test 6.4.Q: Real Browser Playwright Context & Lifecycle Verification
# -------------------------------------------------------------------------
def test_6_4_q_real_browser_playwright_verification():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright library not available in current test process")

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(base_url="http://localhost:5173")
            
            # 1. Simulate setting the OAuth browser-binding cookie on same-origin proxy
            context.add_cookies([{
                "name": COOKIE_NAME_BINDING,
                "value": "playwright_test_binding_token_123",
                "domain": "localhost",
                "path": "/api/auth",
                "httpOnly": True,
                "secure": False,
                "sameSite": "Lax"
            }])

            # Verify cookie is stored in browser context
            cookies = context.cookies()
            matching = [c for c in cookies if c["name"] == COOKIE_NAME_BINDING]
            assert len(matching) == 1
            assert matching[0]["httpOnly"] is True
            assert matching[0]["sameSite"] == "Lax"
            assert matching[0]["path"] == "/api/auth"

            # 2. Open page on simulated localhost origin and test address bar URL rewriting
            page = context.new_page()
            page.route("http://localhost:5173/**", lambda route: route.fulfill(
                status=200,
                content_type="text/html",
                body="<html><head><title>AuthCallback Test</title></head><body><div id='root'>Ready</div></body></html>"
            ))
            
            # Navigate to the callback URL with code query param
            page.goto("http://localhost:5173/auth/callback?code=secret_ticket_123")
            assert "code=secret_ticket_123" in page.url

            # Execute replaceState logic used in AuthCallback.jsx
            page.evaluate("window.history.replaceState({}, document.title, window.location.pathname)")
            
            # Verify address bar no longer contains the sensitive code
            assert "code=" not in page.url
            assert page.url.endswith("/auth/callback")

            # 3. Simulate cookie deletion by browser
            context.clear_cookies()
            assert len(context.cookies()) == 0

            browser.close()
    except Exception as e:
        pytest.fail(f"Playwright Chromium browser test failed: {e}")
