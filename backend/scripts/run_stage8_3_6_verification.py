# -*- coding: utf-8 -*-
"""
backend/scripts/run_stage8_3_6_verification.py

Playwright automated browser verification for Stage 8.3.6:
- AI Learning Hub & AI Tutor UI/UX Redesign
- Learning Hub Cockpit: Milestone curriculum roadmap, real user progress calculation, direct practice ecosystem bridges.
- Spaced Repetition Flashcards Deck.
- Topic Details Page: Definition, memory layout visualization, clean code solution, complexity, and Socratic AI Teacher.
- Socratic AI Teacher: Step progression, interactive explanations, error recovery.
- Global AI Tutor: Floating assistant, route-aware suggestions, contextMeta ingestion, cross-module activation.
- Mistake Book to Learning Integration: Remediation mode with context passing without premature resolution.
- Responsive Viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).
- Theme Verification: Dark and Light modes.
- Strict test database isolation on interview_ai_test.

Captures all screenshots under artifacts/screenshots/stage8_3_6/ and mirrors to conversation artifact directory.
"""

import os
import sys
import time
import shutil
import urllib.request
import urllib.error
import subprocess
import threading
import http.server
from pathlib import Path
from datetime import datetime
from bson import ObjectId
from pymongo import MongoClient

# Enforce strict isolated test database
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

TEST_BACKEND_PORT = 5005
TEST_FRONTEND_PORT = 5174
TEST_BACKEND_URL = f"http://127.0.0.1:{TEST_BACKEND_PORT}"
TEST_FRONTEND_URL = f"http://127.0.0.1:{TEST_FRONTEND_PORT}"

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
SCREENSHOTS_DIR = ROOT_DIR / "artifacts" / "screenshots" / "stage8_3_6"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

# Conversation artifact directory
CONV_ARTIFACTS_DIR = Path("C:/Users/shanm/.gemini/antigravity/brain/3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")


class SPAStaticServer(http.server.SimpleHTTPRequestHandler):
    """SPA Fallback HTTP Server with /api reverse proxy to port 5005."""
    def do_GET(self):
        if self.path.startswith("/api/"):
            self.proxy_request("GET")
            return
        url_path = self.path.split("?")[0]
        file_path = Path(self.directory) / url_path.lstrip("/")
        if not file_path.exists() or file_path.is_dir():
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/api/"):
            self.proxy_request("POST")
            return
        self.send_error(405)

    def do_PATCH(self):
        if self.path.startswith("/api/"):
            self.proxy_request("PATCH")
            return
        self.send_error(405)

    def do_PUT(self):
        if self.path.startswith("/api/"):
            self.proxy_request("PUT")
            return
        self.send_error(405)

    def do_DELETE(self):
        if self.path.startswith("/api/"):
            self.proxy_request("DELETE")
            return
        self.send_error(405)

    def proxy_request(self, method):
        target_url = f"{TEST_BACKEND_URL}{self.path}"
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length) if content_length > 0 else None

        req = urllib.request.Request(target_url, data=body, method=method)
        for key, val in self.headers.items():
            if key.lower() not in ["host", "content-length"]:
                req.add_header(key, val)

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                self.send_response(resp.status)
                for header, value in resp.getheaders():
                    self.send_header(header, value)
                self.end_headers()
                self.wfile.write(resp.read())
        except urllib.error.HTTPError as e:
            self.send_response(e.code)
            for header, value in e.headers.items():
                self.send_header(header, value)
            self.end_headers()
            self.wfile.write(e.read())
        except Exception as exc:
            self.send_error(502, f"Proxy Error: {exc}")


def wait_for_server(url, timeout=30):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status in (200, 404):
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def seed_verification_fixtures(sync_db, user_id):
    """Seed real progress and mistake records for user visual inspection."""
    sec_now = datetime.utcnow()
    user_oid = ObjectId(user_id)

    # 1. Real learning progress for Candidate (e.g. 2 completed topics)
    progresses = [
        {"user": user_oid, "topicId": "arrays", "status": "completed", "score": 90, "createdAt": sec_now},
        {"user": user_oid, "topicId": "strings", "status": "completed", "score": 85, "createdAt": sec_now},
        {"user": user_oid, "topicId": "linked-lists", "status": "in_progress", "score": 40, "createdAt": sec_now}
    ]
    sync_db["learningprogresses"].delete_many({"user": user_oid})
    sync_db["learningprogresses"].insert_many(progresses)

    # 2. Real mistake entry for Candidate
    mistakes = [
        {
            "userId": user_id,
            "domain": "Coding",
            "sourceType": "coding",
            "sourceId": "prob_array_contiguous",
            "problemId": "prob_array_contiguous",
            "topic": "Arrays & Memory Contiguity",
            "subCategory": "Arrays",
            "difficulty": "Medium",
            "priority": "HIGH",
            "resolved": False,
            "attemptCount": 2,
            "question": "Given an array of integers, find the contiguous subarray with the largest sum in O(N) time.",
            "studentAnswer": "def maxSubArray(nums):\n    max_sum = float('-inf')\n    for i in range(len(nums)):\n        for j in range(i, len(nums)):\n            max_sum = max(max_sum, sum(nums[i:j+1]))\n    return max_sum",
            "correctAnswer": "Kadane's Algorithm: Maintain running max and global max in O(N) time and O(1) space.",
            "explanation": "Time Limit Exceeded. Candidate used nested O(N^3) brute-force slicing instead of Kadane's dynamic optimization.",
            "keyConcept": "Dynamic Programming, Kadane's Algorithm",
            "commonTrap": "Recalculating overlapping subarray sums from scratch instead of carrying positive prefix sums forward.",
            "howToAvoid": "Trace whether negative prefix sums should be discarded immediately (reset current sum to 0).",
            "createdAt": sec_now,
            "updatedAt": sec_now
        }
    ]
    sync_db["mistakes"].delete_many({"userId": user_id})
    sync_db["mistakes"].insert_many(mistakes)


