# -*- coding: utf-8 -*-
"""
backend/scripts/run_stage8_3_5_verification.py

Playwright automated browser verification for Stage 8.3.5:
- Mistake Book & Remediation UI/UX Redesign
- Metrics overview: Total mistakes, Needs attention, Repeated inaccuracies, Resolved concepts.
- Recurring weakness cockpit: Real topic attempt counters and domain breakdown.
- Filter bar: Search, domain pills (Coding, Aptitude, Reasoning, Interview, Assessment, Simulation), status, difficulty, sort.
- Card list: Domain badges, attempt counters, resolution status, error types, timestamps, quick actions.
- Detail & remediation modal: Overview & invariants, Attempt comparison, Remediation plan with similar questions.
- Responsive viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).
- Theme verification: Dark and Light modes.
- Strict test database isolation on interview_ai_test.

Captures all screenshots under artifacts/screenshots/stage8_3_5/ and mirrors to conversation artifact directory.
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
SCREENSHOTS_DIR = ROOT_DIR / "artifacts" / "screenshots" / "stage8_3_5"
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
    """Seed clean, realistic multi-domain mistake records for visual inspection."""
    sec_now = datetime.utcnow()
    fixture_ids = []

    fixtures = [
        {
            "userId": user_id,
            "domain": "Coding",
            "sourceType": "coding",
            "sourceId": "prob_two_sum_1",
            "problemId": "prob_two_sum_1",
            "topic": "Two Pointers",
            "question": "Two Sum II - Input Array Is Sorted (1-based index)",
            "studentAnswer": "def twoSum(numbers, target):\n    left, right = 0, len(numbers) - 1\n    while left < right:\n        s = numbers[left] + numbers[right]\n        if s < target:\n            right -= 1 # Bug: should increment left\n        else:\n            left += 1\n    return []",
            "correctAnswer": "When numbers[left] + numbers[right] < target, increment left pointer rightward to strictly increase the sum.",
            "mistakeType": "Pointer Direction Inversion",
            "difficulty": "Medium",
            "explanation": "Pointer update inverted under inequality condition. When sum is less than target, decrementing right makes sum even smaller.",
            "correctApproach": "Sorted array monotonicity invariant: move left to increase sum, move right to decrease sum.",
            "keyConcept": "Sorted Two-Pointer Monotonic Invariant",
            "commonTrap": "Inverting pointer shift logic when trying to balance bounds.",
            "howToAvoid": "Always trace an explicit 3-element test case on paper before finalizing code.",
            "practiceRoute": "/arena?topic=Two%20Pointers",
            "attemptCount": 3,
            "resolved": False,
            "priority": "HIGH",
            "lastAttemptAt": sec_now
        },
        {
            "userId": user_id,
            "domain": "Aptitude",
            "sourceType": "aptitude",
            "sourceId": "6a5a8e28a8910d300a01a390",
            "topic": "Time Speed and Distance",
            "question": "A train 120m long travels at 60 km/h. How many seconds to pass a man walking at 6 km/h in opposite direction?",
            "studentAnswer": "Selected Option B: 8.00 seconds",
            "correctAnswer": "6.54 seconds",
            "options": ["5.25 seconds", "8.00 seconds", "6.54 seconds", "7.20 seconds"],
            "mistakeType": "Unit Conversion Error",
            "difficulty": "Medium",
            "explanation": "Opposite direction relative speed = 60 + 6 = 66 km/h. Convert to m/s: 66 * 5/18 = 55/3 m/s. Time = 120 / (55/3) = 6.54 sec.",
            "correctApproach": "Always convert km/hr to m/s by multiplying by 5/18 before calculating time in seconds.",
            "keyConcept": "Relative Speed Invariance in Opposite Motion",
            "commonTrap": "Forgetting to convert km/h to m/s before dividing distance in meters.",
            "howToAvoid": "Check dimensional units before computing numerical division.",
            "practiceRoute": "/aptitude/time-speed-and-distance",
            "attemptCount": 2,
            "resolved": False,
            "priority": "HIGH",
            "lastAttemptAt": sec_now
        },
        {
            "userId": user_id,
            "domain": "Interview",
            "sourceType": "interview",
            "sourceId": "sess_behavioral_1_sjt_0",
            "topic": "Conflict Resolution STAR",
            "question": "A senior engineer insists on a sub-optimal database choice that blocks project delivery. How do you respond?",
            "studentAnswer": "I would escalate to the engineering director immediately without speaking to the lead.",
            "correctAnswer": "Option C: Arrange a 1-on-1 discussion with benchmark data comparing read/write latencies to build consensus collaboratively.",
            "mistakeType": "Premature Escalation",
            "difficulty": "Medium",
            "explanation": "Professional engineering maturity requires data-driven peer alignment before organizational escalation.",
            "correctApproach": "Use STAR framework with objective performance benchmarks to resolve architecture disputes.",
            "keyConcept": "Collaborative Technical Governance",
            "commonTrap": "Viewing architectural disagreements as political rather than technical tradeoff discussions.",
            "howToAvoid": "Prepare empirical benchmark data before initiating technical resolution discussions.",
            "practiceRoute": "/interview",
            "attemptCount": 1,
            "resolved": True,
            "priority": "LOW",
            "lastAttemptAt": sec_now
        },
        {
            "userId": user_id,
            "domain": "Reasoning",
            "sourceType": "reasoning",
            "sourceId": "q_syllogism_10",
            "topic": "Syllogisms & Logic",
            "question": "Statements: All routers are switches. Some switches are firewalls. Conclusions: Some routers are firewalls.",
            "studentAnswer": "Conclusion follows definitely.",
            "correctAnswer": "Conclusion does not follow necessarily (possibility only).",
            "options": ["Only I follows", "Conclusion does not follow", "Both follow", "Either I or II"],
            "mistakeType": "Fallacy of Undistributed Middle",
            "difficulty": "Hard",
            "explanation": "The term 'switches' is not distributed in both premises. A connection between routers and firewalls is possible, but not logically necessary.",
            "correctApproach": "Draw Venn diagrams representing all valid interpretations to test if the conclusion holds in every case.",
            "keyConcept": "Deductive Validity and Venn Invariants",
            "commonTrap": "Assuming an intersection between sets A and C when B intersects both separately.",
            "howToAvoid": "Look for a counterexample Venn diagram where A and C remain disjoint.",
            "practiceRoute": "/reasoning/syllogisms",
            "attemptCount": 1,
            "resolved": False,
            "priority": "MEDIUM",
            "lastAttemptAt": sec_now
        }
    ]

    for f in fixtures:
        ins = sync_db["mistakes"].insert_one(f)
        fixture_ids.append(ins.inserted_id)

    return fixture_ids


def run_playwright_verification():
    from playwright.sync_api import sync_playwright
    from core.security import create_access_token

    user_a_id = "6a240f93ad13b23e263211aa"
    token = create_access_token({"id": user_a_id})

    sync_client = MongoClient("mongodb://127.0.0.1:27017")
    sync_db = sync_client["interview_ai_test"]

    print("[Verification] Seeding test mistake fixtures...")
    fixture_ids = seed_verification_fixtures(sync_db, user_a_id)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            viewports = [
                ("desktop", 1440, 900),
                ("laptop", 1366, 768),
                ("mobile", 375, 812),
            ]

            # ------------------------------------------------------------------
            # 1. Desktop Dark Mode: Overview & Cockpit
            # ------------------------------------------------------------------
            context_d_dark = browser.new_context(
                viewport={"width": 1440, "height": 900},
                color_scheme="dark"
            )
            page_d_dark = context_d_dark.new_page()

            # Set auth tokens in localStorage
            page_d_dark.goto(f"{TEST_FRONTEND_URL}/login")
            page_d_dark.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('auth_token', '{token}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            page_d_dark.goto(f"{TEST_FRONTEND_URL}/mistakes")
            page_d_dark.wait_for_selector("text=MISTAKE BOOK & REMEDIATION NOTEBOOK", timeout=15000)
            page_d_dark.wait_for_timeout(1000)

            shot1 = SCREENSHOTS_DIR / "01_mistake_book_desktop_dark.png"
            page_d_dark.screenshot(path=str(shot1), full_page=True)
            print(f"[Captured] {shot1.name}")

            # ------------------------------------------------------------------
            # 2. Desktop Light Mode: Overview & Tokens Contrast
            # ------------------------------------------------------------------
            context_d_light = browser.new_context(
                viewport={"width": 1440, "height": 900},
                color_scheme="light"
            )
            page_d_light = context_d_light.new_page()
            page_d_light.goto(f"{TEST_FRONTEND_URL}/login")
            page_d_light.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('auth_token', '{token}');
                localStorage.setItem('theme', 'light');
                document.documentElement.classList.remove('dark');
            }}""")

            page_d_light.goto(f"{TEST_FRONTEND_URL}/mistakes")
            page_d_light.wait_for_selector("text=MISTAKE BOOK & REMEDIATION NOTEBOOK", timeout=15000)
            page_d_light.wait_for_timeout(1000)

            shot2 = SCREENSHOTS_DIR / "02_mistake_book_desktop_light.png"
            page_d_light.screenshot(path=str(shot2), full_page=True)
            print(f"[Captured] {shot2.name}")

            # ------------------------------------------------------------------
            # 3. Laptop Dark Mode
            # ------------------------------------------------------------------
            context_laptop = browser.new_context(
                viewport={"width": 1366, "height": 768},
                color_scheme="dark"
            )
            page_laptop = context_laptop.new_page()
            page_laptop.goto(f"{TEST_FRONTEND_URL}/login")
            page_laptop.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('auth_token', '{token}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")
            page_laptop.goto(f"{TEST_FRONTEND_URL}/mistakes")
            page_laptop.wait_for_selector("text=MISTAKE BOOK & REMEDIATION NOTEBOOK", timeout=15000)
            page_laptop.wait_for_timeout(1000)

            shot3 = SCREENSHOTS_DIR / "03_mistake_book_laptop_dark.png"
            page_laptop.screenshot(path=str(shot3), full_page=True)
            print(f"[Captured] {shot3.name}")

            # ------------------------------------------------------------------
            # 4. Mobile Dark Mode
            # ------------------------------------------------------------------
            context_mobile = browser.new_context(
                viewport={"width": 375, "height": 812},
                color_scheme="dark"
            )
            page_mobile = context_mobile.new_page()
            page_mobile.goto(f"{TEST_FRONTEND_URL}/login")
            page_mobile.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('auth_token', '{token}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")
            page_mobile.goto(f"{TEST_FRONTEND_URL}/mistakes")
            page_mobile.wait_for_selector("text=MISTAKE BOOK & REMEDIATION NOTEBOOK", timeout=15000)
            page_mobile.wait_for_timeout(1000)

            shot4 = SCREENSHOTS_DIR / "04_mistake_book_mobile_dark.png"
            page_mobile.screenshot(path=str(shot4), full_page=True)
            print(f"[Captured] {shot4.name}")

            # ------------------------------------------------------------------
            # 5. Filter: Coding Domain Active
            # ------------------------------------------------------------------
            page_d_dark.click("button:has-text('Coding')")
            page_d_dark.wait_for_timeout(800)
            shot5 = SCREENSHOTS_DIR / "05_mistake_book_filtered_coding_dark.png"
            page_d_dark.screenshot(path=str(shot5), full_page=True)
            print(f"[Captured] {shot5.name}")

            # ------------------------------------------------------------------
            # 6. Filter: Aptitude Domain Active
            # ------------------------------------------------------------------
            page_d_dark.click("button:has-text('Aptitude')")
            page_d_dark.wait_for_timeout(800)
            shot6 = SCREENSHOTS_DIR / "06_mistake_book_filtered_aptitude_dark.png"
            page_d_dark.screenshot(path=str(shot6), full_page=True)
            print(f"[Captured] {shot6.name}")

            # Reset to All Tracks
            page_d_dark.click("button:has-text('All Tracks')")
            page_d_dark.wait_for_timeout(800)

            # ------------------------------------------------------------------
            # 7. Modal: Overview & Invariants (Dark Mode)
            # ------------------------------------------------------------------
            page_d_dark.locator("h3:has-text('Two Pointers')").click()
            page_d_dark.wait_for_selector("text=ROOT CAUSE ANALYSIS", timeout=10000)
            page_d_dark.wait_for_timeout(800)

            shot7 = SCREENSHOTS_DIR / "07_mistake_detail_modal_overview_dark.png"
            page_d_dark.screenshot(path=str(shot7))
            print(f"[Captured] {shot7.name}")

            # ------------------------------------------------------------------
            # 8. Modal: Overview (Light Mode)
            # ------------------------------------------------------------------
            page_d_light.locator("h3:has-text('Two Pointers')").click()
            page_d_light.wait_for_selector("text=ROOT CAUSE ANALYSIS", timeout=10000)
            page_d_light.wait_for_timeout(800)

            shot8 = SCREENSHOTS_DIR / "08_mistake_detail_modal_overview_light.png"
            page_d_light.screenshot(path=str(shot8))
            print(f"[Captured] {shot8.name}")

            # ------------------------------------------------------------------
            # 9. Modal: Attempt Comparison Tab (Dark Mode)
            # ------------------------------------------------------------------
            page_d_dark.click("button:has-text('Attempt Comparison')")
            page_d_dark.wait_for_selector("text=YOUR PREVIOUS SUBMISSION / ATTEMPT", timeout=10000)
            page_d_dark.wait_for_timeout(800)

            shot9 = SCREENSHOTS_DIR / "09_mistake_detail_modal_attempt_dark.png"
            page_d_dark.screenshot(path=str(shot9))
            print(f"[Captured] {shot9.name}")

            # ------------------------------------------------------------------
            # 10. Modal: Remediation Plan Tab (Dark Mode)
            # ------------------------------------------------------------------
            page_d_dark.click("button:has-text('Remediation Plan')")
            page_d_dark.wait_for_selector("text=TARGETED REMEDIATION STRATEGY", timeout=10000)
            page_d_dark.wait_for_timeout(1000)

            shot10 = SCREENSHOTS_DIR / "10_mistake_detail_modal_remediation_dark.png"
            page_d_dark.screenshot(path=str(shot10))
            print(f"[Captured] {shot10.name}")

            # ------------------------------------------------------------------
            # 11. Modal: Mobile View
            # ------------------------------------------------------------------
            page_mobile.locator("h3:has-text('Two Pointers')").click()
            page_mobile.wait_for_selector("text=ROOT CAUSE ANALYSIS", timeout=10000)
            page_mobile.wait_for_timeout(800)

            shot11 = SCREENSHOTS_DIR / "11_mistake_detail_modal_mobile_dark.png"
            page_mobile.screenshot(path=str(shot11))
            print(f"[Captured] {shot11.name}")

            # Close browsers
            context_d_dark.close()
            context_d_light.close()
            context_laptop.close()
            context_mobile.close()
            browser.close()

            # Mirror all screenshots to conversation artifact directory
            print("[Mirroring] Mirroring screenshots to conversation artifact directory...")
            for s in SCREENSHOTS_DIR.glob("*.png"):
                dest = CONV_ARTIFACTS_DIR / s.name
                shutil.copy2(s, dest)
                print(f"  Mirrored -> {dest.name}")

    finally:
        print("[Verification] Cleaning up seeded fixtures...")
        sync_db["mistakes"].delete_many({"_id": {"$in": fixture_ids}})
        sync_client.close()
        print("[Verification] Fixtures cleaned up successfully.")


def main():
    print("=== Starting Stage 8.3.5 Automated Visual Verification ===")

    # 1. Start Test Backend on port 5005
    backend_env = os.environ.copy()
    backend_env["PORT"] = str(TEST_BACKEND_PORT)
    backend_cmd = [
        sys.executable,
        "-m", "uvicorn",
        "main:app",
        "--host", "127.0.0.1",
        "--port", str(TEST_BACKEND_PORT)
    ]
    print(f"[Process] Launching backend: {' '.join(backend_cmd)}")
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=str(ROOT_DIR / "backend"),
        env=backend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # 2. Start SPA Static Server on port 5174
    def run_http_server():
        handler = lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
        with http.server.ThreadingHTTPServer(("127.0.0.1", TEST_FRONTEND_PORT), handler) as srv:
            srv.serve_forever()

    server_thread = threading.Thread(target=run_http_server, daemon=True)
    server_thread.start()
    print(f"[Process] SPA static server running on port {TEST_FRONTEND_PORT}")

    try:
        print("[Wait] Waiting for backend and frontend availability...")
        if not wait_for_server(f"{TEST_BACKEND_URL}/api/health", timeout=20):
            print("[Error] Backend failed to start on port 5005")
            sys.exit(1)
        if not wait_for_server(f"{TEST_FRONTEND_URL}/", timeout=10):
            print("[Error] Frontend failed to start on port 5174")
            sys.exit(1)
        print("[Ready] Both services responsive.")

        run_playwright_verification()
        print("=== Stage 8.3.5 Visual Verification Finished Successfully ===")

    finally:
        print("[Teardown] Terminating backend process...")
        backend_proc.terminate()
        try:
            backend_proc.wait(timeout=5)
        except Exception:
            backend_proc.kill()


if __name__ == "__main__":
    main()
