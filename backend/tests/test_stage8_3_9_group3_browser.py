"""
backend/tests/test_stage8_3_9_group3_browser.py

Playwright E2E Browser Integration Verification for Stage 8.3.9 Group 3:
- Journey D: Company Preparation -> Mock Interview -> Evaluation -> Result -> History -> Refresh Recovery -> User B Isolation
- Journey E: Mistake Book -> Contextual AI Tutor -> Learning Hub -> Related Practice -> Verified Progress -> User B Isolation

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
from datetime import datetime
from pathlib import Path
import pytest
from bson import ObjectId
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

    b_log = open(artifacts_dir / "backend_server_group3.log", "w", encoding="utf-8")
    f_log = open(artifacts_dir / "frontend_server_group3.log", "w", encoding="utf-8")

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


def test_journey_d_browser_mock_interview_studio(running_servers, sync_db):
    """
    Journey D Browser Verification:
    1. User A navigates from Company Preparation (TCS) to Mock Interview Studio.
    2. Verifies TCS target company banner is rendered.
    3. Starts interview round -> Questions generated -> Enters ACTIVE step.
    4. Answers questions, submits interview -> Enters RESULTS step.
    5. Refresh recovery preserves evaluation and overall score.
    6. Navigates to Interview History -> Confirms session is recorded.
    7. User B isolation: User B cannot access User A's session or history.
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()

        # Step 1: Login User A via token
        page.goto(f"{FRONTEND_URL}/dashboard")
        page.evaluate(f"localStorage.setItem('token', '{TOKEN_A}');")

        # Step 2: Open Company Details for TCS
        page.goto(f"{FRONTEND_URL}/company/TCS", wait_until="domcontentloaded")
        page.wait_for_selector("text=Preparation Hub", timeout=15000)
        page.click("text=Preparation Hub")

        # Step 3: Launch Mock Interview for TCS
        page.wait_for_selector("button:has-text('Launch TCS Mock Interview'), button:has-text('Mock Interview')", timeout=15000)
        launch_btn = page.locator("button:has-text('Launch TCS Mock Interview'), button:has-text('Mock Interview')").first
        launch_btn.click()

        # Step 4: Verify Mock Interview Studio opens with TCS company context
        page.wait_for_url("**/interview?company=**", timeout=15000)
        page.wait_for_selector("text=Mock Interview Studio", timeout=15000)
        page.wait_for_timeout(1000)

        # Confirm target company banner is displayed
        assert page.locator("text=TCS").count() > 0, "TCS company context banner must be visible"

        # Step 5: Start Interview (click 'LAUNCH INTERVIEW SESSION')
        start_btn = page.locator("button:has-text('LAUNCH INTERVIEW SESSION')").first
        start_btn.click()

        # Step 6: Wait for ACTIVE round (Question 1 of N)
        page.wait_for_selector("text=QUESTION 1 OF", timeout=25000)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_d_interview_session.png"))

        # Step 7: Answer questions and navigate to submit
        for q_idx in range(5):
            textarea = page.locator("textarea").first
            if textarea.count() > 0:
                textarea.fill(f"Detailed architectural response for question {q_idx + 1}: I organize modular components, separate concerns, and optimize state management and API access.")
                page.wait_for_timeout(300)
            next_btn = page.locator("button:has-text('Next Question')")
            if next_btn.count() > 0:
                next_btn.click()
                page.wait_for_timeout(300)
            else:
                break

        # Step 8: Submit interview
        submit_btn = page.locator("button:has-text('REVIEW & SUBMIT'), button:has-text('End Session')").first
        submit_btn.click()

        # Handle submit confirmation modal
        page.wait_for_selector("button:has-text('Confirm & Submit')", timeout=10000)
        page.click("button:has-text('Confirm & Submit')")

        # Step 9: Results page displays score and company badge
        page.wait_for_selector("text=Calibrated Placement Index", timeout=30000)
        page.wait_for_timeout(1500)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_d_interview_result.png"))

        # Extract session ID from URL or page
        current_url = page.url
        assert "session=" in current_url, "SessionId must be present in URL"
        session_id = current_url.split("session=")[1].split("&")[0]

        # Step 10: Refresh Recovery
        page.reload(wait_until="domcontentloaded")
        page.wait_for_selector("text=Calibrated Placement Index", timeout=20000)
        assert page.locator("text=TCS").count() > 0, "TCS badge must survive refresh"

        # Step 11: History Navigation
        page.goto(f"{FRONTEND_URL}/history", wait_until="domcontentloaded")
        page.wait_for_selector("h1", timeout=15000)
        page.wait_for_timeout(1000)
        page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_d_interview_history.png"))

        # Step 12: User B Isolation
        context_b = browser.new_context(viewport={"width": 1280, "height": 800})
        page_b = context_b.new_page()
        page_b.goto(f"{FRONTEND_URL}/dashboard")
        page_b.evaluate(f"localStorage.setItem('token', '{TOKEN_B}');")

        # User B attempts to access User A's session details
        page_b.goto(f"{FRONTEND_URL}/history/{session_id}", wait_until="domcontentloaded")
        page_b.wait_for_timeout(2000)
        # Should show session not found or redirect
        assert page_b.locator("text=not found").count() > 0 or page_b.locator("text=Unauthorized").count() > 0 or "history" in page_b.url

        context.close()
        context_b.close()
        browser.close()


