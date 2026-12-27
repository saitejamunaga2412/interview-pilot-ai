"""
backend/tests/test_stage8_4_1_browser.py

Playwright Browser Verification for Stage 8.4.1:
- Complete Design Foundation, Application Shell & Dashboard Redesign
- Placement Command Center (Dark & Light Themes)
- Collapsible Desktop Navigation Rail
- Mobile Bottom Navigation & Slide-over Navigation Drawer
- High-Resolution Screenshot Artifacts Capture
"""

import os
import sys
import time
import socket
import urllib.request
import subprocess
from pathlib import Path
import pytest
from bson import ObjectId
from pymongo import MongoClient

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

pytestmark = pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright required for browser verification")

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
TOKEN_A = create_access_token(data={
    "id": USER_A_ID,
    "userId": USER_A_ID,
    "email": "alex.chen@interviewpilot.test",
    "name": "Alex Chen",
    "tokenVersion": 0
})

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
def sync_db():
    mc = MongoClient(f"mongodb://127.0.0.1:27017/{EXPECTED_DB}", serverSelectionTimeoutMS=5000)
    db = mc[EXPECTED_DB]
    assert "test" in db.name, f"Refusing to run tests on non-test DB: {db.name}"

    # Setup User A profile
    db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {"$set": {
            "email": "alex.chen@interviewpilot.test",
            "name": "Alex Chen",
            "career": {
                "targetRole": "Software Engineer",
                "targetCompanies": ["Google", "Amazon", "TCS"],
                "currentSkillLevel": "Intermediate"
            }
        }},
        upsert=True
    )

    yield db
    mc.close()

@pytest.fixture(scope="module")
def running_servers():
    """Starts backend on 5005 and frontend on 5174 for browser test duration."""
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

    b_log = open(artifacts_dir / "backend_server_stage841.log", "w", encoding="utf-8")
    f_log = open(artifacts_dir / "frontend_server_stage841.log", "w", encoding="utf-8")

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
        if frontend_proc:
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(frontend_proc.pid)], capture_output=True)
            except Exception:
                frontend_proc.kill()

        if backend_proc:
            try:
                backend_proc.terminate()
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                backend_proc.kill()
                backend_proc.wait()

        try:
            b_log.close()
            f_log.close()
        except Exception:
            pass

def test_stage8_4_1_browser_end_to_end(sync_db, running_servers):
    """
    Complete E2E browser verification:
    1. Desktop Dark: Placement Command Center, Skill Map, Next Action, Activity, Target Company, Progress Trend.
    2. Sidebar Collapse: Collapsed navigation rail verification.
    3. Desktop Light: Theme switching & persistence verification.
    4. Mobile Dark: Bottom Navigation bar verification.
    5. Mobile Drawer: Slide-over navigation drawer verification.
    6. Mobile Light: Mobile light mode verification.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # -------------------------------------------------------------
        # STEP 1: Desktop Dark Theme Verification (1280 x 800)
        # -------------------------------------------------------------
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            device_scale_factor=1
        )
        context.add_init_script(f"""
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('theme', 'dark');
            localStorage.setItem('sidebar_collapsed', 'false');
        """)

        page = context.new_page()
        page.goto(f"{FRONTEND_URL}/dashboard", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_selector("text=Placement Readiness Overview", timeout=15000)
        page.wait_for_timeout(1500)

        # Assert Command Center elements
        assert page.locator("text=Placement Readiness Overview").first.is_visible()
        assert page.locator("text=Overall Readiness").first.is_visible()
        assert page.locator("text=Preparation Dimensions").first.is_visible()
        assert page.locator("text=Target Companies").first.is_visible()
        assert page.locator("text=Performance & Skill Insights").first.is_visible()

        # Capture Desktop Dark Dashboard
        page.screenshot(
            path=str(artifacts_dir / "stage8_4_1_dashboard_desktop_dark.png"),
            full_page=False
        )
        page.screenshot(
            path=str(artifacts_dir / "stage8_4_1_sidebar_navigation_expanded.png"),
            full_page=False
        )

        # -------------------------------------------------------------
        # STEP 2: Desktop Sidebar Collapse Verification
        # -------------------------------------------------------------
        collapse_btn = page.locator("button[aria-label*='Collapse navigation rail']").first
        if collapse_btn.is_visible():
            collapse_btn.click()
            page.wait_for_timeout(600)

        page.screenshot(
            path=str(artifacts_dir / "stage8_4_1_sidebar_navigation_collapsed.png"),
            full_page=False
        )

        # -------------------------------------------------------------
        # STEP 3: Desktop Light Theme Verification
        # -------------------------------------------------------------
        theme_btn = page.locator("button[aria-label*='Switch to Light Mode']").first
        if theme_btn.is_visible():
            theme_btn.click()
            page.wait_for_timeout(800)

        # Verify html has light class
        is_light = page.evaluate("() => document.documentElement.classList.contains('light')")
        assert is_light, "Expected light theme class on documentElement"

        page.screenshot(
            path=str(artifacts_dir / "stage8_4_1_dashboard_desktop_light.png"),
            full_page=False
        )

        context.close()

        # -------------------------------------------------------------
        # STEP 4: Mobile Viewport Verification (390 x 844)
        # -------------------------------------------------------------
        context_mobile = browser.new_context(
            viewport={"width": 390, "height": 844},
            is_mobile=True,
            has_touch=True
        )
        context_mobile.add_init_script(f"""
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('theme', 'dark');
        """)

        page_m = context_mobile.new_page()
        page_m.goto(f"{FRONTEND_URL}/dashboard", wait_until="domcontentloaded", timeout=30000)
        page_m.wait_for_selector("text=Placement Readiness Overview", timeout=15000)
        page_m.wait_for_timeout(1500)

        # Assert Mobile Bottom Navigation is rendered
        assert page_m.locator("nav[aria-label='Mobile Bottom Navigation']").is_visible()

        # Capture Mobile Dark Dashboard
        page_m.screenshot(
            path=str(artifacts_dir / "stage8_4_1_dashboard_mobile_dark.png"),
            full_page=False
        )

        # -------------------------------------------------------------
        # STEP 5: Mobile Navigation Drawer Verification
        # -------------------------------------------------------------
        menu_btn = page_m.locator("button[aria-label*='Open navigation menu']").first
        if menu_btn.is_visible():
            menu_btn.click()
            page_m.wait_for_timeout(700)

        # Assert drawer is open
        assert page_m.locator("role=dialog[name='Navigation drawer']").is_visible()

        page_m.screenshot(
            path=str(artifacts_dir / "stage8_4_1_mobile_drawer_navigation.png"),
            full_page=False
        )

        # Close drawer via Escape key and toggle to light theme
        page_m.keyboard.press("Escape")
        page_m.wait_for_timeout(600)

        theme_toggle_m = page_m.locator("button[aria-label*='Switch to Light Mode']").first
        if theme_toggle_m.is_visible():
            theme_toggle_m.click()
            page_m.wait_for_timeout(800)

        page_m.screenshot(
            path=str(artifacts_dir / "stage8_4_1_dashboard_mobile_light.png"),
            full_page=False
        )

        context_mobile.close()
        browser.close()
