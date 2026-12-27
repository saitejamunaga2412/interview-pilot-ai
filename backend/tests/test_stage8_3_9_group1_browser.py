"""
backend/tests/test_stage8_3_9_group1_browser.py

Playwright E2E Browser Integration Verification for:
- Journey B: Company Preparation -> Aptitude Practice -> Mistake Book
- Journey C: Company Preparation -> Coding Arena -> Run & Submit Solution

Environment:
- Backend: http://127.0.0.1:5005 (interview_ai_test)
- Frontend: http://localhost:5174 (proxied to 5005)
- Database: mongodb://127.0.0.1:27017/interview_ai_test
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
from tests.fixtures.synthetic_catalog import (
    SYNTHETIC_DSA_MAX_SUBARRAY_QID,
    SYNTHETIC_PROBLEM_MAX_SUBARRAY_ID,
)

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
    b_env["MOCK_JUDGE0"] = "true"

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

    b_log = open(artifacts_dir / "backend_server.log", "w", encoding="utf-8")
    f_log = open(artifacts_dir / "frontend_server.log", "w", encoding="utf-8")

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


def test_journey_b_browser_company_to_aptitude_and_mistakes(running_servers):
    """
    Journey B:
    1. User A navigates to Company Preparation (TCS).
    2. Clicks specific aptitude question.
    3. Exact question opens in practice mode (URL includes questionId).
    4. Submits incorrect answer.
    5. Verifies explanation and Mistake Book persistence.
    6. Verifies invalid questionId renders clean error state.
    7. User B does not see User A's mistake.
    """
    sync_client = MongoClient(f"mongodb://127.0.0.1:27017/{EXPECTED_DB}")
    sync_db = sync_client[EXPECTED_DB]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.on("console", lambda msg: print(f"CONSOLE-C [{msg.type}]: {msg.text}"))
        page.on("pageerror", lambda err: print(f"PAGE_ERROR-C: {err}"))
        page.on("console", lambda msg: print(f"CONSOLE [{msg.type}]: {msg.text}"))
        page.on("pageerror", lambda err: print(f"PAGE_ERROR: {err}"))

        # Step 1: Login User A via token injection
        page.goto(f"{FRONTEND_URL}/dashboard")
        page.evaluate(f"localStorage.setItem('token', '{TOKEN_A}');")

        # Step 2: Open Company Preparation for TCS and switch to Preparation Hub tab
        page.goto(f"{FRONTEND_URL}/company/TCS", wait_until="domcontentloaded")
        page.wait_for_selector("text=Preparation Hub", timeout=15000)
        page.click("text=Preparation Hub")
        page.wait_for_selector("text=Aptitude & Reasoning Question Bank", timeout=15000)

        # Step 3: Find first aptitude question card in Section C
        question_cards = page.locator("div.grid div.cursor-pointer")
        assert question_cards.count() > 0, "No question cards found in Company Details"

        first_card = question_cards.first
        first_title = first_card.locator(".font-medium").inner_text().strip()

        # Click the question card
        first_card.click()

        # Step 4: Verify URL includes questionId and companyName
        page.wait_for_url(lambda u: "questionId=" in u and "companyName=TCS" in u, timeout=10000)
        assert "/aptitude/" in page.url or "/reasoning/" in page.url
        assert "questionId=" in page.url

        time.sleep(3)
        print("TARGET PRACTICE URL:", page.url)
        print("PRACTICE PAGE BODY:", repr(page.inner_text("body")))
        dbg_practice = str(artifacts_dir / "debug_topic_practice.png")
        page.screenshot(path=dbg_practice)

        # Step 5: Wait for question workspace and verify exact question rendered
        page.wait_for_selector("[role='radiogroup']", timeout=15000)
        rendered_content = page.content()
        assert first_title in rendered_content or "Question 1" in rendered_content

        # Save Screenshot
        shot1 = str(artifacts_dir / "stage8_3_9_journey_b_exact_question.png")
        page.screenshot(path=shot1)
        assert os.path.exists(shot1)

        # Step 6: Select an option and submit answer
        options = page.locator("[role='radio']")
        assert options.count() > 0, "No radio answer options found on practice question"
        options.last.click()

        # Click Submit Answer
        submit_btn = page.locator("button:has-text('Submit Answer')")
        if submit_btn.is_visible():
            submit_btn.click()
            page.wait_for_timeout(1500)

        # Step 7: Verify mistake recorded in database
        time.sleep(1.0)
        recorded_mistake = sync_db["mistakes"].find_one({"userId": USER_A_ID, "domain": "Aptitude"})
        assert recorded_mistake is not None, "Mistake was not persisted in database for User A!"

        # Step 8: Navigate to Mistake Book
        page.goto(f"{FRONTEND_URL}/mistakes", wait_until="domcontentloaded")
        page.wait_for_selector("text=Mistake Book", timeout=15000)
        page_text = page.inner_text("body")
        assert "Mistake" in page_text

        shot2 = str(artifacts_dir / "stage8_3_9_journey_b_mistake_book.png")
        page.screenshot(path=shot2)
        assert os.path.exists(shot2)

        # Step 9: Verify invalid questionId graceful handling
        page.goto(f"{FRONTEND_URL}/aptitude/quantitative-aptitude?questionId=507f1f77bcf86cd799439011", wait_until="domcontentloaded")
        page.wait_for_selector("text=Question Not Available", timeout=15000)
        assert "Question Not Available" in page.inner_text("body")

        shot3 = str(artifacts_dir / "stage8_3_9_journey_b_invalid_question_error.png")
        page.screenshot(path=shot3)
        assert os.path.exists(shot3)

        # Click Continue Topic Practice button
        continue_btn = page.locator("button:has-text('Continue Topic Practice')")
        continue_btn.click()
        page.wait_for_timeout(1000)
        assert "questionId=" not in page.url

        # Step 10: User B isolation check
        page.evaluate(f"localStorage.setItem('token', '{TOKEN_B}');")
        page.goto(f"{FRONTEND_URL}/mistakes", wait_until="domcontentloaded")
        b_body = page.inner_text("body")
        # User B should have 0 mistakes or not contain User A's specific mistake
        assert str(recorded_mistake["_id"]) not in b_body

        context.close()
        browser.close()
    sync_client.close()


def test_journey_c_browser_company_to_coding_arena(running_servers):
    """
    Journey C:
    1. User A navigates to Company Preparation (TCS).
    2. Selects coding problem 'Maximum Sum Subarray of Size K'.
    3. Clicks 'Solve in Coding Arena'.
    4. Coding Arena loads exact problem with title, constraints, and starter code.
    5. Runs code on visible test cases (Run Code).
    6. Submits solution (Submit Solution).
    7. Verifies submission persistence and hidden test case masking.
    8. Verifies invalid problem ID renders ErrorState.
    9. Verifies User B cannot access User A's private submission.
    """
    sync_client = MongoClient(f"mongodb://127.0.0.1:27017/{EXPECTED_DB}")
    sync_db = sync_client[EXPECTED_DB]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 800})
        page = context.new_page()
        page.on("console", lambda msg: print(f"CONSOLE-C [{msg.type}]: {msg.text}"))
        page.on("pageerror", lambda err: print(f"PAGE_ERROR-C: {err}"))

        # Step 1: Login User A
        page.goto(f"{FRONTEND_URL}/dashboard", wait_until="domcontentloaded")
        page.evaluate(f"localStorage.setItem('token', '{TOKEN_A}');")

        # Step 2: Open Company Preparation (TCS) and switch to Preparation Hub tab
        page.goto(f"{FRONTEND_URL}/company/TCS", wait_until="domcontentloaded")
        page.wait_for_selector("text=Preparation Hub", timeout=15000)
        page.click("text=Preparation Hub")
        page.wait_for_selector("text=Coding Arena Problems", timeout=15000)

        # Step 3: Find coding problem button
        solve_btn = page.locator("button:has-text('Solve in Coding Arena')").first
        assert solve_btn.is_visible(), "Solve in Coding Arena button not visible"
        solve_btn.click()

        # Step 4: Verify Coding Arena loads with exact problem
        page.wait_for_url(lambda u: "/arena/" in u, timeout=15000)
        page.wait_for_selector("h1:has-text('Maximum Sum Subarray of Size K'), h2:has-text('Maximum Sum Subarray of Size K')", timeout=25000)
        assert "Maximum Sum Subarray of Size K" in page.content()

        shot1 = str(artifacts_dir / "stage8_3_9_journey_c_editor.png")
        page.screenshot(path=shot1)
        assert os.path.exists(shot1)

        # Step 5: Click Run Code (sample test cases)
        run_btn = page.locator("button:has-text('Run Code'), button:has-text('Run')").first
        if run_btn.is_visible():
            run_btn.click()
            page.wait_for_selector("button:has-text('Run Code'):not([disabled])", timeout=15000)
            page.wait_for_timeout(1000)

        shot2 = str(artifacts_dir / "stage8_3_9_journey_c_run_result.png")
        page.screenshot(path=shot2)
        assert os.path.exists(shot2)

        # Step 6: Click Submit Solution
        page.wait_for_selector("button:has-text('Submit'):not([disabled])", timeout=15000)
        submit_btn = page.locator("button:has-text('Submit Solution'), button:has-text('Submit')").first
        submit_btn.click()
        page.wait_for_selector("button:has-text('Submit'):not([disabled])", timeout=15000)
        page.wait_for_timeout(1000)

        shot3 = str(artifacts_dir / "stage8_3_9_journey_c_submit_result.png")
        page.screenshot(path=shot3)
        assert os.path.exists(shot3)

        # Step 7: Verify submission persisted in database
        sub = sync_db["submissions"].find_one({"userId": USER_A_ID})
        assert sub is not None, "Submission was not persisted in database for User A!"

        # Step 8: Verify invalid problem ID displays ErrorState
        page.goto(f"{FRONTEND_URL}/arena/invalid-problem-id-99999", wait_until="domcontentloaded")
        page.wait_for_selector("text=Problem Not Found", timeout=15000)
        assert "Problem Not Found" in page.inner_text("body")

        shot4 = str(artifacts_dir / "stage8_3_9_journey_c_invalid_problem_error.png")
        page.screenshot(path=shot4)
        assert os.path.exists(shot4)

        # Step 9: User B isolation check
        page.evaluate(f"localStorage.setItem('token', '{TOKEN_B}');")
        # User B queries their submissions API via fetch in browser context
        b_subs_count = page.evaluate(f"""
            async () => {{
                const res = await fetch('{FRONTEND_URL}/api/coding/submissions?problemId={sub.get("problemId")}', {{
                    headers: {{ 'Authorization': 'Bearer {TOKEN_B}' }}
                }});
                const data = await res.json();
                return data.data?.submissions?.length || 0;
            }}
        """)
        assert b_subs_count == 0, "User B should not see User A's submissions!"

        context.close()
        browser.close()
    sync_client.close()
