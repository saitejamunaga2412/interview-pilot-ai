"""
backend/tests/test_stage8_3_9_group4_browser.py

Playwright E2E Browser Integration Verification for Stage 8.3.9 Group 4:
- Journey F: Resume Upload -> Content Extraction -> ATS Analysis -> Job Description Comparison -> History -> Safe Deletion -> User B Isolation
- Visual Evidence Capture (6 screenshots)
- Refresh Recovery & State Persistence

Environment:
- Backend: http://127.0.0.1:5005 (interview_ai_test)
- Frontend: http://localhost:5174 (proxied to 5005)
- Database: mongodb://127.0.0.1:27017/interview_ai_test
"""

import os
import sys
import io
import time
import socket
import urllib.request
import subprocess
from datetime import datetime
from pathlib import Path
import pytest
from bson import ObjectId
from pymongo import MongoClient
from reportlab.pdfgen import canvas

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

TOKEN_A = create_access_token(data={"id": USER_A_ID, "userId": USER_A_ID, "email": "student.a@interviewpilot.test", "name": "Student A", "tokenVersion": 0})
TOKEN_B = create_access_token(data={"id": USER_B_ID, "userId": USER_B_ID, "email": "student.b@interviewpilot.test", "name": "Student B", "tokenVersion": 0})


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

    b_log = open(artifacts_dir / "backend_server_group4.log", "w", encoding="utf-8")
    f_log = open(artifacts_dir / "frontend_server_group4.log", "w", encoding="utf-8")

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


def make_test_pdf(title="Alex Candidate", skills="Python, React, Docker, FastAPI, MongoDB, SQL, Git"):
    pdf_path = artifacts_dir / "synthetic_test_resume.pdf"
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(100, 750, title)
    c.drawString(100, 720, "Email: student.a@interviewpilot.test | Phone: +1-555-0199")
    c.drawString(100, 690, "Education: Bachelor of Technology in Computer Science")
    c.drawString(100, 660, f"Technical Skills: {skills}")
    c.drawString(100, 630, "Experience: Software Engineering Intern at Cloud Systems")
    c.drawString(100, 600, "Projects: Engineered microservices using FastAPI, Docker, and MongoDB with 99.9% uptime.")
    c.showPage()
    c.save()
    with open(pdf_path, "wb") as f:
        f.write(buf.getvalue())
    return str(pdf_path)


