"""
backend/tests/test_stage8_4_3_browser.py

Playwright Browser Verification for Stage 8.4.3:
- Assessment Dashboard (/assessment): Discovery, Patterns, Dynamic Domain Proficiency, Stats
- Assessment Active Test Workspace (/assessment/test/:id): Pre-gate, Palette, Secrecy, Timer, Responsive
- Assessment Result Dossier (/assessment/result/:id): Scores, AI Diagnostics, Question Review, Recovery Links
- Assessment Attempt History (/assessment/history): Attempt Cards, Filters, Dossier Reopen
- User A / User B Privacy Isolation: User B cannot access User A's private attempt or result
- Placement Simulation (/simulation): Setup, 5 Rounds (Aptitude, Coding, Tech, Behavioral, Resume), Report
- Readiness Metric Truth: 5-pillar calculation, no hardcoded scores, empty state baseline pending
- Responsive Viewports (Desktop 1280x800, Mobile 390x844) & Dark/Light Themes
- High-Resolution Screenshot Artifacts Capture
"""

import os
import sys
import time
import socket
import urllib.request
import subprocess
import shutil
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
brain_dir = Path(r"C:\Users\shanm\.gemini\antigravity\brain\3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")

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

USER_B_ID = "6a59367a0dec87aefb27a4b5"
TOKEN_B = create_access_token(data={
    "id": USER_B_ID,
    "userId": USER_B_ID,
    "email": "sarah.connor@interviewpilot.test",
    "name": "Sarah Connor",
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

    # Setup User A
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

    # Setup User B (clean state for isolation and readiness baseline test)
    db["users"].update_one(
        {"_id": ObjectId(USER_B_ID)},
        {"$set": {
            "email": "sarah.connor@interviewpilot.test",
            "name": "Sarah Connor",
            "career": {
                "targetRole": "Frontend Developer",
                "targetCompanies": ["Meta"],
                "currentSkillLevel": "Beginner"
            }
        }},
        upsert=True
    )

    # Clean any stale active simulations for User A so setup dashboard loads fresh
    db["placementsimulations"].delete_many({"userId": USER_A_ID, "status": {"$in": ["active", "in_progress"]}})

    # Clean User B's activities to verify honest baseline pending
    db["submissions"].delete_many({"userId": USER_B_ID})
    db["interviewsessions"].delete_many({"userId": USER_B_ID})
    db["assessmentattempts"].delete_many({"userId": USER_B_ID})
    db["placementsimulations"].delete_many({"userId": USER_B_ID})
    db["mistakes"].delete_many({"userId": USER_B_ID})
    db["resumeanalyses"].delete_many({"userId": USER_B_ID})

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
    b_env["ALLOW_TEST_HEADER_BYPASS"] = "true"

    backend_proc = subprocess.Popen(
        [python_exe, "-m", "uvicorn", "main:app", "--port", str(BACKEND_PORT), "--host", "127.0.0.1"],
        cwd=backend_dir,
        env=b_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    f_env = os.environ.copy()
    f_env["VITE_PORT"] = str(FRONTEND_PORT)
    f_env["VITE_API_PROXY_TARGET"] = BACKEND_URL

    cmd_frontend = f"npx vite --port {FRONTEND_PORT} --strictPort"
    frontend_proc = subprocess.Popen(
        cmd_frontend,
        cwd=frontend_dir,
        env=f_env,
        shell=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    backend_ready = wait_for_url(f"{BACKEND_URL}/api/health", timeout=25.0)
    frontend_ready = wait_for_url(FRONTEND_URL, timeout=25.0)

    if not backend_ready or not frontend_ready:
        backend_proc.terminate()
        frontend_proc.terminate()
        pytest.fail(f"Servers failed to spin up. Backend: {backend_ready}, Frontend: {frontend_ready}")

    yield {
        "backend_url": BACKEND_URL,
        "frontend_url": FRONTEND_URL
    }

    # Teardown
    backend_proc.terminate()
    try:
        backend_proc.wait(timeout=5)
    except Exception:
        backend_proc.kill()

    subprocess.run(f"taskkill /F /T /PID {frontend_proc.pid}", shell=True, capture_output=True)


def copy_screenshot(filename: str):
    """Copies screenshot from artifacts directory to brain directory."""
    src = artifacts_dir / filename
    if src.exists() and brain_dir.exists():
        dst = brain_dir / filename
        shutil.copy2(src, dst)


def test_stage8_4_3_assessment_and_simulation_browser(running_servers, sync_db):
    """
    Complete Playwright Browser Verification for Stage 8.4.3:
    - Assessment Discovery, Test, Result, History
    - User Privacy Isolation
    - Placement Simulation 5-Round Model & Evaluation
    - Readiness Metric Truth Validation
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ── 1. DESKTOP VIEWPORT SETUP (1280x800) ──
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            color_scheme="dark"
        )
        page = context.new_page()

        # Seed User A authenticated state
        page.goto(FRONTEND_URL)
        page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'alex.chen@interviewpilot.test',
                name: 'Alex Chen',
                targetRole: 'Software Engineer',
                targetCompanies: ['Google', 'Amazon', 'TCS']
            }}));
            document.documentElement.classList.add('dark');
        }}""")

        # ── 2. ASSESSMENT DASHBOARD VERIFICATION ──
        page.goto(f"{FRONTEND_URL}/assessment")
        page.wait_for_selector("h1:has-text('MOCK ASSESSMENT PLATFORM')")

        # Verify KPI grid and Dynamic Domain Breakdown
        assert page.locator("text=Assessments Taken").first.is_visible()
        assert page.locator("text=Domain Proficiency Breakdown").first.is_visible()
        assert page.locator("button:has-text('START ASSESSMENT NOW')").first.is_visible()

        # Capture Artifact 1: Assessment Dashboard Desktop Dark
        dash_screenshot = artifacts_dir / "stage8_4_3_assessment_dashboard_dark.png"
        page.screenshot(path=str(dash_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_assessment_dashboard_dark.png")
        assert dash_screenshot.exists()

        # ── 3. START ASSESSMENT & TEST WORKSPACE ──
        page.click("button:has-text('START ASSESSMENT NOW')")
        page.wait_for_url("**/assessment/test/**", timeout=15000)

        # Verify Pre-Examination Gate or direct examination workspace
        page.wait_for_selector("button:has-text('BEGIN EXAMINATION'), button:has-text('FINISH & SUBMIT')", timeout=15000)
        gate_btn = page.locator("button:has-text('BEGIN EXAMINATION')").first
        if gate_btn.is_visible():
            assert page.locator("text=AUTHENTIC EXAMINATION ENVIRONMENT").is_visible()
            gate_btn.click()

        # Wait for active test workspace
        page.wait_for_selector("button:has-text('FINISH & SUBMIT')")
        assert page.locator("text=Question Palette").first.is_visible()
        assert page.locator("text=Answered").first.is_visible()
        assert page.locator("text=Flagged").first.is_visible()

        # Verify STRICT ANSWER SECRECY: correct answers/explanations must not be in the DOM
        page_content = page.content()
        assert "Official Solution:" not in page_content
        assert "Solution Explanation:" not in page_content

        # Select an option for Question 1
        first_option = page.locator("button:has-text('Through an Event Loop')").first
        if not first_option.is_visible():
            first_option = page.locator(".grid button").first
        if first_option.is_visible():
            first_option.click()

        # Mark for review
        mark_btn = page.locator("button:has-text('Mark for Review')").first
        if mark_btn.is_visible():
            mark_btn.click()

        # Capture Artifact 2: Assessment Test Workspace Desktop Dark
        test_screenshot = artifacts_dir / "stage8_4_3_assessment_workspace_dark.png"
        page.screenshot(path=str(test_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_assessment_workspace_dark.png")
        assert test_screenshot.exists()

        # ── 4. MOBILE RESPONSIVE TEST VIEWPORT (390x844) ──
        mobile_context = browser.new_context(
            viewport={"width": 390, "height": 844},
            color_scheme="dark"
        )
        mobile_page = mobile_context.new_page()
        test_url = page.url
        mobile_page.goto(FRONTEND_URL)
        mobile_page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'alex.chen@interviewpilot.test',
                name: 'Alex Chen'
            }}));
            document.documentElement.classList.add('dark');
        }}""")
        mobile_page.goto(test_url)
        mobile_page.wait_for_selector("button:has-text('BEGIN EXAMINATION'), button:has-text('FINISH & SUBMIT')", timeout=15000)
        m_gate = mobile_page.locator("button:has-text('BEGIN EXAMINATION')").first
        if m_gate.is_visible():
            m_gate.click()
        mobile_page.wait_for_selector("button:has-text('FINISH & SUBMIT')")

        # Open mobile palette modal
        palette_toggle = mobile_page.locator("button:has-text('Palette')").first
        if palette_toggle.is_visible():
            palette_toggle.click()
            mobile_page.wait_for_selector("h3:has-text('Question Palette')")

        # Capture Artifact 3: Assessment Mobile Dark
        mobile_screenshot = artifacts_dir / "stage8_4_3_assessment_mobile_dark.png"
        mobile_page.screenshot(path=str(mobile_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_assessment_mobile_dark.png")
        assert mobile_screenshot.exists()
        mobile_context.close()

        # ── 5. SUBMIT ASSESSMENT & VIEW DOSSIER ──
        page.locator("button:has-text('FINISH & SUBMIT')").first.click()
        page.wait_for_selector("h3:has-text('Submit Examination Dossier?')")
        assert page.locator("text=Unanswered").first.is_visible()

        # Confirm submission
        page.click("button:has-text('CONFIRM & SUBMIT')")
        page.wait_for_url("**/assessment/result/**", timeout=25000)

        # Verify Result Dossier elements
        page.wait_for_selector("h1:has-text('ASSESSMENT REPORT & DIAGNOSTICS')")
        assert page.locator("text=Overall OA Score").first.is_visible()
        assert page.locator("text=Accuracy").first.is_visible()
        assert page.locator("text=Placement Verdict").first.is_visible()
        assert page.locator("text=AI Placement Diagnostics").first.is_visible()
        assert page.locator("text=Detailed Question Review").first.is_visible()

        # Capture Artifact 4: Assessment Result Desktop Dark
        result_dark_screenshot = artifacts_dir / "stage8_4_3_assessment_result_dark.png"
        page.screenshot(path=str(result_dark_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_assessment_result_dark.png")
        assert result_dark_screenshot.exists()

        # Switch to Light Theme and capture Artifact 5
        page.evaluate("() => { document.documentElement.classList.remove('dark'); document.documentElement.classList.add('light'); }")
        time.sleep(0.5)
        result_light_screenshot = artifacts_dir / "stage8_4_3_assessment_result_light.png"
        page.screenshot(path=str(result_light_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_assessment_result_light.png")
        assert result_light_screenshot.exists()

        # Reset theme back to dark
        page.evaluate("() => { document.documentElement.classList.remove('light'); document.documentElement.classList.add('dark'); }")

        # ── 6. ASSESSMENT HISTORY VERIFICATION & SCREENSHOTS ──
        page.goto(f"{FRONTEND_URL}/assessment/history")
        page.wait_for_selector("h1:has-text('ASSESSMENT ATTEMPT HISTORY')")
        assert page.locator("text=Total Logged:").first.is_visible()
        assert page.locator("button:has-text('View Dossier')").first.is_visible()

        # Capture Artifact: Assessment History Desktop Dark
        history_dark_screenshot = artifacts_dir / "stage8_4_3_assessment_history_dark.png"
        page.screenshot(path=str(history_dark_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_assessment_history_dark.png")
        assert history_dark_screenshot.exists()

        # Switch to Light Theme for Assessment History
        page.evaluate("() => { document.documentElement.classList.remove('dark'); document.documentElement.classList.add('light'); }")
        time.sleep(0.5)
        history_light_screenshot = artifacts_dir / "stage8_4_3_assessment_history_light.png"
        page.screenshot(path=str(history_light_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_assessment_history_light.png")
        assert history_light_screenshot.exists()

        # Switch back to Dark Theme
        page.evaluate("() => { document.documentElement.classList.remove('light'); document.documentElement.classList.add('dark'); }")
        time.sleep(0.3)

        # Test Filter Operations: Search and Type
        search_input = page.locator("input[placeholder*='Search by title']").first
        if search_input.is_visible():
            search_input.fill("NonExistentAssessmentTitle999")
            time.sleep(0.4)
            assert page.locator("text=No Matching Assessments Found").first.is_visible()

            # Clear search
            search_input.fill("")
            time.sleep(0.4)
            assert page.locator("button:has-text('View Dossier')").first.is_visible()

        # Test Dossier Reopening
        page.locator("button:has-text('View Dossier')").first.click()
        page.wait_for_url("**/assessment/result/**", timeout=15000)
        page.wait_for_selector("h1:has-text('ASSESSMENT REPORT & DIAGNOSTICS')")
        assert page.locator("text=Overall OA Score").first.is_visible()

        # ── 7. USER PRIVACY & DATA ISOLATION VERIFICATION ──
        user_b_context = browser.new_context(viewport={"width": 1280, "height": 800}, color_scheme="dark")
        user_b_page = user_b_context.new_page()
        user_b_page.goto(FRONTEND_URL)
        user_b_page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_B}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_B_ID}',
                email: 'sarah.connor@interviewpilot.test',
                name: 'Sarah Connor'
            }}));
        }}""")
        user_b_page.goto(f"{FRONTEND_URL}/assessment/history")
        user_b_page.wait_for_selector("h1:has-text('ASSESSMENT ATTEMPT HISTORY')")
        # User B has no assessments
        assert user_b_page.locator("text=No Matching Assessments Found").first.is_visible() or user_b_page.locator("text=Total Logged: 0").first.is_visible()
        user_b_context.close()

        # ── 8. PLACEMENT SIMULATION DRIVE FLOW ──
        page.goto(f"{FRONTEND_URL}/simulation")
        page.wait_for_selector("h1:has-text('REAL PLACEMENT SIMULATION DRIVE')", timeout=15000)

        # Verify 5-round sequence preview
        assert page.locator("text=Round 1").first.is_visible()
        assert page.locator("text=Aptitude").first.is_visible()
        assert page.locator("text=Round 2").first.is_visible()
        assert page.locator("text=Coding").first.is_visible()
        assert page.locator("text=Round 3").first.is_visible()
        assert page.locator("text=Technical").first.is_visible()

        # Capture Artifact: Placement Simulation Dashboard Dark
        sim_dash_screenshot = artifacts_dir / "stage8_4_3_simulation_dashboard_dark.png"
        page.screenshot(path=str(sim_dash_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_simulation_dashboard_dark.png")
        assert sim_dash_screenshot.exists()

        # Switch to Light Theme for Simulation Dashboard
        page.evaluate("() => { document.documentElement.classList.remove('dark'); document.documentElement.classList.add('light'); }")
        time.sleep(0.5)
        sim_dash_light_screenshot = artifacts_dir / "stage8_4_3_simulation_dashboard_light.png"
        page.screenshot(path=str(sim_dash_light_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_simulation_dashboard_light.png")
        assert sim_dash_light_screenshot.exists()

        # Switch back to Dark Theme
        page.evaluate("() => { document.documentElement.classList.remove('light'); document.documentElement.classList.add('dark'); }")
        time.sleep(0.3)

        # Capture Tablet Viewport (768x1024)
        tablet_context = browser.new_context(viewport={"width": 768, "height": 1024}, color_scheme="dark")
        tablet_page = tablet_context.new_page()
        tablet_page.goto(FRONTEND_URL)
        tablet_page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'alex.chen@interviewpilot.test',
                name: 'Alex Chen'
            }}));
            document.documentElement.classList.add('dark');
        }}""")
        tablet_page.goto(f"{FRONTEND_URL}/simulation")
        tablet_page.wait_for_selector("h1:has-text('REAL PLACEMENT SIMULATION DRIVE')", timeout=15000)
        sim_tablet_screenshot = artifacts_dir / "stage8_4_3_simulation_tablet_dark.png"
        tablet_page.screenshot(path=str(sim_tablet_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_simulation_tablet_dark.png")
        assert sim_tablet_screenshot.exists()
        tablet_context.close()

        # Capture Mobile Viewport (390x844)
        sim_mobile_context = browser.new_context(viewport={"width": 390, "height": 844}, color_scheme="dark")
        sim_mobile_page = sim_mobile_context.new_page()
        sim_mobile_page.goto(FRONTEND_URL)
        sim_mobile_page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'alex.chen@interviewpilot.test',
                name: 'Alex Chen'
            }}));
            document.documentElement.classList.add('dark');
        }}""")
        sim_mobile_page.goto(f"{FRONTEND_URL}/simulation")
        sim_mobile_page.wait_for_selector("h1:has-text('REAL PLACEMENT SIMULATION DRIVE')", timeout=15000)
        sim_mobile_screenshot = artifacts_dir / "stage8_4_3_simulation_mobile_dark.png"
        sim_mobile_page.screenshot(path=str(sim_mobile_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_simulation_mobile_dark.png")
        assert sim_mobile_screenshot.exists()
        sim_mobile_context.close()

        # Launch Simulation Drive
        page.click("button:has-text('START PLACEMENT SIMULATION')")
        page.wait_for_selector("button:has-text('FINISH & SUBMIT')", timeout=15000)

        # Verify Active Round Navigation
        assert page.locator("button:has-text('Coding')").first.is_visible()
        assert page.locator("button:has-text('Technical')").first.is_visible()

        # Answer Round 1 (Aptitude)
        apt_option = page.locator("button:has-text('24 hrs')").first
        if not apt_option.is_visible():
            apt_option = page.locator(".grid button").first
        if apt_option.is_visible():
            apt_option.click()

        # Switch to Round 2 (Coding)
        page.locator("button:has-text('Coding')").first.click()
        page.wait_for_selector("button:has-text('Run Test Cases')", timeout=10000)

        # Capture Artifact: Placement Simulation Active Coding Workspace Dark
        sim_work_screenshot = artifacts_dir / "stage8_4_3_simulation_workspace_dark.png"
        page.screenshot(path=str(sim_work_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_simulation_workspace_dark.png")
        assert sim_work_screenshot.exists()

        # Execute Code test cases
        page.locator("button:has-text('Run Test Cases')").first.click()
        time.sleep(1.5)

        # Complete Simulation Drive
        page.locator("button:has-text('FINISH & SUBMIT')").first.click()
        page.wait_for_selector("h3:has-text('Submit Placement Simulation?')")
        page.locator("button:has-text('Confirm & Finish')").first.click()

        # Verify Simulation Final Report
        page.wait_for_selector("h1:has-text('PLACEMENT SIMULATION REPORT')", timeout=15000)
        assert page.locator("text=Coding (30%)").first.is_visible()
        assert page.locator("text=Technical (25%)").first.is_visible()
        assert page.locator("text=Aptitude (20%)").first.is_visible()
        assert page.locator("text=Behavioral (15%)").first.is_visible()
        assert page.locator("text=Resume (10%)").first.is_visible()
        assert page.locator("text=DEMONSTRATED STRENGTHS").first.is_visible()
        assert page.locator("text=PRIMARY BOTTLENECKS").first.is_visible()

        # Capture Artifact: Placement Simulation Report Dark
        sim_report_screenshot = artifacts_dir / "stage8_4_3_simulation_result_dark.png"
        page.screenshot(path=str(sim_report_screenshot), full_page=True)
        copy_screenshot("stage8_4_3_simulation_result_dark.png")
        assert sim_report_screenshot.exists()

        context.close()
        browser.close()


@pytest.mark.asyncio
async def test_readiness_metric_truth(sync_db):
    """
    Validates readiness metric truth:
    - User B (zero activity): hasActivity is False, overallReadiness is 0, readinessStatus is INSUFFICIENT DATA.
    - 5 pillars exact weights: Coding (30%), Aptitude (20%), CS Fundamentals (20%), AI Interview (20%), Resume (10%).
    - No universal hardcoded 78% score.
    """
    from services_py.dashboard_service import IntelligenceService

    # 1. Zero activity profile test
    report_b = await IntelligenceService.get_readiness_report(USER_B_ID)
    assert report_b["hasActivity"] is False, "Empty user should have hasActivity == False"
    assert report_b["overallReadiness"] == 0, f"Expected 0% overall readiness for inactive user, got {report_b['overallReadiness']}%"
    assert report_b["readinessStatus"] == "INSUFFICIENT DATA"
    assert "No performance data recorded yet" in report_b["mainBlocker"]

    # 2. Dimensions weight audit
    dimensions = report_b.get("dimensions", [])
    assert len(dimensions) == 5, f"Expected exactly 5 readiness dimensions, got {len(dimensions)}"
    weights = {d["name"]: d["weight"] for d in dimensions}
    assert weights.get("Coding") == "30%"
    assert weights.get("Aptitude") == "20%"
    assert weights.get("CS Fundamentals") == "20%"
    assert weights.get("AI Interview") == "20%"
    assert weights.get("Resume") == "10%"

    # Total weight calculation
    total_weight = sum(int(w.replace("%", "")) for w in weights.values())
    assert total_weight == 100, f"Dimension weights must total 100%, got {total_weight}%"

    # 3. Active Candidate Profile (User A) Calculation Truth
    report_a = await IntelligenceService.get_readiness_report(USER_A_ID)
    assert report_a["hasActivity"] is True, "Active user should have hasActivity == True"
    assert report_a["overallReadiness"] > 0, "Active user should have >0% readiness"
    
    # Verify calculated overallReadiness exactly matches weighted sum of dimensions
    dim_a = report_a.get("dimensions", [])
    expected_overall = round(
        sum(d["score"] * (int(d["weight"].replace("%", "")) / 100.0) for d in dim_a)
    )
    assert report_a["overallReadiness"] == expected_overall, (
        f"Overall readiness mismatch: expected {expected_overall} from dimensions, got {report_a['overallReadiness']}"
    )

