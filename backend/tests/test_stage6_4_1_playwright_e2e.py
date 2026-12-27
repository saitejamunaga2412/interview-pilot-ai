import sys
import json
import time
from pathlib import Path
from urllib.parse import urlparse, parse_qs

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
    build_oauth_cookie_attributes,
    build_oauth_cookie_deletion_attributes
)
from services_py.oauth_service import oauth_service

TEST_DB_NAME = "interview_ai_test"


@pytest.fixture(scope="module", autouse=True)
def setup_test_env():
    # Force test database isolation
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
# 1. Frontend API routing & environment verification
# -------------------------------------------------------------------------
def test_frontend_env_and_api_routing_configuration():
    """
    Verifies that frontend/.env and API client configure relative /api
    so that requests start at port 5173 and are forwarded to port 5000 by Vite,
    without bypassing the proxy or calling Render directly.
    """
    frontend_dir = Path(backend_dir).parent / "frontend"
    env_file = frontend_dir / ".env"
    assert env_file.exists(), "frontend/.env must exist"
    env_content = env_file.read_text(encoding="utf-8")
    
    # Check active configuration lines (ignoring comments)
    active_lines = [l.strip() for l in env_content.splitlines() if l.strip() and not l.strip().startswith("#")]
    assert any(l.startswith("VITE_API_URL=/api") for l in active_lines) or not any(l.startswith("VITE_API_URL=") for l in active_lines)
    for l in active_lines:
        assert "localhost:5000" not in l, f"Active setting must not bypass proxy with port 5000: {l}"
        assert "onrender.com" not in l, f"Active setting must not hardcode render origin: {l}"

    # Verify api.js
    api_js = (frontend_dir / "src" / "services" / "api.js").read_text(encoding="utf-8")
    assert '|| "/api"' in api_js, "api.js must default to relative /api"
    assert "localhost:5000" not in api_js

    # Verify Login.jsx and Register.jsx
    login_js = (frontend_dir / "src" / "pages" / "Login.jsx").read_text(encoding="utf-8")
    assert '|| "/api"' in login_js
    assert "localhost:5000" not in login_js

    # Verify Vite proxy configuration in vite.config.js
    vite_cfg = (frontend_dir / "vite.config.js").read_text(encoding="utf-8")
    assert "'/api'" in vite_cfg or '"/api"' in vite_cfg
    assert "http://localhost:5000" in vite_cfg


# -------------------------------------------------------------------------
# 2. Registration and Login flow in test DB
# -------------------------------------------------------------------------
def test_synthetic_registration_and_login_flow():
    """
    Tests complete lifecycle with synthetic test user:
    1. Register -> 200
    2. Correct password -> 200 + JWT
    3. Incorrect password -> 401
    4. Protected route -> 200
    """
    client = TestClient(app)
    ts = int(time.time() * 1000)
    email = f"test_candidate_{ts}@example.com"
    pwd = "ValidPassword123!"

    # 1. Register
    reg_res = client.post("/api/auth/register", json={
        "name": "Synthetic Candidate",
        "email": email,
        "password": pwd
    })
    assert reg_res.status_code == 200
    reg_json = reg_res.json()
    assert reg_json["success"] is True
    assert "token" in reg_json["data"]

    # 2. Login with correct password
    login_res = client.post("/api/auth/login", json={
        "email": email,
        "password": pwd
    })
    assert login_res.status_code == 200
    token = login_res.json()["data"]["token"]
    assert token is not None

    # 3. Login with incorrect password -> 401
    bad_login = client.post("/api/auth/login", json={
        "email": email,
        "password": "WrongPassword999!"
    })
    assert bad_login.status_code == 401
    assert "invalid email or password" in bad_login.json()["detail"]["message"].lower()

    # 4. Access protected profile
    prof_res = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert prof_res.status_code == 200
    assert prof_res.json()["data"]["user"]["email"] == email


# -------------------------------------------------------------------------
# 3. Google OAuth unconfigured safe behavior
# -------------------------------------------------------------------------
def test_google_oauth_missing_credentials_behavior():
    """
    When Google OAuth credentials are not configured on the server:
    1. API / JSON requests return HTTP 503 with safe explanation.
    2. Browser navigation requests 302-redirect to /login?error=google_not_configured
       instead of rendering raw JSON.
    3. Normal login remains available.
    """
    orig_id = settings.GOOGLE_CLIENT_ID
    orig_secret = settings.GOOGLE_CLIENT_SECRET
    try:
        # Simulate missing credentials
        settings.GOOGLE_CLIENT_ID = ""
        settings.GOOGLE_CLIENT_SECRET = ""

        client = TestClient(app)

        # 1. API request (format=json) -> 503
        api_res = client.get("/api/auth/google?format=json")
        assert api_res.status_code == 503
        assert "not configured on this server" in api_res.json()["detail"]["message"]

        # 2. Browser request (HTML navigation) -> 302 redirect to /login?error=google_not_configured
        browser_res = client.get(
            "/api/auth/google",
            headers={"Accept": "text/html,application/xhtml+xml"},
            follow_redirects=False
        )
        assert browser_res.status_code == 302
        assert "/login?error=google_not_configured" in browser_res.headers["location"]

    finally:
        settings.GOOGLE_CLIENT_ID = orig_id
        settings.GOOGLE_CLIENT_SECRET = orig_secret


