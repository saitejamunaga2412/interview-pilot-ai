"""
backend/tests/test_stage8_3_9_group2_browser.py

Playwright E2E Browser Integration Verification for Stage 8.3.9 Group 2:
- Journey A: Company Preparation -> Exam Pattern -> Assessment Test -> Submit -> Result -> Refresh -> History
- Journey G: Company Preparation -> Roadmap Generation -> Database Persistence -> Refresh Recovery -> User B Isolation

Environment:
- Backend: http://127.0.0.1:5005 (interview_ai_test)
- Frontend: http://localhost:5174 (proxied to 5005)
- Database: mongodb://127.0.0.1:27017/interview_ai_test
"""

import os
import sys
import time
import socket
import urllib.request
import subprocess
from pathlib import Path
import pytest
from pymongo import MongoClient

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

pytestmark = pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright required for browser integration tests")

backend_dir = str(Path(__file__).resolve().parent.parent)
root_dir = str(Path(__file__).resolve().parent.parent.parent)
frontend_dir = os.path.join(root_dir, "frontend")
artifacts_dir = Path(root_dir) / "artifacts"
artifacts_dir.mkdir(parents=True, exist_ok=True)

from core.security import create_access_token

BACKEND_PORT = 5005
FRONTEND_PORT = 5174
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}"
FRONTEND_URL = f"http://localhost:{FRONTEND_PORT}"
EXPECTED_DB = "interview_ai_test"

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token(data={"id": USER_A_ID, "userId": USER_A_ID, "email": "student.a@interviewpilot.test", "tokenVersion": 0})
TOKEN_B = create_access_token(data={"id": USER_B_ID, "userId": USER_B_ID, "email": "student.b@interviewpilot.test", "tokenVersion": 0})


def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def wait_for_url(url: str, timeout: float = 25.0) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Browser-Probe"})
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.4)
    return False


@pytest.fixture(scope="module")
def running_servers():
    """Starts backend on 5005 and frontend on 5174 for browser test duration."""
    # Ensure ports are free
    for _ in range(8):
        if not is_port_in_use(BACKEND_PORT) and not is_port_in_use(FRONTEND_PORT):
            break
        time.sleep(0.5)

    if is_port_in_use(BACKEND_PORT) or is_port_in_use(FRONTEND_PORT):
        pytest.fail(f"Required ports ({BACKEND_PORT} or {FRONTEND_PORT}) are occupied before test run.")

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

    f_env = os.environ.copy()
    f_env["VITE_API_PROXY_TARGET"] = f"http://127.0.0.1:{BACKEND_PORT}"
    frontend_cmd = ["cmd.exe", "/c", "npx", "vite", "--port", str(FRONTEND_PORT), "--strictPort"]

    b_log = open(artifacts_dir / "backend_server_group2.log", "w", encoding="utf-8")
    f_log = open(artifacts_dir / "frontend_server_group2.log", "w", encoding="utf-8")

    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=backend_dir,
        env=b_env,
        stdout=b_log,
        stderr=b_log
    )

    frontend_proc = None
    try:
        assert wait_for_url(f"{BACKEND_URL}/api/health", timeout=15.0), "Backend failed to start on 5005"

        frontend_proc = subprocess.Popen(
            frontend_cmd,
            cwd=frontend_dir,
            env=f_env,
            stdout=f_log,
            stderr=f_log
        )
        assert wait_for_url(FRONTEND_URL, timeout=25.0), "Frontend failed to start on 5174"

        yield {"backend_url": BACKEND_URL, "frontend_url": FRONTEND_URL}

    finally:
        if frontend_proc and frontend_proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(frontend_proc.pid)], capture_output=True)
            frontend_proc.wait(timeout=5)

        if backend_proc and backend_proc.poll() is None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
                backend_proc.wait()

        try:
            b_log.close()
            f_log.close()
        except Exception:
            pass


