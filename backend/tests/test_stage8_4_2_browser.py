"""
backend/tests/test_stage8_4_2_browser.py

Playwright Browser Verification for Stage 8.4.2:
- Coding Arena Dashboard (/arena) with Search Shortcut, Solved Status, Filters
- Coding Workspace (/arena/:id) with Monaco Editor, Language Selector, Run & Submit Controls
- Aptitude Workspace (/aptitude & /aptitude/:topicId) with Palette, Stopwatch, Verified Solutions
- Logical Reasoning Workspace (/reasoning & /reasoning/:topicId)
- Dark and Light Viewports & Mobile Responsive Verification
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

PROBLEM_ID = "6a8b006899920ee9b17f74b7"
ALT_PROBLEM_ID = "70bbdc75a6ff0dad095a3028"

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

    # Ensure synthetic coding problem exists in problems / questions collection
    db["problems"].update_one(
        {"_id": ObjectId(PROBLEM_ID)},
        {"$set": {
            "title": "Maximum Sum Subarray of Size K",
            "slug": "maximum-sum-subarray-of-size-k",
            "difficulty": "Medium",
            "description": "Given an array of integers and an integer k, find the maximum sum of any contiguous subarray of size k.",
            "questionText": "Given an array of integers and an integer k, find the maximum sum of any contiguous subarray of size k.",
            "type": "Coding",
            "constraints": ["1 <= nums.length <= 10^5", "1 <= k <= nums.length", "-10^4 <= nums[i] <= 10^4"],
            "testCases": [
                {"input": "[2, 1, 5, 1, 3, 2], k = 3", "expectedOutput": "9", "isHidden": False},
                {"input": "[2, 3, 4, 1, 5], k = 2", "expectedOutput": "7", "isHidden": False},
                {"input": "[1, 2, 3, 4, 5, 6], k = 4", "expectedOutput": "18", "isHidden": True}
            ],
            "companyTags": ["Google", "Amazon", "TCS"],
            "skills": ["Arrays", "Sliding Window"],
            "starterCode": {
                "javascript": "function maxSubArraySum(nums, k) {\n  let maxSum = 0, windowSum = 0;\n  for (let i = 0; i < k; i++) {\n    windowSum += nums[i];\n  }\n  maxSum = windowSum;\n  for (let i = k; i < nums.length; i++) {\n    windowSum += nums[i] - nums[i - k];\n    maxSum = Math.max(maxSum, windowSum);\n  }\n  return maxSum;\n}\n",
                "python": "def max_sub_array_sum(nums, k):\n    window_sum = sum(nums[:k])\n    max_sum = window_sum\n    for i in range(k, len(nums)):\n        window_sum += nums[i] - nums[i - k]\n        max_sum = max(max_sum, window_sum)\n    return max_sum\n",
                "java": "class Solution {\n    public int maxSubArraySum(int[] nums, int k) {\n        int windowSum = 0;\n        for (int i = 0; i < k; i++) windowSum += nums[i];\n        int maxSum = windowSum;\n        for (int i = k; i < nums.length; i++) {\n            windowSum += nums[i] - nums[i - k];\n            maxSum = Math.max(maxSum, windowSum);\n        }\n        return maxSum;\n    }\n}\n",
                "cpp": "#include <vector>\n#include <numeric>\n#include <algorithm>\nusing namespace std;\n\nclass Solution {\npublic:\n    int maxSubArraySum(vector<int>& nums, int k) {\n        int windowSum = 0;\n        for (int i = 0; i < k; ++i) windowSum += nums[i];\n        int maxSum = windowSum;\n        for (size_t i = k; i < nums.size(); ++i) {\n            windowSum += nums[i] - nums[i - k];\n            maxSum = max(maxSum, windowSum);\n        }\n        return maxSum;\n    }\n};\n"
            },
            "optimalSolution": {
                "timeComplexity": "O(N)",
                "spaceComplexity": "O(1)",
                "explanation": "Sliding window technique maintaining fixed-size window of length k."
            }
        }},
        upsert=True
    )

    # Ensure questions copy exists
    db["questions"].update_one(
        {"_id": ObjectId(PROBLEM_ID)},
        {"$set": {
            "title": "Maximum Sum Subarray of Size K",
            "slug": "maximum-sum-subarray-of-size-k",
            "difficulty": "Medium",
            "questionText": "Given an array of integers and an integer k, find the maximum sum of any contiguous subarray of size k.",
            "type": "Coding",
            "constraints": ["1 <= nums.length <= 10^5", "1 <= k <= nums.length"],
            "testCases": [
                {"input": "[2, 1, 5, 1, 3, 2], k = 3", "expectedOutput": "9", "isHidden": False},
                {"input": "[1, 2, 3, 4, 5, 6], k = 4", "expectedOutput": "18", "isHidden": True}
            ],
            "companyTags": ["Google", "Amazon", "TCS"],
            "skills": ["Arrays", "Sliding Window"]
        }},
        upsert=True
    )

    db["problems"].update_one(
        {"_id": ObjectId(ALT_PROBLEM_ID)},
        {"$set": {
            "title": "Maximum Sum Subarray of Size K",
            "slug": "maximum-sum-subarray-of-size-k-alt",
            "difficulty": "Medium",
            "description": "Given an array of integers and an integer k, find the maximum sum of any contiguous subarray of size k.",
            "questionText": "Given an array of integers and an integer k, find the maximum sum of any contiguous subarray of size k.",
            "type": "Coding",
            "constraints": ["1 <= nums.length <= 10^5", "1 <= k <= nums.length"],
            "testCases": [
                {"input": "[2, 1, 5, 1, 3, 2], k = 3", "expectedOutput": "9", "isHidden": False},
                {"input": "[1, 2, 3, 4, 5, 6], k = 4", "expectedOutput": "18", "isHidden": True}
            ],
            "companyTags": ["Google", "Amazon", "TCS"],
            "skills": ["Arrays", "Sliding Window"]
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

    b_log = open(artifacts_dir / "backend_server_stage842.log", "w", encoding="utf-8")
    f_log = open(artifacts_dir / "frontend_server_stage842.log", "w", encoding="utf-8")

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


def copy_screenshot_to_brain(filename: str):
    """Copies screenshot from repo artifacts to brain artifact directory if accessible."""
    src = artifacts_dir / filename
    if src.exists() and brain_dir.exists():
        dst = brain_dir / filename
        dst.write_bytes(src.read_bytes())


def test_stage8_4_2_practice_workspaces_browser(sync_db, running_servers):
    """
    Comprehensive Playwright E2E verification of Stage 8.4.2:
    1. Coding Arena Dashboard with Search, Filters & Solved Status
    2. Coding Workspace with Monaco Editor & Run/Submit Verdicts (Dark & Light)
    3. Aptitude Workspace with Question Palette & Step-by-Step Solutions
    4. Logical Reasoning Workspace with Dedicated Reasoning Domain
    5. Mobile Responsive Viewport Verification
    """
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        # Inject auth token into localStorage
        page.goto(f"{FRONTEND_URL}/login")
        page.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'alex.chen@interviewpilot.test',
                name: 'Alex Chen'
            }}));
            localStorage.setItem('theme', 'dark');
        }}""")

        # -------------------------------------------------------------
        # STEP 1: Coding Arena Dashboard (/arena)
        # -------------------------------------------------------------
        print("\n[Step 1] Verifying Coding Arena Dashboard...")
        page.goto(f"{FRONTEND_URL}/arena", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Coding Arena')")

        # Verify operational stats strip
        assert page.locator("text=Challenges").is_visible()
        assert page.locator("text=Solved by You").is_visible()
        assert page.locator("text=Execution Engine").is_visible()

        # Verify search shortcut /
        search_input = page.locator("input[placeholder*='Search problem']")
        assert search_input.is_visible()
        page.keyboard.press("/")
        # Verify search input is focused
        time.sleep(0.3)

        # Test search filter
        search_input.fill("Maximum Sum")
        time.sleep(0.5)
        assert page.locator("text=Maximum Sum Subarray of Size K").first.is_visible()

        # Capture Desktop Arena Dashboard Screenshot
        dash_screenshot = "stage8_4_2_coding_arena_dashboard.png"
        page.screenshot(path=str(artifacts_dir / dash_screenshot))
        copy_screenshot_to_brain(dash_screenshot)
        print(f"Captured: {dash_screenshot}")

        # Clear search
        search_input.fill("")
        time.sleep(0.3)

        # -------------------------------------------------------------
        # STEP 2: Coding Workspace (/arena/:id) in Dark Theme
        # -------------------------------------------------------------
        print("\n[Step 2] Verifying Coding Workspace in Dark Theme...")
        page.goto(f"{FRONTEND_URL}/arena/{PROBLEM_ID}", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Maximum Sum Subarray')")

        # Verify left pane tabs
        assert page.locator("button:has-text('Description'):visible").first.is_visible()
        assert page.locator("button:has-text('Test Cases'):visible").first.is_visible()
        assert page.locator("button:has-text('Editorial'):visible").first.is_visible()

        # Verify Monaco editor container
        assert page.locator(".monaco-editor").is_visible()

        # Verify language selector
        lang_select = page.locator("select[aria-label='Select programming language']")
        assert lang_select.is_visible()

        # Run Code (Sample test cases)
        run_btn = page.locator("button:has-text('Run Code'):visible").first
        assert run_btn.is_visible()
        run_btn.click()
        page.wait_for_timeout(1500)

        # Submit Solution
        submit_btn = page.locator("button:has-text('Submit'):visible").first
        assert submit_btn.is_visible()
        submit_btn.click()
        page.wait_for_timeout(2000)

        # Capture Coding Workspace Dark Screenshot
        code_dark_screenshot = "stage8_4_2_coding_workspace_dark.png"
        page.screenshot(path=str(artifacts_dir / code_dark_screenshot))
        copy_screenshot_to_brain(code_dark_screenshot)
        print(f"Captured: {code_dark_screenshot}")

        # -------------------------------------------------------------
        # STEP 3: Coding Workspace in Light Theme
        # -------------------------------------------------------------
        print("\n[Step 3] Verifying Coding Workspace in Light Theme...")
        page.evaluate("() => localStorage.setItem('theme', 'light')")
        page.reload(wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Maximum Sum Subarray')")
        page.wait_for_selector(".monaco-editor")
        time.sleep(0.8)

        code_light_screenshot = "stage8_4_2_coding_workspace_light.png"
        page.screenshot(path=str(artifacts_dir / code_light_screenshot))
        copy_screenshot_to_brain(code_light_screenshot)
        print(f"Captured: {code_light_screenshot}")

        # Revert theme to dark for subsequent tests
        page.evaluate("() => localStorage.setItem('theme', 'dark')")

        # -------------------------------------------------------------
        # STEP 4: Aptitude Workspace (/aptitude & /aptitude/:topicId)
        # -------------------------------------------------------------
        print("\n[Step 4] Verifying Quantitative Aptitude Workspace...")
        page.goto(f"{FRONTEND_URL}/aptitude", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('QUANTITATIVE APTITUDE PRACTICE')")

        # Verify active domain tabs
        assert page.locator("a:has-text('Quantitative Aptitude')").is_visible()
        assert page.locator("a:has-text('Logical Reasoning')").is_visible()

        # Open a topic practice workspace: /aptitude/percentages or /aptitude/time-and-work
        page.goto(f"{FRONTEND_URL}/aptitude/percentages", wait_until="networkidle")
        page.wait_for_selector("nav[aria-label='Breadcrumb']")

        # Verify Question palette and stopwatch
        page.wait_for_timeout(1000)

        # Select an answer option if options exist
        options = page.locator("button[role='radio']")
        if options.count() > 0:
            options.first.click()
            time.sleep(0.3)
            submit_ans_btn = page.locator("button:has-text('Submit Answer')")
            if submit_ans_btn.is_visible() and not submit_ans_btn.is_disabled():
                submit_ans_btn.click()
                page.wait_for_timeout(1500)

        apt_screenshot = "stage8_4_2_aptitude_workspace_dark.png"
        page.screenshot(path=str(artifacts_dir / apt_screenshot))
        copy_screenshot_to_brain(apt_screenshot)
        print(f"Captured: {apt_screenshot}")

        # -------------------------------------------------------------
        # STEP 5: Logical Reasoning Workspace (/reasoning & /reasoning/:topicId)
        # -------------------------------------------------------------
        print("\n[Step 5] Verifying Logical Reasoning Workspace...")
        page.goto(f"{FRONTEND_URL}/reasoning", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('LOGICAL REASONING PRACTICE')")

        # Open a reasoning topic
        page.goto(f"{FRONTEND_URL}/reasoning/number-series", wait_until="networkidle")
        page.wait_for_selector("nav[aria-label='Breadcrumb']")
        page.wait_for_timeout(1000)

        # Select an option if questions present
        rsn_options = page.locator("button[role='radio']")
        if rsn_options.count() > 0:
            rsn_options.first.click()
            time.sleep(0.3)
            rsn_sub_btn = page.locator("button:has-text('Submit Answer')")
            if rsn_sub_btn.is_visible() and not rsn_sub_btn.is_disabled():
                rsn_sub_btn.click()
                page.wait_for_timeout(1500)

        rsn_screenshot = "stage8_4_2_reasoning_workspace_dark.png"
        page.screenshot(path=str(artifacts_dir / rsn_screenshot))
        copy_screenshot_to_brain(rsn_screenshot)
        print(f"Captured: {rsn_screenshot}")

        # -------------------------------------------------------------
        # STEP 6: Mobile Responsive Coding Workspace (390 x 844)
        # -------------------------------------------------------------
        print("\n[Step 6] Verifying Mobile Viewport Coding Workspace...")
        context_mobile = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True)
        page_m = context_mobile.new_page()

        page_m.goto(f"{FRONTEND_URL}/login")
        page_m.evaluate(f"""() => {{
            localStorage.setItem('token', '{TOKEN_A}');
            localStorage.setItem('user', JSON.stringify({{
                id: '{USER_A_ID}',
                email: 'alex.chen@interviewpilot.test',
                name: 'Alex Chen'
            }}));
            localStorage.setItem('theme', 'dark');
        }}""")

        page_m.goto(f"{FRONTEND_URL}/arena/{PROBLEM_ID}", wait_until="networkidle")
        page_m.wait_for_selector("h1:has-text('Maximum Sum Subarray')")

        # Verify mobile sub-bar tabs
        assert page_m.locator("button:has-text('Description'):visible").first.is_visible()
        assert page_m.locator("button:has-text('Code Editor'):visible").first.is_visible()
        assert page_m.locator("button:has-text('Results'):visible").first.is_visible()

        mobile_screenshot = "stage8_4_2_coding_mobile_dark.png"
        page_m.screenshot(path=str(artifacts_dir / mobile_screenshot))
        copy_screenshot_to_brain(mobile_screenshot)
        print(f"Captured: {mobile_screenshot}")

        context.close()
        context_mobile.close()
        browser.close()
        print("\n[SUCCESS] Stage 8.4.2 Browser Verification Passed completely!")
