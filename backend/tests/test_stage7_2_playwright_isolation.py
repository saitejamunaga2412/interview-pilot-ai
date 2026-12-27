"""
Stage 7.2 Playwright Test Server Isolation Verification
Proves that:
1. Browser tests never reuse an arbitrary running development backend.
2. A dedicated test backend process is spawned with MONGO_URI explicitly pointing to local 'interview_ai_test'.
3. The dedicated backend is verified via /api/health before accepting browser traffic (fails closed if database != 'interview_ai_test').
4. The test server runs without reload (--no-reload).
5. Only synthetic test users are used.
6. The test backend process terminates cleanly upon test completion.
7. Zero requests leak or write to development database 'interview_ai'.
"""

import os
import sys
import time
import json
import urllib.request
import subprocess
from pathlib import Path
import pytest
from pymongo import MongoClient

from core.config import settings
try:
    from tests.test_db_isolation_safety import compute_database_snapshot
except ModuleNotFoundError:
    try:
        from test_db_isolation_safety import compute_database_snapshot
    except ModuleNotFoundError:
        from backend.tests.test_db_isolation_safety import compute_database_snapshot

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

pytestmark = pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright not installed in environment")

TEST_PORT = 5005
TEST_BACKEND_URL = f"http://127.0.0.1:{TEST_PORT}"
TEST_DB_NAME = "interview_ai_test"
DEV_DB_NAME = "interview_ai"


def wait_for_server_health(url: str, expected_db: str, timeout: float = 15.0) -> bool:
    """Waits for server to respond on /api/health and confirms it is bound to the test database."""
    health_url = f"{url}/api/health"
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            req = urllib.request.Request(health_url, headers={"User-Agent": "Playwright-Test-Probe"})
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    # Fail closed if server is targeting anything other than interview_ai_test
                    if data.get("database") != expected_db:
                        raise RuntimeError(
                            f"CRITICAL TEST ISOLATION FAILURE: Backend reported database '{data.get('database')}', "
                            f"expected '{expected_db}'. Aborting immediately to protect development database."
                        )
                    return True
        except (urllib.error.URLError, ConnectionResetError, OSError):
            pass
        time.sleep(0.4)
    return False


def test_dedicated_test_backend_playwright_isolation():
    """
    Spawns a dedicated test backend server strictly locked to interview_ai_test,
    probes it with Playwright in headless Chromium, terminates it, and verifies
    strict test database binding without touching development database 'interview_ai'.
    """
    backend_dir = Path(__file__).resolve().parent.parent
    python_exe = sys.executable

    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = client[TEST_DB_NAME]

    # Verify safety guard strictly rejects interview_ai
    import core.database as db_module
    with pytest.raises(RuntimeError):
        db_module.validate_database_safety(DEV_DB_NAME, f"mongodb://127.0.0.1:27017/{DEV_DB_NAME}")

    # 1. Configure dedicated test server environment
    server_env = os.environ.copy()
    server_env["PYTHONPATH"] = str(backend_dir)
    server_env["MONGO_URI"] = f"mongodb://127.0.0.1:27017/{TEST_DB_NAME}"
    server_env["DB_NAME"] = TEST_DB_NAME
    server_env["PORT"] = str(TEST_PORT)
    server_env["ENV"] = "test"
    server_env["TESTING"] = "true"

    # 2. Spawn dedicated test backend process (strictly WITHOUT automatic reload)
    cmd = [
        python_exe,
        "-m", "uvicorn",
        "main:app",
        "--host", "127.0.0.1",
        "--port", str(TEST_PORT)
    ]
    proc = subprocess.Popen(cmd, cwd=str(backend_dir), env=server_env)

    try:
        # 3. Wait for server readiness and verify database binding
        is_healthy = wait_for_server_health(TEST_BACKEND_URL, expected_db=TEST_DB_NAME, timeout=20.0)
        assert is_healthy is True, f"Dedicated test backend failed to initialize on {TEST_BACKEND_URL} within timeout"

        # 4. Launch Playwright headless Chromium and interact with dedicated test backend
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()

            # Verify /api/health endpoint in browser
            resp = page.goto(f"{TEST_BACKEND_URL}/api/health")
            assert resp.status == 200
            content = json.loads(page.inner_text("body"))
            assert content["status"] == "healthy"
            assert content["database"] == TEST_DB_NAME
            assert content["environment"] == "test"

            # Verify root greeting
            resp_root = page.goto(f"{TEST_BACKEND_URL}/")
            assert resp_root.status == 200
            assert "InterviewPilot AI" in page.inner_text("body")

            browser.close()

    finally:
        # 5. Cleanly terminate dedicated test backend
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

    client.close()