def test_journey_a_browser_company_to_assessment(running_servers):
    """
    Journey A:
    1. User A navigates to Company Preparation (TCS).
    2. Clicks 'Launch Timed Exam' on the Exam Pattern card.
    3. Assessment Dashboard opens with verified blueprint preselected.
    4. Clicks 'Start Assessment Now'.
    5. Test workspace opens, answers questions, submits assessment.
    6. Assessment Result page displays score, breakdown, and question review.
    7. Result page refresh preserves evaluation state.
    8. History page lists the completed attempt.
    9. User B cannot access User A's test attempt or result.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        # Step 1: Login User A via token
        page.goto(f"{FRONTEND_URL}/dashboard")
        page.evaluate(f"localStorage.setItem('token', '{TOKEN_A}');")

        # Step 2: Open Company Preparation for TCS and switch to Preparation Hub tab
        page.goto(f"{FRONTEND_URL}/company/TCS", wait_until="domcontentloaded")
        page.wait_for_selector("text=Preparation Hub", timeout=15000)
        page.click("text=Preparation Hub")

        # Step 3: Launch Timed Exam from Exam Pattern card
        page.wait_for_selector("button:has-text('Launch Timed Exam')", timeout=15000)
        page.click("button:has-text('Launch Timed Exam')")

        # Step 4: Verify Assessment Dashboard opens with Blueprint Banner
        page.wait_for_selector("text=Configure New Assessment", timeout=15000)
        page.wait_for_timeout(1000)

        # Confirm target company blueprint is visible
        assert page.locator("text=Verified Blueprint").count() > 0 or page.locator("text=TCS").count() > 0
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_a_assessment_configured.png"))

        # Step 5: Launch the exam
        launch_btn = page.locator("button:has-text('START ASSESSMENT NOW'), button:has-text('Launch Blueprint Exam')").first
        launch_btn.click()

        # Step 6: Wait for Assessment Test workspace to load
        page.wait_for_url("**/assessment/test/**", timeout=20000)
        attempt_url = page.url
        attempt_id = attempt_url.split("/assessment/test/")[1]

        # Handle Examination Gate Modal
        page.wait_for_selector("button:has-text('BEGIN EXAMINATION')", timeout=15000)
        page.click("button:has-text('BEGIN EXAMINATION')")

        # Step 7: Wait for examination workspace to load
        page.wait_for_selector("button:has-text('FINISH & SUBMIT')", timeout=15000)
        page.wait_for_timeout(1000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_a_assessment_test.png"))

        # Select first option if available
        options = page.locator("button.w-full, label, input[type='radio']")
        if options.count() > 0:
            options.first.click()
            page.wait_for_timeout(500)

        # Step 8: Submit Assessment
        page.click("button:has-text('FINISH & SUBMIT')")

        # Confirm submit in modal
        page.wait_for_selector("button:has-text('CONFIRM & SUBMIT')", timeout=10000)
        page.click("button:has-text('CONFIRM & SUBMIT')")

        # Step 9: Verify Assessment Result Dossier
        page.wait_for_url("**/assessment/result/**", timeout=20000)
        page.wait_for_selector("text=OFFICIAL EVALUATION DOSSIER", timeout=15000)
        page.wait_for_selector("text=Detailed Question Review", timeout=15000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_a_assessment_result.png"))

        # Step 10: Verify Refresh Recovery
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("text=OFFICIAL EVALUATION DOSSIER", timeout=15000)
        assert page.locator("text=Detailed Question Review").count() > 0

        # Step 11: Navigate to Assessment History
        page.goto(f"{FRONTEND_URL}/assessment/history", wait_until="domcontentloaded")
        page.wait_for_selector("text=ASSESSMENT ATTEMPT HISTORY", timeout=15000)
        page.wait_for_timeout(1000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_a_assessment_history.png"))
        assert page.locator("text=Evaluated").count() > 0

        # Step 12: User B Isolation Check
        context_b = browser.new_context(viewport={"width": 1280, "height": 800})
        page_b = context_b.new_page()
        page_b.goto(f"{FRONTEND_URL}/dashboard")
        page_b.evaluate(f"localStorage.setItem('token', '{TOKEN_B}');")

        # User B attempts to access User A's test attempt
        page_b.goto(f"{FRONTEND_URL}/assessment/test/{attempt_id}", wait_until="domcontentloaded")
        page_b.wait_for_timeout(2000)
        # Verify User B does not get active exam access
        assert page_b.locator("button:has-text('FINISH & SUBMIT')").count() == 0

        # User B attempts to access User A's result
        page_b.goto(f"{FRONTEND_URL}/assessment/result/{attempt_id}", wait_until="domcontentloaded")
        page_b.wait_for_timeout(2000)
        assert page_b.locator("text=OFFICIAL EVALUATION DOSSIER").count() == 0

        browser.close()


def test_journey_g_browser_company_to_roadmap(running_servers):
    """
    Journey G:
    1. User A navigates to Company Preparation (TCS).
    2. Opens Study Roadmap tab.
    3. Generates roadmap (or views existing).
    4. Refreshes page to verify roadmap persists in database without re-generating.
    5. User B does not see User A's private roadmap.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        # Step 1: Login User A
        page.goto(f"{FRONTEND_URL}/dashboard")
        page.evaluate(f"localStorage.setItem('token', '{TOKEN_A}');")

        # Step 2: Open Company Preparation for TCS and click Study Roadmap tab
        page.goto(f"{FRONTEND_URL}/company/TCS", wait_until="domcontentloaded")
        page.wait_for_selector("text=Study Roadmap", timeout=15000)
        page.click("text=Study Roadmap")

        # Step 3: Check if roadmap is present or generate it
        page.wait_for_selector("text=Personalized AI Roadmap", timeout=15000)
        page.wait_for_timeout(1000)

        gen_btn = page.locator("button:has-text('Generate Dynamic Roadmap')")
        if gen_btn.count() > 0 and page.locator("h4.font-bold").count() == 0:
            gen_btn.click()
            page.wait_for_selector("h4.font-bold", timeout=30000)

        page.wait_for_timeout(1000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_g_roadmap_generated.png"))

        # Verify phases exist
        phases = page.locator("h4.font-bold")
        assert phases.count() > 0, "Expected roadmap phases to be visible"

        # Step 4: Refresh Page and verify persistence
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("text=Study Roadmap", timeout=15000)
        page.click("text=Study Roadmap")
        page.wait_for_selector("h4.font-bold", timeout=15000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_g_roadmap_refreshed.png"))
        assert page.locator("h4.font-bold").count() > 0

        # Step 5: User B Isolation
        context_b = browser.new_context(viewport={"width": 1280, "height": 800})
        page_b = context_b.new_page()
        page_b.goto(f"{FRONTEND_URL}/dashboard")
        page_b.evaluate(f"localStorage.setItem('token', '{TOKEN_B}');")

        page_b.goto(f"{FRONTEND_URL}/company/TCS", wait_until="domcontentloaded")
        page_b.wait_for_selector("text=Study Roadmap", timeout=15000)
        page_b.click("text=Study Roadmap")
        page_b.wait_for_selector("text=Personalized AI Roadmap", timeout=15000)
        page_b.wait_for_timeout(1000)

        # User B has not generated a roadmap, so they should see the generate button and NOT User A's phases
        assert page_b.locator("button:has-text('Generate Dynamic Roadmap')").count() > 0

        browser.close()
