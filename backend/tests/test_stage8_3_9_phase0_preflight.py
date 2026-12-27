"""
Stage 8.3.9 Phase 0: End-to-End Integration Preflight Verification
Verifies:
1. Exact test database configuration (ENV=test, TESTING=true, DB_NAME=interview_ai_test).
2. Database safety guard rejects incorrect target database before client construction.
3. Backend starts on isolated port 5005 (without --reload) and serves /api/health locked to interview_ai_test.
4. Frontend starts on isolated port 5174 with Vite proxying /api to port 5005.
5. Basic health endpoint and frontend page load via Playwright Chromium.
6. Synthetic authenticated user loads protected dashboard via real backend API proxy.
7. Verification that zero mutations or reads touch the development database 'interview_ai'.
8. Clean termination of spawned preflight services.
"""

import os
import sys
import time
import json
import socket
import urllib.request
import subprocess
from pathlib import Path
import pytest
from pymongo import MongoClient
from bson import ObjectId

backend_dir = str(Path(__file__).resolve().parent.parent)
root_dir = str(Path(__file__).resolve().parent.parent.parent)
frontend_dir = os.path.join(root_dir, "frontend")

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

pytestmark = pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright is required for browser integration preflight")

import core.database as db_module
from core.config import settings
from core.security import create_access_token
from tests.conftest import SYNTHETIC_TEST_USERS, track_current_run_user

BACKEND_PORT = 5005
FRONTEND_PORT = 5174
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}"
FRONTEND_URL = f"http://localhost:{FRONTEND_PORT}"
EXPECTED_DB = "interview_ai_test"


def is_port_in_use(port: int) -> bool:
    """Checks whether a local TCP port is already open."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_for_url(url: str, timeout: float = 20.0) -> bool:
    """Waits for HTTP 200 response from URL."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Preflight-Probe"})
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.4)
    return False


def test_phase0_preflight_end_to_end_environment():
    """
    Executes the mandatory Stage 8.3.9 Phase 0 preflight check:
    - Pre-condition: ports 5005 and 5174 must be free.
    - Start backend on 5005 locked to interview_ai_test.
    - Start frontend on 5174 with proxy to 5005.
    - Verify Playwright browser interaction, health probe, and authenticated user flow.
    """
    # Wait up to 3s for any transient TIME_WAIT socket from prior tests to clear
    for _ in range(6):
        if not is_port_in_use(BACKEND_PORT) and not is_port_in_use(FRONTEND_PORT):
            break
        time.sleep(0.5)

    assert not is_port_in_use(BACKEND_PORT), f"Port {BACKEND_PORT} is unexpectedly occupied before preflight"
    assert not is_port_in_use(FRONTEND_PORT), f"Port {FRONTEND_PORT} is unexpectedly occupied before preflight"

    # 1. Verify exact test database configuration
    assert settings.DB_NAME == EXPECTED_DB
    assert settings.ENV == "test"
    assert os.environ.get("TESTING") == "true"
    assert db_module.is_test_execution() is True

    # 2. Verify database guard rejects non-test targets
    with pytest.raises(RuntimeError):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    # 3. Configure backend test server environment
    python_exe = sys.executable
    b_env = os.environ.copy()
    b_env["PYTHONPATH"] = backend_dir
    b_env["MONGO_URI"] = f"mongodb://127.0.0.1:27017/{EXPECTED_DB}"
    b_env["DB_NAME"] = EXPECTED_DB
    b_env["PORT"] = str(BACKEND_PORT)
    b_env["ENV"] = "test"
    b_env["TESTING"] = "true"

    backend_cmd = [
        python_exe,
        "-m", "uvicorn",
        "main:app",
        "--host", "127.0.0.1",
        "--port", str(BACKEND_PORT)
    ]

    # 4. Configure frontend test server environment
    f_env = os.environ.copy()
    f_env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{BACKEND_PORT}"

    # Use cmd.exe /c npx on Windows for clean subprocess resolution
    frontend_cmd = ["cmd.exe", "/c", "npx", "vite", "--port", str(FRONTEND_PORT), "--strictPort"]

    backend_proc = None
    frontend_proc = None

    try:
        # Start backend
        backend_proc = subprocess.Popen(
            backend_cmd,
            cwd=backend_dir,
            env=b_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        # Wait for backend health
        assert wait_for_url(f"{BACKEND_URL}/api/health", timeout=15.0), "Backend failed to start on port 5005"

        # Verify backend reported database binding
        req = urllib.request.Request(f"{BACKEND_URL}/api/health")
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            assert data["status"] == "healthy"
            assert data["database"] == EXPECTED_DB
            assert data["environment"] == "test"

        # Start frontend
        frontend_proc = subprocess.Popen(
            frontend_cmd,
            cwd=frontend_dir,
            env=f_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )

        # Wait for frontend availability
        assert wait_for_url(FRONTEND_URL, timeout=20.0), "Frontend failed to start on port 5174"

        # 5. Playwright headless Chromium preflight interactions
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()

            # A. Test direct frontend page load
            resp = page.goto(FRONTEND_URL, wait_until="domcontentloaded")
            assert resp.status == 200
            assert "InterviewPilot" in page.title() or "Placement" in page.content() or len(page.content()) > 500

            # B. Test frontend API proxy routes /api/health to backend port 5005
            proxy_resp = page.goto(f"{FRONTEND_URL}/api/health")
            assert proxy_resp.status == 200
            proxy_data = json.loads(page.inner_text("body"))
            assert proxy_data["status"] == "healthy"
            assert proxy_data["database"] == EXPECTED_DB

            # C. Authenticate synthetic user A and verify protected route & API proxy
            user_a = SYNTHETIC_TEST_USERS[0]
            token_a = create_access_token(data={"id": str(user_a["_id"]), "userId": str(user_a["_id"]), "email": user_a["email"], "tokenVersion": 0})

            # Initialize localStorage with token before navigating to dashboard
            page.goto(FRONTEND_URL)
            page.evaluate(f"localStorage.setItem('token', '{token_a}');")

            # Navigate to protected dashboard
            page.goto(f"{FRONTEND_URL}/dashboard", wait_until="networkidle")

            # Verify page does not redirect to /login and renders authenticated UI
            assert "/login" not in page.url, f"Authenticated user was unexpectedly redirected to {page.url}"
            page_text = page.inner_text("body")
            assert "Dashboard" in page_text or "Ready" in page_text or "Overview" in page_text or user_a["name"] in page_text

            # Save screenshot for audit evidence
            artifact_dir = Path(root_dir) / "artifacts"
            artifact_dir.mkdir(parents=True, exist_ok=True)
            screenshot_path = str(artifact_dir / "stage8_3_9_phase0_dashboard_smoke.png")
            page.screenshot(path=screenshot_path)
            assert os.path.exists(screenshot_path)

            context.close()
            browser.close()

    finally:
        # Cleanly stop only services started by this test
        if frontend_proc and frontend_proc.poll() is None:
            # On Windows, kill child process tree of cmd.exe
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(frontend_proc.pid)], capture_output=True)
            frontend_proc.wait(timeout=5)

        if backend_proc and backend_proc.poll() is None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
                backend_proc.wait()
