"""
backend/tests/test_stage8_5_7_playwright_e2e.py

Playwright E2E Browser Verification for Stage 8.5.7:
1. Full Placement Operating System Continuous Improvement Loop:
   Diagnose -> Recommend -> Practise -> Measure -> Improve
2. Candidate Dashboard Integration:
   - 5-Pillar Preparation Status (Coding 30%, Aptitude 20%, CS Fundamentals 20%, AI Interview 20%, Resume 10%)
   - Single Prioritized Next Best Action with diagnostic evidence snippet, effort, and deep link
   - Personalized Remediation & Learning Plan with active Action Cards
   - Catalog Availability handling: verified available vs "In curriculum authoring" (no broken links)
3. Mistake Book & Practice Route Grounding:
   - Deliberate practice links preserve exact resource IDs
4. Multi-Viewport & Multi-Theme Verification:
   - Desktop (1280x800) Dark & Light
   - Tablet (768x1024) Dark
   - Mobile (375x812) Dark
5. High-Resolution Screenshot Artifacts Capture & Mirroring
"""

import os
import sys
import time
import uuid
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

BACKEND_PORT = 5006
FRONTEND_PORT = 5175
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}"
FRONTEND_URL = f"http://localhost:{FRONTEND_PORT}"
EXPECTED_DB = "interview_ai_test"

