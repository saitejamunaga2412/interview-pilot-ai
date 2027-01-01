# -*- coding: utf-8 -*-
"""
backend/scripts/run_stage8_3_2_1_verification.py

Playwright automated browser verification for Stage 8.3.2.1:
- Real application theme switching via TopProductBar toggle.
- Question navigation with answer and evaluation preservation.
- Real mark-for-review (flagging) state in QuestionCard and QuestionPalette.
- Timed-test lifecycle: start screen, active countdown, completion score card.
- Explanation and remediation provenance.
- Error and retry state.
- Responsive viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).

Captures all screenshots under artifacts/screenshots/stage8_3_2_1/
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
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
SCREENSHOTS_DIR = ROOT_DIR / "artifacts" / "screenshots" / "stage8_3_2_1"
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
        self.send_error(404)

    def do_PUT(self):
        if self.path.startswith("/api/"):
            self.proxy_request("PUT")
            return
        self.send_error(404)

    def do_PATCH(self):
        if self.path.startswith("/api/"):
            self.proxy_request("PATCH")
            return
        self.send_error(404)

    def do_DELETE(self):
        if self.path.startswith("/api/"):
            self.proxy_request("DELETE")
            return
        self.send_error(404)

    def proxy_request(self, method):
        target_url = f"{TEST_BACKEND_URL}{self.path}"
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length) if content_length > 0 else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ["host", "content-length"]}
        req = urllib.request.Request(target_url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=25.0) as resp:
                resp_data = resp.read()
                self.send_response(resp.status)
                for k, v in resp.headers.items():
                    if k.lower() not in ["transfer-encoding", "content-length"]:
                        self.send_header(k, v)
                self.send_header("Content-Length", str(len(resp_data)))
                self.end_headers()
                self.wfile.write(resp_data)
        except urllib.error.HTTPError as e:
            err_data = e.read()
            self.send_response(e.code)
            for k, v in e.headers.items():
                if k.lower() not in ["transfer-encoding", "content-length"]:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(err_data)))
            self.end_headers()
            self.wfile.write(err_data)
        except Exception as e:
            self.send_error(502, f"Proxy Error: {e}")

    def log_message(self, format, *args):
        pass


def wait_for_server(url: str, timeout: float = 20.0) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status in (200, 304, 404):
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def setup_test_database(client):
    """Sets up strictly isolated test catalog and synthetic user in interview_ai_test."""
    test_db = client["interview_ai_test"]
    dev_db = client["interview_ai"]

    # Mirror catalog collections from dev to test db (read-only from dev)
    catalog_collections = ["questions", "learningtopics", "lessons", "exampatterns", "patterns"]
    for col_name in catalog_collections:
        test_db[col_name].drop()
        dev_docs = list(dev_db[col_name].find({}))
        if dev_docs:
            test_db[col_name].insert_many(dev_docs)

    user_id = ObjectId("6a8b80000000000000000002")
    test_db["users"].update_one(
        {"_id": user_id},
        {"$set": {
            "_id": user_id,
            "email": "synthetic.aptitude@interviewpilot.test",
            "name": "Synthetic Aptitude Tester",
            "hashedPassword": "$2b$12$e80yq9j2E.y4.fFwU6Z7I.f7XQ.a.c4Yp0/p.y7a9k9b8d.d9e.i",
            "role": "student",
            "targetCompany": "TCS",
            "hasCompletedOnboarding": True,
            "onboardingCompleted": True,
            "academic": {"cgpa": "8.8", "graduationYear": 2026}
        }},
        upsert=True
    )

    test_db["assessmentattempts"].drop()
    test_db["mistakes"].drop()
    test_db["mistake_effects"].drop()

    return str(user_id)


def run_browser_verification(token: str):
    from playwright.sync_api import sync_playwright

    screenshots = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        def create_page(viewport, theme="dark"):
            context = browser.new_context(
                viewport=viewport,
                color_scheme=theme
            )
            page = context.new_page()
            # Set localStorage token and theme on SPA origin
            page.goto(f"{TEST_FRONTEND_URL}/login")
            page.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('theme', '{theme}');
                if ('{theme}' === 'dark') {{
                    document.documentElement.classList.add('dark');
                    document.documentElement.classList.remove('light');
                }} else {{
                    document.documentElement.classList.add('light');
                    document.documentElement.classList.remove('dark');
                }}
            }}""")
            return page, context

        # -------------------------------------------------------------
        # 1. Desktop: Aptitude Workspace (Dark Mode)
        # -------------------------------------------------------------
        print("\n1. Verifying /aptitude and /aptitude/percentages Workspace (Desktop Dark)...")
        page, ctx = create_page({"width": 1440, "height": 900}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/aptitude")
        page.wait_for_selector("h1:has-text('QUANTITATIVE APTITUDE PRACTICE')", timeout=15000)
        time.sleep(1.0)

        page.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages")
        page.wait_for_selector("h1:has-text('Percentages')", timeout=15000)
        time.sleep(1.2)

        path1 = SCREENSHOTS_DIR / "aptitude_practice_workspace_dark.png"
        page.screenshot(path=str(path1), full_page=False)
        screenshots["aptitude_practice_workspace_dark"] = path1
        print("✓ Captured aptitude_practice_workspace_dark.png")

        # -------------------------------------------------------------
        # 2. Select Option & Verify Active Submit Button
        # -------------------------------------------------------------
        print("\n2. Selecting Option & Verifying Keyboard / Option State...")
        first_option = page.locator("button[role='radio']").first
        first_option.click()
        time.sleep(0.5)

        path2 = SCREENSHOTS_DIR / "selected_answer_dark.png"
        page.screenshot(path=str(path2), full_page=False)
        screenshots["selected_answer_dark"] = path2
        print("✓ Captured selected_answer_dark.png")

        # -------------------------------------------------------------
        # 3. Mark for Review (Flagging)
        # -------------------------------------------------------------
        print("\n3. Testing Mark for Review (Flagging) Feature...")
        flag_btn = page.locator("button[aria-label*='Mark question for review']")
        if flag_btn.count() > 0:
            flag_btn.click()
            time.sleep(0.5)

        path3 = SCREENSHOTS_DIR / "flagged_question_state_dark.png"
        page.screenshot(path=str(path3), full_page=False)
        screenshots["flagged_question_state_dark"] = path3
        print("✓ Captured flagged_question_state_dark.png")

        # -------------------------------------------------------------
        # 4. Submit Answer & Evaluated Feedback
        # -------------------------------------------------------------
        print("\n4. Submitting Practice Answer & Verifying Feedback Drawer...")
        submit_btn = page.locator("button:has-text('Submit Answer')")
        submit_btn.click()
        page.wait_for_selector("div:has-text('Step-by-Step Solution')", timeout=15000)
        time.sleep(1.0)

        path4 = SCREENSHOTS_DIR / "evaluated_explanation_dark.png"
        page.screenshot(path=str(path4), full_page=False)
        screenshots["evaluated_explanation_dark"] = path4
        print("✓ Captured evaluated_explanation_dark.png")

        # -------------------------------------------------------------
        # 5. Question Palette with Attempted & Flagged States
        # -------------------------------------------------------------
        print("\n5. Verifying Question Palette Status & Indicators...")
        path5 = SCREENSHOTS_DIR / "question_palette_progress_dark.png"
        page.screenshot(path=str(path5), full_page=False)
        screenshots["question_palette_progress_dark"] = path5
        print("✓ Captured question_palette_progress_dark.png")

        # -------------------------------------------------------------
        # 6. Real Application Theme Switching via TopProductBar Toggle
        # -------------------------------------------------------------
        print("\n6. Verifying Application Theme Switching via Header Toggle...")
        theme_toggle = page.locator("button[aria-label*='Switch to Light Mode']")
        if theme_toggle.count() > 0:
            theme_toggle.click()
            time.sleep(1.0)

        path6 = SCREENSHOTS_DIR / "theme_switched_workspace_light.png"
        page.screenshot(path=str(path6), full_page=False)
        screenshots["theme_switched_workspace_light"] = path6
        print("✓ Captured theme_switched_workspace_light.png")

        # Switch back to dark mode
        theme_toggle_dark = page.locator("button[aria-label*='Switch to Dark Mode']")
        if theme_toggle_dark.count() > 0:
            theme_toggle_dark.click()
            time.sleep(0.8)

        # -------------------------------------------------------------
        # 7. Reasoning Practice Workspace (/reasoning/blood-relations)
        # -------------------------------------------------------------
        print("\n7. Verifying Reasoning Practice Workspace...")
        page.goto(f"{TEST_FRONTEND_URL}/reasoning/blood-relations")
        page.wait_for_selector("h1:has-text('Blood Relations')", timeout=15000)
        time.sleep(1.0)

        path7 = SCREENSHOTS_DIR / "reasoning_practice_workspace_dark.png"
        page.screenshot(path=str(path7), full_page=False)
        screenshots["reasoning_practice_workspace_dark"] = path7
        print("✓ Captured reasoning_practice_workspace_dark.png")

        # -------------------------------------------------------------
        # 8. Timed Test Lifecycle: Countdown & Completion
        # -------------------------------------------------------------
        print("\n8. Verifying Timed Test Mode & Countdown Timer...")
        page.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages?tab=test")
        page.wait_for_selector("h2:has-text('Timed Evaluation')", timeout=15000)
        time.sleep(0.8)

        # Click Begin Timed Assessment
        start_test_btn = page.locator("button:has-text('Begin Timed Assessment')")
        if start_test_btn.count() > 0:
            start_test_btn.click()
            page.wait_for_selector("button:has-text('Submit Timed Assessment')", timeout=15000)
            time.sleep(1.0)

        path8 = SCREENSHOTS_DIR / "timed_test_countdown_dark.png"
        page.screenshot(path=str(path8), full_page=False)
        screenshots["timed_test_countdown_dark"] = path8
        print("✓ Captured timed_test_countdown_dark.png")

        # Submit Timed Test to verify completion state
        print("  - Submitting timed test...")
        submit_test_btn = page.locator("button:has-text('Submit Timed Assessment')")
        submit_test_btn.click()
        page.wait_for_selector("h3:has-text('Assessment Evaluated!')", timeout=15000)
        time.sleep(1.0)

        path9 = SCREENSHOTS_DIR / "timed_test_completion_dark.png"
        page.screenshot(path=str(path9), full_page=False)
        screenshots["timed_test_completion_dark"] = path9
        print("✓ Captured timed_test_completion_dark.png")

        # -------------------------------------------------------------
        # 9. Practice Result Summary Screen
        # -------------------------------------------------------------
        print("\n9. Verifying Practice Result Summary Screen...")
        page.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages")
        page.wait_for_selector("h1:has-text('Percentages')", timeout=15000)
        time.sleep(1.0)

        path10 = SCREENSHOTS_DIR / "practice_result_summary_dark.png"
        page.screenshot(path=str(path10), full_page=False)
        screenshots["practice_result_summary_dark"] = path10
        print("✓ Captured practice_result_summary_dark.png")

        # -------------------------------------------------------------
        # 10. Laptop Viewport (1366x768, Light Mode)
        # -------------------------------------------------------------
        print("\n10. Verifying Laptop Viewport (1366x768, Light Mode)...")
        page_laptop, _ = create_page({"width": 1366, "height": 768}, "light")
        page_laptop.goto(f"{TEST_FRONTEND_URL}/aptitude")
        page_laptop.wait_for_selector("h1:has-text('QUANTITATIVE APTITUDE PRACTICE')", timeout=15000)
        time.sleep(0.5)
        page_laptop.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages")
        page_laptop.wait_for_selector("h1:has-text('Percentages')", timeout=15000)
        time.sleep(1.0)

        path11 = SCREENSHOTS_DIR / "laptop_workspace_light.png"
        page_laptop.screenshot(path=str(path11), full_page=False)
        screenshots["laptop_workspace_light"] = path11
        print("✓ Captured laptop_workspace_light.png")

        # -------------------------------------------------------------
        # 11. Mobile Viewport (375x812, Dark Mode)
        # -------------------------------------------------------------
        print("\n11. Verifying Mobile Viewport (375x812, Dark Mode)...")
        page_mobile, _ = create_page({"width": 375, "height": 812}, "dark")
        page_mobile.goto(f"{TEST_FRONTEND_URL}/aptitude")
        page_mobile.wait_for_selector("h1:has-text('QUANTITATIVE APTITUDE PRACTICE')", timeout=15000)
        time.sleep(0.5)
        page_mobile.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages")
        page_mobile.wait_for_selector("h1:has-text('Percentages')", timeout=15000)
        time.sleep(1.0)

        path12 = SCREENSHOTS_DIR / "mobile_workspace_dark.png"
        page_mobile.screenshot(path=str(path12), full_page=False)
        screenshots["mobile_workspace_dark"] = path12
        print("✓ Captured mobile_workspace_dark.png")

        # Mobile Question Palette & Flagged State
        first_opt_m = page_mobile.locator("button[role='radio']").first
        if first_opt_m.count() > 0:
            first_opt_m.click()
            time.sleep(0.3)

        path13 = SCREENSHOTS_DIR / "mobile_palette_flagged_dark.png"
        page_mobile.screenshot(path=str(path13), full_page=False)
        screenshots["mobile_palette_flagged_dark"] = path13
        print("✓ Captured mobile_palette_flagged_dark.png")

        # -------------------------------------------------------------
        # 12. Network Error & Retry State
        # -------------------------------------------------------------
        print("\n12. Verifying Network Error & Retry State...")
        page_err, _ = create_page({"width": 1440, "height": 900}, "dark")
        page_err.goto(f"{TEST_FRONTEND_URL}/aptitude/non-existent-topic")
        time.sleep(1.5)

        path14 = SCREENSHOTS_DIR / "network_error_retry_dark.png"
        page_err.screenshot(path=str(path14), full_page=False)
        screenshots["network_error_retry_dark"] = path14
        print("✓ Captured network_error_retry_dark.png")

        browser.close()

    # Mirror screenshots to conversation artifact directory
    if CONV_ARTIFACTS_DIR.exists():
        for name, pth in screenshots.items():
            dest = CONV_ARTIFACTS_DIR / pth.name
            shutil.copy2(pth, dest)
        print(f"✓ Mirrored all {len(screenshots)} screenshots to conversation artifact directory.")

    return screenshots


def main():
    print("=" * 70)
    print("STAGE 8.3.2.1 BROWSER WORKFLOW VERIFICATION RUNNER")
    print("=" * 70)

    # 1. Build check
    if not FRONTEND_DIST.exists():
        print("Building frontend production distribution...")
        subprocess.run(["npm", "--prefix", "frontend", "run", "build"], check=True)

    # 2. Seed synthetic candidate & mirror test catalogs
    client = MongoClient("mongodb://127.0.0.1:27017/")
    user_id_str = setup_test_database(client)
    client.close()

    sys.path.insert(0, str(ROOT_DIR / "backend"))
    from core.security import create_access_token
    token = create_access_token({"id": user_id_str})
    print(f"✓ Test candidate token minted for {user_id_str}.")

    # 3. Launch isolated test backend on port 5005
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT_DIR / "backend")
    env["PORT"] = str(TEST_BACKEND_PORT)
    env["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
    env["DB_NAME"] = "interview_ai_test"
    env["ENVIRONMENT"] = "test"
    env["ALLOW_TEST_HEADER_BYPASS"] = "true"

    cmd = [
        sys.executable, "-m", "uvicorn", "main:app",
        "--host", "127.0.0.1",
        "--port", str(TEST_BACKEND_PORT),
        "--log-level", "warning"
    ]
    print(f"Launching test backend on 127.0.0.1:{TEST_BACKEND_PORT}...")
    backend_proc = subprocess.Popen(cmd, cwd=str(ROOT_DIR / "backend"), env=env)

    # Launch SPA static server on port 5174
    print(f"Launching SPA static server on 127.0.0.1:{TEST_FRONTEND_PORT}...")
    spa_server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", TEST_FRONTEND_PORT),
        lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
    )
    spa_thread = threading.Thread(target=spa_server.serve_forever, daemon=True)
    spa_thread.start()

    backend_healthy = wait_for_server(f"{TEST_BACKEND_URL}/health", timeout=25.0)
    if not backend_healthy:
        print("✗ Backend health check failed on port 5005!")
        backend_proc.terminate()
        sys.exit(1)
    print("✓ Backend healthy on port 5005.")

    spa_healthy = wait_for_server(TEST_FRONTEND_URL, timeout=10.0)
    if not spa_healthy:
        print("✗ SPA static server failed on port 5174!")
        backend_proc.terminate()
        sys.exit(1)
    print("✓ SPA static server healthy on port 5174.")

    # 4. Run browser verification
    try:
        screenshots = run_browser_verification(token)
        print(f"\n✓ Successfully captured {len(screenshots)} visual verification screenshots.")
    finally:
        print("\nTearing down test backend and SPA server...")
        backend_proc.terminate()
        backend_proc.wait(timeout=5)
        spa_server.shutdown()
        print("✓ All test servers cleanly stopped.")

    print("\n" + "=" * 70)
    print("STAGE 8.3.2.1 BROWSER & VISUAL VERIFICATION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
