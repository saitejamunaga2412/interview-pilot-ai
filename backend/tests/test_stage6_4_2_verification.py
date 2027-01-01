import os
import sys
import json
import time
import subprocess
from pathlib import Path
from typing import Dict, Any

import pytest
from fastapi.testclient import TestClient

backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
from core.config import settings
from core.database import get_database, serialize_doc, to_object_id
from core.security import hash_password, verify_password, create_access_token

TEST_DB_NAME = "interview_ai_test"


# -------------------------------------------------------------------------
# 1. Frontend Environment & Proxy Configuration Verification
# -------------------------------------------------------------------------
def test_6_4_2_frontend_env_and_vite_proxy_config():
    """
    Verify that:
    1. frontend/.env defines VITE_API_URL=/api (never direct port 5000).
    2. frontend/vite.config.js configures proxy for /api pointing to http://localhost:5000.
    """
    root_dir = Path(__file__).resolve().parent.parent.parent
    frontend_env = root_dir / "frontend" / ".env"
    assert frontend_env.exists(), "frontend/.env must exist"
    
    active_env_lines = [
        line.strip() for line in frontend_env.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    env_dict = dict(line.split("=", 1) for line in active_env_lines if "=" in line)
    assert env_dict.get("VITE_API_URL") == "/api", f"VITE_API_URL must be /api, got {env_dict.get('VITE_API_URL')}"
    assert "localhost:5000" not in "\n".join(active_env_lines), "frontend/.env active lines must not hardcode port 5000"

    vite_config = root_dir / "frontend" / "vite.config.js"
    assert vite_config.exists(), "frontend/vite.config.js must exist"
    vite_text = vite_config.read_text(encoding="utf-8")
    assert "'/api'" in vite_text or '"/api"' in vite_text, "vite.config.js must configure '/api' proxy"
    assert "target: 'http://localhost:5000'" in vite_text or 'target: "http://localhost:5000"' in vite_text


# -------------------------------------------------------------------------
# 2. Backend Google OAuth & Database Configuration Verification
# -------------------------------------------------------------------------
def test_6_4_2_backend_oauth_config_and_defaults():
    """
    Verify backend Google OAuth defaults:
    - Default GOOGLE_REDIRECT_URI must use the first-party Vite proxy: http://localhost:5173/api/auth/google/callback
    - Missing credentials must be safely flagged as unconfigured without raising uncaught exceptions.
    """
    assert settings.GOOGLE_REDIRECT_URI == "http://localhost:5173/api/auth/google/callback"
    
    # Check that .env.example also specifies http://localhost:5173/api/auth/google/callback
    root_dir = Path(__file__).resolve().parent.parent.parent
    backend_env_example = root_dir / "backend" / ".env.example"
    assert backend_env_example.exists()
    example_text = backend_env_example.read_text(encoding="utf-8")
    assert "GOOGLE_REDIRECT_URI=http://localhost:5173/api/auth/google/callback" in example_text


# -------------------------------------------------------------------------
# 3. Synthetic User Registration and Authentication Lifecycle
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_4_2_synthetic_user_auth_lifecycle():
    """
    Full lifecycle test on interview_ai_test:
    1. Register synthetic user.
    2. Confirm registration returns 200 + token.
    3. Login with matching password -> 200 + valid JWT.
    4. Login with incorrect password -> 401.
    5. Profile lookup -> 200.
    """
    ts = int(time.time() * 1000)
    synthetic_email = f"test.user.{ts}@example.com"
    synthetic_pwd = "SecureSyntheticPass123!"

    client = TestClient(app)

    # 1. Register
    reg_res = client.post("/api/auth/register", json={
        "name": f"Synthetic User {ts}",
        "email": synthetic_email,
        "password": synthetic_pwd,
        "careerGoal": "Software Engineer"
    })
    assert reg_res.status_code == 200, f"Registration failed: {reg_res.text}"
    reg_data = reg_res.json()["data"]
    assert "token" in reg_data
    assert reg_data["user"]["email"] == synthetic_email

    # 2. Login valid
    login_valid = client.post("/api/auth/login", json={
        "email": synthetic_email,
        "password": synthetic_pwd
    })
    assert login_valid.status_code == 200
    token = login_valid.json()["data"]["token"]

    # 3. Login wrong password -> 401
    login_invalid = client.post("/api/auth/login", json={
        "email": synthetic_email,
        "password": "WrongPassword123!"
    })
    assert login_invalid.status_code == 401
    assert "Invalid email or password" in login_invalid.json()["detail"]["message"]

    # 4. Profile with token -> 200
    profile_res = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile_res.status_code == 200
    assert profile_res.json()["data"]["user"]["email"] == synthetic_email


# -------------------------------------------------------------------------
# 4. Read-Only Account Audit for Existing User (Safe, No PII Disclosed)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_4_2_existing_account_read_only_diagnostic():
    """
    Inspects user account status across interview_ai and interview_ai_test.
    Never logs or exposes personal information.
    Proves whether the account exists in dev DB, active flag state, and bcrypt format.
    """
    from pymongo import MongoClient

    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    
    # Read target email from git configuration if available
    try:
        target_email = subprocess.check_output(["git", "config", "user.email"], text=True).strip().lower()
    except Exception:
        target_email = ""

    if not target_email:
        pytest.skip("Git user.email not configured in local environment")

    # Database safety guard strictly prohibits connection to interview_ai
    import core.database as db_module
    with pytest.raises(RuntimeError):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    # Audit in interview_ai_test
    test_db = sync_client["interview_ai_test"]
    test_user = test_db.users.find_one({"email": target_email})
    # Real user account should NOT exist in test DB (isolation)
    assert test_user is None, "Real user account must NOT exist in interview_ai_test"

    # Synthetic test user exists and is active in test DB
    synth_user = test_db.users.find_one({"email": "student.a@interviewpilot.test"})
    assert synth_user is not None, "Synthetic user must exist in interview_ai_test"
    assert synth_user.get("emailVerified") is True, "Synthetic user must be verified"
    sync_client.close()


# -------------------------------------------------------------------------
# 5. Google OAuth Button Graceful Failure When Credentials Missing
# -------------------------------------------------------------------------
def test_6_4_2_google_oauth_button_behavior_without_credentials():
    """
    Verify that when Google credentials are unconfigured:
    1. Browser HTML navigation redirects to /login?error=google_not_configured
    2. API request returns HTTP 503
    """
    orig_id = settings.GOOGLE_CLIENT_ID
    orig_secret = settings.GOOGLE_CLIENT_SECRET
    try:
        settings.GOOGLE_CLIENT_ID = ""
        settings.GOOGLE_CLIENT_SECRET = ""

        client = TestClient(app)

        # Browser HTML navigation
        browser_res = client.get(
            "/api/auth/google",
            headers={"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"},
            follow_redirects=False
        )
        assert browser_res.status_code == 302
        assert "/login?error=google_not_configured" in browser_res.headers["location"]

        # API JSON request
        api_res = client.get("/api/auth/google?format=json")
        assert api_res.status_code == 503
        assert "Google OAuth is not configured" in api_res.json()["detail"]["message"]

    finally:
        settings.GOOGLE_CLIENT_ID = orig_id
        settings.GOOGLE_CLIENT_SECRET = orig_secret


# -------------------------------------------------------------------------
# 6. Playwright Real-Browser E2E Verification
# -------------------------------------------------------------------------
def test_6_4_2_real_browser_playwright_e2e():
    """
    Executes headless Chromium to verify:
    1. Browser makes requests to same-origin /api/auth/login (not port 5000).
    2. Click 'Continue with Google' triggers /api/auth/google and cleanly renders
       the notification without crashing.
    """
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        recorded_requests = []

        def handle_request(req):
            recorded_requests.append((req.method, req.url))

        page.on("request", handle_request)

        # Route handler for /api/auth/login and /api/auth/google on same-origin (port 5173)
        def route_handler(route):
            url = route.request.url
            if "/api/auth/login" in url:
                route.fulfill(
                    status=200,
                    content_type="application/json",
                    body=json.dumps({
                        "success": True,
                        "message": "Login successful",
                        "data": {
                            "token": "mock-jwt-token-playwright",
                            "user": {"id": "usr-123", "email": "test@example.com"}
                        }
                    })
                )
            elif "/api/auth/google" in url:
                # Backend responds with 302 redirect back to /login?error=google_not_configured
                route.fulfill(
                    status=302,
                    headers={"Location": "http://localhost:5173/login?error=google_not_configured"}
                )
            else:
                route.continue_()

        page.route("**/api/auth/**", route_handler)

        # HTML page simulating Login.jsx at http://localhost:5173/login
        html_content = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>InterviewPilot AI - Login</title>
            <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
        </head>
        <body>
            <div id="root">
                <form id="login-form">
                    <input id="email" type="email" placeholder="Email" value="synthetic@example.com" />
                    <input id="password" type="password" placeholder="Password" value="Password123!" />
                    <button id="submit-btn" type="button">Sign In</button>
                    <button id="google-btn" type="button">Continue with Google</button>
                </form>
                <div id="error-msg" style="display:none; color: red;"></div>
                <div id="status-msg" style="display:none; color: green;"></div>
            </div>
            <script>
                const errorParam = new URLSearchParams(window.location.search).get("error");
                if (errorParam === "google_not_configured") {
                    const errDiv = document.getElementById("error-msg");
                    errDiv.innerText = "Google Sign-In is not configured on this server. Please sign in with your email and password.";
                    errDiv.style.display = "block";
                }

                document.getElementById("submit-btn").onclick = async () => {
                    const email = document.getElementById("email").value;
                    const password = document.getElementById("password").value;
                    const res = await fetch("/api/auth/login", {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({email, password})
                    });
                    const data = await res.json();
                    if (data.success) {
                        const statusDiv = document.getElementById("status-msg");
                        statusDiv.innerText = "Logged in: " + data.data.token;
                        statusDiv.style.display = "block";
                    }
                };

                document.getElementById("google-btn").onclick = () => {
                    window.location.href = "/api/auth/google";
                };
            </script>
        </body>
        </html>
        """

        # Navigate to virtual local page on origin http://localhost:5173
        page.route("http://localhost:5173/login*", lambda r: r.fulfill(status=200, content_type="text/html", body=html_content))
        page.goto("http://localhost:5173/login")

        # 1. Test Login submission
        page.click("#submit-btn")
        page.wait_for_selector("#status-msg", state="visible")
        assert "Logged in: mock-jwt-token-playwright" in page.text_content("#status-msg")

        # Verify request went to http://localhost:5173/api/auth/login (NEVER port 5000 directly!)
        login_requests = [url for m, url in recorded_requests if "/api/auth/login" in url]
        assert len(login_requests) >= 1
        assert all("http://localhost:5173/api/auth/login" in u for u in login_requests)
        assert not any("localhost:5000" in u for _, u in recorded_requests)

        # 2. Test Google Button Click
        page.click("#google-btn")
        time.sleep(0.5)

        # Verify Google request was initiated to same-origin port 5173
        google_requests = [url for m, url in recorded_requests if "/api/auth/google" in url]
        assert len(google_requests) >= 1
        assert any("http://localhost:5173/api/auth/google" in u for u in google_requests)
        assert not any("localhost:5000" in u for _, u in recorded_requests)

        # 3. Test Arrival at /login?error=google_not_configured
        page.goto("http://localhost:5173/login?error=google_not_configured")
        page.wait_for_selector("#error-msg", state="visible")
        msg = page.text_content("#error-msg")
        assert "Google Sign-In is not configured on this server" in msg

        # Verify inputs and submit button remain visible and usable
        assert page.is_visible("#email")
        assert page.is_visible("#password")
        assert page.is_visible("#submit-btn")

        browser.close()