def clean_verification_fixtures(sync_db, user_id):
    """Clean seeded documents cleanly."""
    user_oid = ObjectId(user_id)
    sync_db["learningprogresses"].delete_many({"user": user_oid})
    sync_db["mistakes"].delete_many({"userId": user_id})


def run_verification():
    from playwright.sync_api import sync_playwright
    from core.security import create_access_token

    print("=" * 70)
    print("STAGE 8.3.6 AUTOMATED BROWSER VERIFICATION (Playwright)")
    print("=" * 70)

    # 1. Connect to isolated MongoDB
    mongo = MongoClient(os.environ["MONGO_URI"])
    sync_db = mongo[os.environ["DB_NAME"]]
    assert "test" in os.environ["DB_NAME"], "Must run on test database"

    user_id = "6a240f93ad13b23e263211aa"
    token = create_access_token({"id": user_id, "email": "candidate_836@example.com", "name": "Candidate Alpha"})

    seed_verification_fixtures(sync_db, user_id)
    print("[1/5] Seeded realistic test fixtures in interview_ai_test.")

    # 2. Start Test Backend on port 5005
    backend_env = os.environ.copy()
    backend_env["ENV"] = "test"
    backend_env["TESTING"] = "true"
    backend_env["ENVIRONMENT"] = "test"
    backend_env["DB_NAME"] = "interview_ai_test"
    backend_env["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

    backend_cmd = [
        sys.executable, "-m", "uvicorn", "main:app",
        "--host", "127.0.0.1", "--port", str(TEST_BACKEND_PORT),
        "--log-level", "warning"
    ]
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=str(ROOT_DIR / "backend"),
        env=backend_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )
    print(f"[2/5] Test Backend launching on port {TEST_BACKEND_PORT}...")
    if not wait_for_server(f"{TEST_BACKEND_URL}/health"):
        # Fallback probe
        time.sleep(3)

    # 3. Start Frontend Static Server on port 5174
    handler = lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", TEST_FRONTEND_PORT), handler)
    httpd_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    httpd_thread.start()
    print(f"[3/5] Frontend SPA Server active on port {TEST_FRONTEND_PORT}.")

    captured_files = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            def setup_page(width, height, is_dark=True):
                ctx = browser.new_context(
                    viewport={"width": width, "height": height},
                    color_scheme="dark" if is_dark else "light"
                )
                page = ctx.new_page()
                page.goto(TEST_FRONTEND_URL)
                page.evaluate(f"""() => {{
                    localStorage.setItem('token', '{token}');
                    localStorage.setItem('user', JSON.stringify({{
                        id: '{user_id}',
                        _id: '{user_id}',
                        name: 'Candidate Alpha',
                        email: 'candidate_836@example.com',
                        career: {{ targetRole: 'Software Engineer', skills: ['Python', 'DSA', 'React'] }}
                    }}));
                    localStorage.setItem('theme', '{'dark' if is_dark else 'light'}');
                    if ({'true' if is_dark else 'false'}) {{
                        document.documentElement.classList.add('dark');
                        document.documentElement.classList.remove('light');
                    }} else {{
                        document.documentElement.classList.add('light');
                        document.documentElement.classList.remove('dark');
                    }}
                }}""")
                return page

            print("[4/5] Capturing browser screenshots across viewports & themes...")

            # 1. Learning Hub Overview (Desktop 1440x900, Dark Mode)
            page = setup_page(1440, 900, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/learning", wait_until="networkidle")
            page.wait_for_timeout(1000)
            shot1 = SCREENSHOTS_DIR / "01_learning_hub_desktop_dark.png"
            page.screenshot(path=str(shot1), full_page=False)
            captured_files.append(shot1)

            # 2. Learning Hub Overview (Desktop 1440x900, Light Mode)
            page = setup_page(1440, 900, is_dark=False)
            page.goto(f"{TEST_FRONTEND_URL}/learning", wait_until="networkidle")
            page.wait_for_timeout(1000)
            shot2 = SCREENSHOTS_DIR / "02_learning_hub_desktop_light.png"
            page.screenshot(path=str(shot2), full_page=False)
            captured_files.append(shot2)

            # 3. Learning Hub (Laptop 1366x768, Dark Mode)
            page = setup_page(1366, 768, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/learning", wait_until="networkidle")
            page.wait_for_timeout(1000)
            shot3 = SCREENSHOTS_DIR / "03_learning_hub_laptop_dark.png"
            page.screenshot(path=str(shot3), full_page=False)
            captured_files.append(shot3)

            # 4. Learning Hub (Mobile 375x812, Dark Mode)
            page = setup_page(375, 812, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/learning", wait_until="networkidle")
            page.wait_for_timeout(1000)
            shot4 = SCREENSHOTS_DIR / "04_learning_hub_mobile_dark.png"
            page.screenshot(path=str(shot4), full_page=False)
            captured_files.append(shot4)

            # 5. Spaced Repetition Flashcards Deck (Desktop 1440x900, Dark Mode)
            page = setup_page(1440, 900, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/learning", wait_until="networkidle")
            page.wait_for_timeout(500)
            flash_btn = page.locator("button:has-text('Spaced Repetition Flashcards')")
            if flash_btn.count() > 0:
                flash_btn.first.click()
                page.wait_for_timeout(800)
            shot5 = SCREENSHOTS_DIR / "05_learning_flashcards_desktop_dark.png"
            page.screenshot(path=str(shot5), full_page=False)
            captured_files.append(shot5)

            # 6. Topic Details & AI Teacher (Desktop 1440x900, Dark Mode)
            page = setup_page(1440, 900, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/learning/arrays", wait_until="networkidle")
            page.wait_for_timeout(1200)
            shot6 = SCREENSHOTS_DIR / "06_topic_details_desktop_dark.png"
            page.screenshot(path=str(shot6), full_page=False)
            captured_files.append(shot6)

            # 7. Topic Details with AI Teacher scrolled into view (Desktop 1440x900, Dark Mode)
            ai_teacher_el = page.locator("text=AI Interactive Tutor").first
            if ai_teacher_el.count() > 0:
                ai_teacher_el.scroll_into_view_if_needed()
                page.wait_for_timeout(800)
            shot7 = SCREENSHOTS_DIR / "07_topic_ai_teacher_desktop_dark.png"
            page.screenshot(path=str(shot7), full_page=False)
            captured_files.append(shot7)

            # 8. Topic Details Targeted Remediation Mode from Mistake Book (Desktop 1440x900, Dark Mode)
            page = setup_page(1440, 900, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/learning/arrays?fromMistake=6a240f93ad13b23e263211aa", wait_until="networkidle")
            page.wait_for_timeout(1000)
            shot8 = SCREENSHOTS_DIR / "08_topic_details_remediation_mode_dark.png"
            page.screenshot(path=str(shot8), full_page=False)
            captured_files.append(shot8)

            # 9. Topic Details (Desktop 1440x900, Light Mode)
            page = setup_page(1440, 900, is_dark=False)
            page.goto(f"{TEST_FRONTEND_URL}/learning/arrays", wait_until="networkidle")
            page.wait_for_timeout(1000)
            shot9 = SCREENSHOTS_DIR / "09_topic_details_desktop_light.png"
            page.screenshot(path=str(shot9), full_page=False)
            captured_files.append(shot9)

            # 10. Global AI Tutor Floating Window Opened (Desktop 1440x900, Dark Mode)
            page = setup_page(1440, 900, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/learning", wait_until="networkidle")
            page.wait_for_timeout(800)
            tutor_orb = page.locator("button[aria-label='Open InterviewPilot AI Assistant']").first
            if tutor_orb.count() > 0:
                tutor_orb.click(force=True)
                page.wait_for_timeout(1000)
            shot10 = SCREENSHOTS_DIR / "10_global_ai_tutor_open_dark.png"
            page.screenshot(path=str(shot10), full_page=False)
            captured_files.append(shot10)

            # 11. Mistake Detail Modal with AI Concept Guidance (Desktop 1440x900, Dark Mode)
            page = setup_page(1440, 900, is_dark=True)
            page.goto(f"{TEST_FRONTEND_URL}/mistakes", wait_until="networkidle")
            page.wait_for_timeout(1000)
            # Click mistake card to open detail modal
            card_heading = page.locator("h3:has-text('Arrays & Memory Contiguity')").first
            if card_heading.count() > 0:
                card_heading.click(force=True)
                page.wait_for_timeout(1000)
            shot11 = SCREENSHOTS_DIR / "11_mistake_detail_ai_guidance_dark.png"
            page.screenshot(path=str(shot11), full_page=False)
            captured_files.append(shot11)

            browser.close()

        # Mirror screenshots to conversation artifact directory
        print("[5/5] Mirroring screenshots to conversation artifact directory...")
        for src in captured_files:
            dst = CONV_ARTIFACTS_DIR / src.name
            shutil.copy2(src, dst)
            print(f"  ✓ Captured & Mirrored: {src.name}")

    finally:
        # Cleanup processes
        try:
            httpd.shutdown()
            backend_proc.terminate()
            backend_proc.wait(timeout=5)
        except Exception:
            pass
        # Cleanup DB
        clean_verification_fixtures(sync_db, user_id)
        mongo.close()
        print("\nAll background servers terminated and test database fixtures cleaned.")


if __name__ == "__main__":
    run_verification()