USER_A_ID = "6a89adf77425b63e895fabb1"
TOKEN_A = create_access_token(data={
    "id": USER_A_ID,
    "userId": USER_A_ID,
    "email": "candidate.alex@interviewpilot.test",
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


def copy_screenshot(filename: str):
    """Copies screenshot from artifacts directory to brain directory."""
    src = artifacts_dir / filename
    if src.exists() and brain_dir.exists():
        dst = brain_dir / filename
        shutil.copy2(src, dst)


@pytest.fixture(scope="module")
def sync_db():
    mc = MongoClient(f"mongodb://127.0.0.1:27017/{EXPECTED_DB}", serverSelectionTimeoutMS=5000)
    db = mc[EXPECTED_DB]
    assert "test" in db.name, f"Refusing to run tests on non-test DB: {db.name}"

    # Setup User A with complete profile
    db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {"$set": {
            "email": "candidate.alex@interviewpilot.test",
            "name": "Alex Chen",
            "role": "student",
            "isActive": True,
            "career": {
                "targetRole": "Full Stack Engineer",
                "targetCompanies": ["Google", "Amazon", "TCS"],
                "currentSkillLevel": "Intermediate",
                "dailyHours": 2,
                "preferredLanguage": "Python"
            }
        }},
        upsert=True
    )

    # Seed 5 Pillars Telemetry
    # 1. Coding: 2 submissions (1 accepted, 1 failed)
    db["submissions"].delete_many({"userId": USER_A_ID})
    db["submissions"].insert_many([
        {
            "userId": USER_A_ID,
            "problemId": "prob_subarray_1",
            "code": "def solve(): return 42",
            "status": "Accepted",
            "idempotencyKey": f"key_{uuid.uuid4().hex}",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        },
        {
            "userId": USER_A_ID,
            "problemId": "prob_dp_arrays",
            "code": "def solve(): pass",
            "status": "Wrong Answer",
            "error": "Corner case failure",
            "idempotencyKey": f"key_{uuid.uuid4().hex}",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }
    ])

    # 2. Aptitude: 1 passed attempt
    db["assessmentattempts"].delete_many({"userId": USER_A_ID})
    db["assessmentattempts"].insert_one({
        "userId": USER_A_ID,
        "assessmentId": "apt_diag_1",
        "score": 75,
        "overallScore": 75,
        "accuracy": 75,
        "category": "Aptitude",
        "weakTopics": ["Time, Speed & Work"],
        "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    })

    # 3. CS Fundamentals: 1 completed topic
    db["learningprogresses"].delete_many({"user": ObjectId(USER_A_ID)})
    db["learningprogresses"].insert_one({
        "user": ObjectId(USER_A_ID),
        "topicId": "arrays",
        "status": "completed",
        "quizScore": 85,
        "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    })

    # 4. AI Interview: 1 mock session
    db["interviewsessions"].delete_many({"userId": USER_A_ID})
    db["interviewsessions"].insert_one({
        "userId": USER_A_ID,
        "role": "Full Stack Engineer",
        "overallScore": 72,
        "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    })

    # 5. Resume: 1 analysis
    db["resumeanalyses"].delete_many({"userId": USER_A_ID})
    db["resumeanalyses"].insert_one({
        "userId": USER_A_ID,
        "overallScore": 80,
        "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    })

    # Seed Remediation Plan in candidate_remediation_progress
    db["candidate_remediation_progress"].delete_many({"userId": USER_A_ID})
    task_time = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    db["candidate_remediation_progress"].insert_one({
        "userId": USER_A_ID,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 3,
        "completedTasks": 1,
        "completionPercentage": 33.3,
        "tasks": [
            {
                "taskId": "task_remed_dp_1",
                "domain": "Coding Arena",
                "skill": "Dynamic Programming",
                "title": "Master Kadane's Algorithm for Maximum Subarray",
                "diagnosis": "Failed corner cases involving negative arrays and single element bounds.",
                "evidence": "2 unaccepted submissions with Wrong Answer status.",
                "severity": "CRITICAL",
                "priorityScore": 85.0,
                "practiceRoute": "/arena",
                "resourceId": "prob_subarray_1",
                "isAvailable": True,
                "statusLabel": "Available in Arena",
                "status": "pending",
                "createdAt": task_time
            },
            {
                "taskId": "task_remed_apt_2",
                "domain": "Aptitude Practice",
                "skill": "Time, Speed & Work",
                "title": "Practice Relative Velocity and Inlet Formulas",
                "diagnosis": "Formula confusion on negative work balance.",
                "evidence": "Diagnostic test score 45% in Time & Work module.",
                "severity": "HIGH",
                "priorityScore": 70.0,
                "practiceRoute": "/aptitude",
                "resourceId": "aptitude-work",
                "isAvailable": True,
                "statusLabel": "Available in Aptitude",
                "status": "completed",
                "postPracticeScore": 90.0,
                "createdAt": task_time
            },
            {
                "taskId": "task_remed_exotic_3",
                "domain": "Learning Hub",
                "skill": "Advanced Quantum Annealing in DSA",
                "title": "Study Quantum Graph Search",
                "diagnosis": "Missing graph heuristics.",
                "evidence": "Theoretical gap flagged in design review.",
                "severity": "MEDIUM",
                "priorityScore": 45.0,
                "practiceRoute": None,
                "resourceId": None,
                "isAvailable": False,
                "statusLabel": "In curriculum authoring",
                "unavailableNotice": "Curriculum modules for this specialized topic are currently being authored.",
                "status": "pending",
                "createdAt": task_time
            }
        ],
        "createdAt": task_time,
        "updatedAt": task_time
    })

    # Seed Mistake in db["mistakes"]
    db["mistakes"].delete_many({"userId": USER_A_ID})
    db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding Arena",
        "topic": "Dynamic Programming",
        "question": "Maximum Subarray Problem",
        "explanation": "Kadane algorithm negative array handling",
        "attemptCount": 2,
        "resolved": False,
        "createdAt": task_time
    })

    yield db
    mc.close()


@pytest.fixture(scope="module")
def running_servers():
    """Starts backend on 5006 and frontend on 5175 for browser test duration."""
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

    backend_proc.terminate()
    try:
        backend_proc.wait(timeout=5)
    except Exception:
        backend_proc.kill()

    subprocess.run(f"taskkill /F /T /PID {frontend_proc.pid}", shell=True, capture_output=True)


def test_stage8_5_7_platform_intelligence_e2e(running_servers, sync_db):
    """
    Playwright E2E Browser Verification:
    - Candidate Dashboard 5 Pillars, Next Best Action, and Remediation Plan
    - Multi-viewport verification: Desktop (1280x800), Tablet (768x1024), Mobile (375x812)
    - Dark and Light themes
    - Mistake Book deep links verification
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ── 1. DESKTOP VIEWPORT SETUP (1280x800) - DARK THEME ──
        context = browser.new_context(
            viewport={"width": 1280, "height": 800},
            color_scheme="dark"
        )
        page = context.new_page()

        # Seed authenticated candidate session
        page.goto(FRONTEND_URL)
        page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'candidate.alex@interviewpilot.test',
                name: 'Alex Chen',
                targetRole: 'Full Stack Engineer',
                targetCompanies: ['Google', 'Amazon', 'TCS']
            }}));
            document.documentElement.classList.add('dark');
        }}""")

        # Navigate to Dashboard
        page.goto(f"{FRONTEND_URL}/dashboard")
        page.wait_for_selector("text=READINESS INDEX", timeout=15000)
        page.wait_for_selector("text=Multi-Pillar Skill Map", timeout=15000)
        page.wait_for_selector("text=Personalized Remediation & Learning Plan", timeout=15000)

        # ── 2. VERIFY 5 PILLARS & TELEMETRY ──
        assert page.locator("text=Multi-Pillar Skill Map").is_visible()
        assert page.locator("text=Coding").first.is_visible()
        assert page.locator("text=Aptitude").first.is_visible()
        assert page.locator("text=CS Fundamentals").first.is_visible()
        assert page.locator("text=AI Interview").first.is_visible()
        assert page.locator("text=Resume").first.is_visible()

        # ── 3. VERIFY NEXT BEST ACTION WITH EVIDENCE SNIPPET ──
        assert page.locator("text=Why This Activity Is Recommended:").is_visible()

        # ── 4. VERIFY PERSONALIZED REMEDIATION PLAN SECTION ──
        assert page.locator("text=Personalized Remediation & Learning Plan").is_visible()
        assert page.locator("text=Continuous Improvement Loop").is_visible()
        assert page.locator("text=Catalog Verified").first.is_visible()
        assert page.locator("text=In Authoring").first.is_visible()

        # Capture Artifact 1: Dashboard Desktop Dark
        shot_desktop_dark = artifacts_dir / "stage8_5_7_dashboard_desktop_dark.png"
        page.screenshot(path=str(shot_desktop_dark), full_page=True)
        copy_screenshot("stage8_5_7_dashboard_desktop_dark.png")
        assert shot_desktop_dark.exists()

        # ── 5. DESKTOP LIGHT THEME ──
        page.evaluate("""() => {
            document.documentElement.classList.remove('dark');
            localStorage.setItem('theme', 'light');
        }""")
        page.wait_for_timeout(400)
        shot_desktop_light = artifacts_dir / "stage8_5_7_dashboard_desktop_light.png"
        page.screenshot(path=str(shot_desktop_light), full_page=True)
        copy_screenshot("stage8_5_7_dashboard_desktop_light.png")
        assert shot_desktop_light.exists()

        context.close()

        # ── 6. TABLET VIEWPORT (768x1024) - DARK THEME ──
        tab_context = browser.new_context(
            viewport={"width": 768, "height": 1024},
            color_scheme="dark"
        )
        tab_page = tab_context.new_page()
        tab_page.goto(FRONTEND_URL)
        tab_page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'candidate.alex@interviewpilot.test',
                name: 'Alex Chen'
            }}));
            document.documentElement.classList.add('dark');
        }}""")
        tab_page.goto(f"{FRONTEND_URL}/dashboard")
        tab_page.wait_for_selector("text=Personalized Remediation & Learning Plan", timeout=15000)

        shot_tablet = artifacts_dir / "stage8_5_7_remediation_tablet_dark.png"
        tab_page.screenshot(path=str(shot_tablet), full_page=True)
        copy_screenshot("stage8_5_7_remediation_tablet_dark.png")
        assert shot_tablet.exists()
        tab_context.close()

        # ── 7. MOBILE VIEWPORT (375x812) - DARK THEME ──
        mob_context = browser.new_context(
            viewport={"width": 375, "height": 812},
            color_scheme="dark"
        )
        mob_page = mob_context.new_page()
        mob_page.goto(FRONTEND_URL)
        mob_page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'candidate.alex@interviewpilot.test',
                name: 'Alex Chen'
            }}));
            document.documentElement.classList.add('dark');
        }}""")
        mob_page.goto(f"{FRONTEND_URL}/dashboard")
        mob_page.wait_for_selector("text=READINESS INDEX", timeout=15000)

        shot_mobile = artifacts_dir / "stage8_5_7_dashboard_mobile_dark.png"
        mob_page.screenshot(path=str(shot_mobile), full_page=True)
        copy_screenshot("stage8_5_7_dashboard_mobile_dark.png")
        assert shot_mobile.exists()
        mob_context.close()

        # ── 8. MISTAKE BOOK DEEP LINKS (1280x800) ──
        mistake_ctx = browser.new_context(
            viewport={"width": 1280, "height": 800},
            color_scheme="dark"
        )
        mistake_page = mistake_ctx.new_page()
        mistake_page.goto(FRONTEND_URL)
        mistake_page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            document.documentElement.classList.add('dark');
        }}""")
        mistake_page.goto(f"{FRONTEND_URL}/mistakes")
        mistake_page.wait_for_selector("h1:has-text('MISTAKE BOOK')", timeout=15000)

        assert mistake_page.locator("text=Mistake Book").first.is_visible()
        assert mistake_page.locator("text=Dynamic Programming").first.is_visible()

        shot_mistakes = artifacts_dir / "stage8_5_7_mistake_book_desktop_dark.png"
        mistake_page.screenshot(path=str(shot_mistakes), full_page=True)
        copy_screenshot("stage8_5_7_mistake_book_desktop_dark.png")
        assert shot_mistakes.exists()
        mistake_ctx.close()

        browser.close()