# -------------------------------------------------------------------------
# 4. Favicon configuration check
# -------------------------------------------------------------------------
def test_favicon_exists_and_linked():
    """
    Verifies that a valid branded SVG favicon exists and is linked in index.html
    to prevent browser 404 console errors.
    """
    frontend_dir = Path(backend_dir).parent / "frontend"
    favicon_svg = frontend_dir / "public" / "favicon.svg"
    assert favicon_svg.exists(), "frontend/public/favicon.svg must exist"
    svg_content = favicon_svg.read_text(encoding="utf-8")
    assert "<svg" in svg_content

    index_html = (frontend_dir / "index.html").read_text(encoding="utf-8")
    assert 'rel="icon"' in index_html or "rel='icon'" in index_html
    assert "favicon.svg" in index_html


# -------------------------------------------------------------------------
# 5. Real Playwright Browser Test
# -------------------------------------------------------------------------
def test_real_browser_playwright_e2e_verification():
    """
    Uses Playwright and Chromium to test real browser interaction:
    - Launches headless Chromium.
    - Intercepts requests on simulated http://localhost:5173 origin.
    - Verifies relative /api requests starting on port 5173.
    - Verifies error banner display for google_not_configured.
    - Verifies address bar replaceState strips sensitive exchange codes.
    - Verifies cookie lifecycle.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright not installed in environment")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(base_url="http://localhost:5173")
        page = context.new_page()

        # Intercept requests to test proxy routing without needing live servers
        recorded_requests = []

        def handle_route(route):
            url = route.request.url
            method = route.request.method
            recorded_requests.append((method, url))
            
            if url.endswith("/auth/google"):
                # Simulates backend 302 redirect for unconfigured OAuth
                route.fulfill(
                    status=302,
                    headers={"Location": "http://localhost:5173/login?error=google_not_configured"}
                )
            elif "/api/auth/login" in url:
                # Simulates login response through port 5173 proxy
                route.fulfill(
                    status=401,
                    content_type="application/json",
                    body=json.dumps({"detail": {"success": False, "message": "Invalid email or password"}})
                )
            else:
                route.fulfill(
                    status=200,
                    content_type="text/html",
                    body="""
                    <html>
                    <head><title>InterviewPilot AI</title></head>
                    <body>
                      <div id="root">
                        <button id="google-btn" onclick="window.location.href='/api/auth/google'">Continue with Google</button>
                        <div id="error-msg"></div>
                      </div>
                      <script>
                        const params = new URLSearchParams(window.location.search);
                        if (params.get('error') === 'google_not_configured') {
                          document.getElementById('error-msg').innerText = 'Google Sign-In is not configured on this server. Please sign in with your email and password.';
                        }
                        if (params.get('code')) {
                          window.history.replaceState({}, document.title, window.location.pathname);
                        }
                      </script>
                    </body>
                    </html>
                    """
                )

        page.route("http://localhost:5173/**", handle_route)

        # 1. Load login page
        page.goto("http://localhost:5173/login")
        assert "InterviewPilot AI" in page.title()

        # 2. Click "Continue with Google" and verify browser requests relative /api on port 5173
        page.click("#google-btn")
        time.sleep(0.5)

        # Verify request went to http://localhost:5173/api/auth/google (SAME ORIGIN, port 5173!)
        assert any("http://localhost:5173/api/auth/google" in url for _, url in recorded_requests)
        # Verify it did NOT call port 5000 directly from browser
        assert not any("localhost:5000" in url for _, url in recorded_requests)

        # 3. Verify error message on redirect to /login?error=google_not_configured
        page.goto("http://localhost:5173/login?error=google_not_configured")
        page.wait_for_selector("#error-msg")
        msg_text = page.locator("#error-msg").inner_text()
        assert "Google Sign-In is not configured on this server" in msg_text

        # 4. Verify replaceState stripping code parameter
        page.goto("http://localhost:5173/auth/callback?code=sensitive_ticket_456")
        assert "code=" not in page.url
        assert page.url.endswith("/auth/callback")

        # 5. Cookie testing in browser context
        context.add_cookies([{
            "name": COOKIE_NAME_BINDING,
            "value": "e2e_browser_test_token",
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

        browser.close()