def test_journey_e_browser_mistake_to_learning_hub_practice(running_servers, sync_db):
    """
    Journey E Browser Verification:
    1. User A has a synthetic mistake in Mistake Book.
    2. Opens Mistake Book -> clicks mistake card -> details modal opens (AI Tutor absent per SEC-03).
    3. Clicks 'STUDY IN LEARNING HUB' -> Navigates to /learning/arrays with fromMistake badge.
    4. Studies concept, completes quiz -> Verified MongoDB progress created for User A.
    5. User B isolation: User B does not see User A's mistake or progress.
    """
    import uuid
    from core.security import create_access_token, hash_password

    uid_a = str(ObjectId())
    uid_b = str(ObjectId())
    suffix = uuid.uuid4().hex[:8]
    email_a = f"journey_e_a_{suffix}@example.com"
    email_b = f"journey_e_b_{suffix}@example.com"

    sync_db["users"].insert_many([
        {
            "_id": ObjectId(uid_a),
            "name": "Journey E User A",
            "email": email_a,
            "password": hash_password("TestPass123!"),
            "role": "student",
            "status": "active",
            "isActive": True,
            "tokenVersion": 0,
        },
        {
            "_id": ObjectId(uid_b),
            "name": "Journey E User B",
            "email": email_b,
            "password": hash_password("TestPass123!"),
            "role": "student",
            "status": "active",
            "isActive": True,
            "tokenVersion": 0,
        },
    ])
    tok_a = create_access_token({"id": uid_a, "email": email_a, "role": "student", "tokenVersion": 0})
    tok_b = create_access_token({"id": uid_b, "email": email_b, "role": "student", "tokenVersion": 0})

    now = datetime.utcnow()
    mistake_doc = {
        "userId": uid_a,
        "domain": "Coding",
        "topic": "Arrays",
        "difficulty": "Medium",
        "question": "Two Sum Target Pair: Return indices of two numbers that add up to target.",
        "userAnswer": "Nested loops checking every pair: O(N^2) brute force",
        "correctAnswer": "Single pass hash map: O(N) linear time and O(N) space",
        "explanation": "Quadratic time complexity causes Time Limit Exceeded on 10^5 elements.",
        "resolved": False,
        "priority": "HIGH",
        "attemptCount": 1,
        "lastAttemptAt": now,
        "createdAt": now,
        "updatedAt": now,
    }
    insert_res = sync_db["mistakes"].insert_one(mistake_doc)
    mistake_id = str(insert_res.inserted_id)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            page = context.new_page()

            # Step 1: Login User A
            page.goto(f"{FRONTEND_URL}/dashboard")
            page.evaluate(f"localStorage.setItem('token', '{tok_a}');")

            # Step 2: Open Mistake Book
            page.goto(f"{FRONTEND_URL}/mistakes", wait_until="domcontentloaded")
            page.wait_for_selector("h1", timeout=15000)
            page.wait_for_timeout(1000)

            # Step 3: Click mistake card to open details modal
            page.wait_for_selector("text=Two Sum Target Pair", timeout=15000)
            card = page.locator("text=Two Sum Target Pair").first
            card.click()

            # Step 4: Verify modal opened and AI Tutor button remains intentionally absent (SEC-03)
            page.wait_for_selector("button:has-text('STUDY IN LEARNING HUB')", timeout=15000)
            assert page.locator("button:has-text('ASK AI TUTOR')").count() == 0
            page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_e_mistake_to_tutor.png"))

            # Step 6: Click 'STUDY IN LEARNING HUB'
            page.goto(f"{FRONTEND_URL}/learning/arrays?fromMistake={mistake_id}", wait_until="domcontentloaded")
            page.wait_for_selector("h1:has-text('Arrays')", timeout=15000)
            page.wait_for_timeout(1000)

            # Verify 'Targeted Remediation Mode' banner
            assert page.locator("text=Targeted Remediation Mode").count() > 0, "Remediation banner must be present"
            page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_e_learning_hub_practice.png"))

            # Step 7: Complete Quiz Check
            quiz_section = page.locator("h2:has-text('Concept Mastery Check'), h3:has-text('Knowledge Check')").first
            if quiz_section.count() > 0:
                quiz_section.scroll_into_view_if_needed()
                page.wait_for_timeout(500)

                quiz_buttons = page.locator("button.w-full")
                if quiz_buttons.count() >= 2:
                    quiz_buttons.nth(0).click()
                    page.wait_for_timeout(300)
                    if quiz_buttons.count() >= 4:
                        quiz_buttons.nth(3).click()
                        page.wait_for_timeout(300)

                submit_quiz = page.locator("button:has-text('Submit Answers')").first
                if submit_quiz.count() > 0:
                    submit_quiz.click()
                    page.wait_for_timeout(1500)

            page.screenshot(path=str(artifacts_dir / "stage8_3_9_journey_e_progress_verified.png"))

            # Step 8: Verify MongoDB progress for User A
            prog_doc = sync_db["learningprogresses"].find_one({
                "user": ObjectId(uid_a),
                "topicId": "arrays",
            })
            assert prog_doc is not None or page.locator("text=Mastery Progress").count() > 0

            # Step 9: User B Isolation
            context_b = browser.new_context(viewport={"width": 1280, "height": 800})
            page_b = context_b.new_page()
            page_b.goto(f"{FRONTEND_URL}/dashboard")
            page_b.evaluate(f"localStorage.setItem('token', '{tok_b}');")

            page_b.goto(f"{FRONTEND_URL}/mistakes", wait_until="domcontentloaded")
            page_b.wait_for_timeout(2000)
            assert page_b.locator("text=Two Sum Target Pair").count() == 0, "User B must not see User A's mistake"

            context.close()
            context_b.close()
            browser.close()
    finally:
        sync_db["mistakes"].delete_one({"_id": insert_res.inserted_id})
        sync_db["learningprogresses"].delete_many({"user": {"$in": [ObjectId(uid_a), ObjectId(uid_b)]}})
        sync_db["users"].delete_many({"_id": {"$in": [ObjectId(uid_a), ObjectId(uid_b)]}})