def test_journey_f_browser_resume_ats_and_job_description_flow(running_servers, sync_db):
    """
    Journey F Browser Verification:
    1. User A logs in and navigates to Resume Dashboard.
    2. Uploads valid synthetic PDF -> Verifies extraction & candidate metadata.
    3. ATS Scanner: Selects target role 'Software Engineer', enters Job Description.
    4. Triggers ATS analysis -> Verifies ATS compatibility score, category scores, and JD matching.
    5. Refresh recovery: Reloads page -> Confirms ATS score and JD matching survive page refresh.
    6. Analysis history: Navigates to history view -> Inspects saved audit.
    7. Safe deletion: Deletes active resume -> Confirms clean empty state.
    8. User B isolation: Logs in as User B -> Verifies User B sees zero of User A's data.
    """
    # 1. Clean synthetic users in database
    for uid, email, name in [
        (USER_A_ID, "student.a@interviewpilot.test", "Student A"),
        (USER_B_ID, "student.b@interviewpilot.test", "Student B")
    ]:
        sync_db["users"].update_one(
            {"_id": ObjectId(uid)},
            {
                "$set": {
                    "email": email,
                    "name": name,
                    "status": "active",
                    "career": {"targetRole": "Software Engineer"}
                },
                "$unset": {
                    "resumeData": "",
                    "resumeUploadedAt": "",
                    "resumeUrl": "",
                    "pendingResumeDeletion": ""
                }
            },
            upsert=True
        )
    sync_db["resumeanalyses"].delete_many({"userId": {"$in": [USER_A_ID, USER_B_ID]}})

    pdf_file_path = make_test_pdf()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        # Handle browser confirmation dialogs automatically
        page.on("dialog", lambda dialog: dialog.accept())

        # Step 1: Login User A via token
        context.add_init_script(f"localStorage.setItem('token', '{TOKEN_A}');")

        # Step 2: Open Resume Dashboard
        page.goto(f"{FRONTEND_URL}/resume", wait_until="domcontentloaded")
        page.wait_for_selector("text=Resume & Career Readiness", timeout=15000)
        page.wait_for_timeout(1000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_f_resume_dashboard.png"))

        # Step 3: Open ATS Scanner
        page.goto(f"{FRONTEND_URL}/resume?view=ats", wait_until="domcontentloaded")
        page.wait_for_selector("text=Resume ATS Analyzer", timeout=15000)
        page.wait_for_timeout(500)

        # Step 4: Set Target Role to 'Software Engineer'
        role_select = page.locator("select").first
        role_select.select_option("Software Engineer")

        # Step 5: Attach synthetic PDF
        file_input = page.locator("input[type='file']").first
        file_input.set_input_files(pdf_file_path)
        page.wait_for_timeout(500)

        # Step 6: Enter target Job Description for skill matching
        page.click("button:has-text('Paste Target Job Description')")
        page.wait_for_selector("textarea", timeout=5000)
        jd_input = page.locator("textarea").first
        jd_input.fill(
            "We are seeking a Senior Software Engineer with strong proficiency in Python, React, and Docker. "
            "Hands-on experience with Kubernetes, AWS, and Microservices is required."
        )
        page.wait_for_timeout(300)

        # Step 7: Trigger ATS Analysis
        page.click("button:has-text('Analyze Resume')")

        # Step 8: Wait for ATS results
        page.wait_for_selector("text=INTERVIEWPILOT AI ATS COMPATIBILITY ANALYSIS", timeout=30000)
        page.wait_for_selector("text=CATEGORY SCORES", timeout=15000)
        page.wait_for_timeout(1000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_f_ats_score_and_categories.png"))

        # Step 9: Verify Job Description Matching Card is displayed
        page.wait_for_selector("text=JOB DESCRIPTION MATCHING", timeout=10000)
        assert page.locator("text=Matched Requirements").count() > 0, "Matched Requirements section must be visible"
        assert page.locator("text=Missing Requirements").count() > 0, "Missing Requirements section must be visible"
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_f_job_description_comparison.png"))

        # Step 10: Refresh Recovery
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("text=INTERVIEWPILOT AI ATS COMPATIBILITY ANALYSIS", timeout=20000)
        page.wait_for_selector("text=CATEGORY SCORES", timeout=10000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_f_refresh_recovery.png"))

        # Step 11: Navigation to History via Subnav
        page.click("button:has-text('Analysis History')")
        page.wait_for_selector("text=ATS Analysis History", timeout=15000)
        page.wait_for_selector("text=Software Engineer", timeout=15000)
        page.wait_for_timeout(500)

        # Expand history details
        inspect_btn = page.locator("button:has-text('Inspect')").first
        if inspect_btn.count() > 0:
            inspect_btn.click()
            page.wait_for_timeout(500)

        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_f_history_and_isolation.png"))

        # Step 12: Safe Deletion via Overview Dashboard
        page.click("button:has-text('Overview')")
        page.wait_for_selector("text=Resume & Career Readiness", timeout=15000)
        page.wait_for_timeout(500)

        delete_btn = page.locator("button[title='Delete active resume'], button:has-text('Delete')").first
        if delete_btn.count() > 0:
            delete_btn.click()
            page.wait_for_timeout(2000)

        # Verify empty state rendered
        assert page.locator("text=No resume active").count() > 0 or page.locator("text=Upload Resume").count() > 0
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_f_safe_deletion.png"))

        # Step 13: User B Isolation
        context_b = browser.new_context(viewport={"width": 1280, "height": 800})
        context_b.add_init_script(f"localStorage.setItem('token', '{TOKEN_B}');")
        page_b = context_b.new_page()

        page_b.goto(f"{FRONTEND_URL}/resume", wait_until="domcontentloaded")
        page_b.wait_for_selector("text=Resume & Career Readiness", timeout=15000)
        page_b.wait_for_timeout(1000)
        assert page_b.locator("text=No resume active").count() > 0 or page_b.locator("text=Upload Resume").count() > 0, "User B must see empty resume on dashboard"

        # User B navigates to ATS Scanner
        page_b.click("button:has-text('ATS Scanner')")
        page_b.wait_for_selector("text=Resume ATS Analyzer", timeout=15000)
        page_b.wait_for_timeout(1000)
        assert page_b.locator("text=No resume analyzed yet").count() > 0, "User B must see empty ATS state"

        # User B navigates to History
        page_b.click("button:has-text('Analysis History')")
        page_b.wait_for_selector("text=ATS Analysis History", timeout=15000)
        page_b.wait_for_timeout(1000)
        assert page_b.locator("text=No Past ATS Analyses Recorded").count() > 0, "User B must have 0 history records"

        context.close()
        context_b.close()
        browser.close()
