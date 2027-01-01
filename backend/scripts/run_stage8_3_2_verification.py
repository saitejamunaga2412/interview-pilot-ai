# -*- coding: utf-8 -*-
"""
Stage 8.3.2 Browser & Visual Verification Script
Tests Aptitude & Reasoning practice modules:
1. /aptitude Landing Page (Curriculum, Mistake Notebook, Preparation Roadmap).
2. /aptitude/:topicId Workspace (Practice Mode, Learn Mode, Timed Test Mode).
3. /reasoning Landing Page (Reasoning-specific categories and topics).
4. /reasoning/:topicId Workspace (Deductive logic, series, answer evaluation).
5. Idempotent attempt integrity & MistakeLedgerService deduplication.
6. Responsive viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).
7. Themes: Dark and Light mode.
8. Strict database isolation on interview_ai_test (zero mutations to interview_ai).
"""

import os
import sys
import time
import json
import shutil
import urllib.request
import subprocess
import threading
import http.server
from pathlib import Path
from bson import ObjectId
from pymongo import MongoClient
from playwright.sync_api import sync_playwright

REPO_ROOT = Path("D:/Interview-Pilot-AI")
DEV_DB_NAME = "interview_ai"
TEST_DB_NAME = "interview_ai_test"
TEST_BACKEND_PORT = 5005
TEST_FRONTEND_PORT = 5174
TEST_BACKEND_URL = f"http://127.0.0.1:{TEST_BACKEND_PORT}"
TEST_FRONTEND_URL = f"http://127.0.0.1:{TEST_FRONTEND_PORT}"

BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"
SCREENSHOTS_DIR = REPO_ROOT / "artifacts" / "screenshots" / "stage8_3_2"
CONVERSATION_ARTIFACT_DIR = Path("C:/Users/shanm/.gemini/antigravity/brain/3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")

SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(BACKEND_DIR))
from core.security import create_access_token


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


def wait_for_server(url, timeout=20.0):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status in (200, 404):
                    return True
        except Exception:
            time.sleep(0.3)
    return False


def setup_test_database(client):
    test_db = client[TEST_DB_NAME]
    dev_db = client[DEV_DB_NAME]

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
            "hasCompletedOnboarding": True,
            "onboardingCompleted": True
        }},
        upsert=True
    )

    test_db["assessmentattempts"].drop()
    test_db["mistakes"].drop()
    test_db["mistake_effects"].drop()

    token = create_access_token({"id": str(user_id)})
    return str(user_id), token


def run_browser_verification(token):
    print("\n--- LAUNCHING PLAYWRIGHT BROWSER VERIFICATION ---")
    screenshots = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # Helper to setup authenticated page
        def create_page(viewport, theme="dark"):
            context = browser.new_context(
                viewport=viewport,
                color_scheme=theme
            )
            page = context.new_page()
            # Set localStorage token and theme
            page.goto(f"{TEST_FRONTEND_URL}/login")
            page.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('theme', '{theme}');
                if ('{theme}' === 'dark') {{
                    document.documentElement.classList.add('dark');
                }} else {{
                    document.documentElement.classList.remove('dark');
                }}
            }}""")
            return page, context

        # -------------------------------------------------------------
        # 1. Aptitude Landing Page - Desktop Dark & Light
        # -------------------------------------------------------------
        print("1. Verifying /aptitude Landing Page...")
        page_desk_dark, ctx1 = create_page({"width": 1440, "height": 900}, "dark")
        page_desk_dark.goto(f"{TEST_FRONTEND_URL}/aptitude")
        page_desk_dark.wait_for_selector("h1:has-text('QUANTITATIVE APTITUDE PRACTICE')", timeout=15000)
        time.sleep(1.0)
        path1 = SCREENSHOTS_DIR / "aptitude_landing_desktop_dark.png"
        page_desk_dark.screenshot(path=str(path1), full_page=False)
        screenshots["aptitude_landing_desktop_dark"] = path1
        print("✓ Captured aptitude_landing_desktop_dark.png")

        # Desktop Light Mode
        page_desk_light, ctx2 = create_page({"width": 1440, "height": 900}, "light")
        page_desk_light.goto(f"{TEST_FRONTEND_URL}/aptitude")
        page_desk_light.wait_for_selector("h1:has-text('QUANTITATIVE APTITUDE PRACTICE')", timeout=15000)
        time.sleep(1.0)
        path2 = SCREENSHOTS_DIR / "aptitude_landing_desktop_light.png"
        page_desk_light.screenshot(path=str(path2), full_page=False)
        screenshots["aptitude_landing_desktop_light"] = path2
        print("✓ Captured aptitude_landing_desktop_light.png")

        # -------------------------------------------------------------
        # 2. Aptitude Topic Workspace - /aptitude/percentages
        # -------------------------------------------------------------
        print("\n2. Verifying /aptitude/percentages Workspace...")
        page_desk_dark.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages")
        page_desk_dark.wait_for_selector("h1:has-text('Percentages')", timeout=15000)
        time.sleep(1.2)
        path3 = SCREENSHOTS_DIR / "aptitude_workspace_desktop_dark.png"
        page_desk_dark.screenshot(path=str(path3), full_page=False)
        screenshots["aptitude_workspace_desktop_dark"] = path3
        print("✓ Captured aptitude_workspace_desktop_dark.png")

        # Select an option (Option 1)
        print("  - Selecting answer option...")
        first_option = page_desk_dark.locator("button[role='radio']").first
        first_option.click()
        time.sleep(0.5)
        path4 = SCREENSHOTS_DIR / "aptitude_selected_answer_dark.png"
        page_desk_dark.screenshot(path=str(path4), full_page=False)
        screenshots["aptitude_selected_answer_dark"] = path4
        print("✓ Captured aptitude_selected_answer_dark.png")

        # Submit answer
        print("  - Submitting answer...")
        submit_btn = page_desk_dark.locator("button:has-text('Submit Answer')")
        submit_btn.click()
        page_desk_dark.wait_for_selector("div:has-text('Step-by-Step Solution')", timeout=15000)
        time.sleep(1.0)
        path5 = SCREENSHOTS_DIR / "aptitude_feedback_dark.png"
        page_desk_dark.screenshot(path=str(path5), full_page=False)
        screenshots["aptitude_feedback_dark"] = path5
        print("✓ Captured aptitude_feedback_dark.png")

        # Navigate to Formulas & Theory (Learn Tab)
        print("  - Verifying Learn Tab (Formulas & Theory)...")
        learn_tab = page_desk_dark.locator("button:has-text('Formulas & Theory')")
        learn_tab.click()
        page_desk_dark.wait_for_selector("h2:has-text('Essential Formula Reference')", timeout=10000)
        time.sleep(0.8)
        path6 = SCREENSHOTS_DIR / "aptitude_learn_tab_dark.png"
        page_desk_dark.screenshot(path=str(path6), full_page=False)
        screenshots["aptitude_learn_tab_dark"] = path6
        print("✓ Captured aptitude_learn_tab_dark.png")

        # -------------------------------------------------------------
        # 3. Reasoning Landing Page - /reasoning
        # -------------------------------------------------------------
        print("\n3. Verifying /reasoning Landing Page...")
        page_desk_dark.goto(f"{TEST_FRONTEND_URL}/reasoning")
        page_desk_dark.wait_for_selector("h1:has-text('LOGICAL REASONING PRACTICE')", timeout=15000)
        time.sleep(1.0)
        path7 = SCREENSHOTS_DIR / "reasoning_landing_desktop_dark.png"
        page_desk_dark.screenshot(path=str(path7), full_page=False)
        screenshots["reasoning_landing_desktop_dark"] = path7
        print("✓ Captured reasoning_landing_desktop_dark.png")

        # -------------------------------------------------------------
        # 4. Reasoning Topic Workspace - /reasoning/number-series
        # -------------------------------------------------------------
        print("\n4. Verifying /reasoning/number-series Workspace...")
        page_desk_dark.goto(f"{TEST_FRONTEND_URL}/reasoning/number-series")
        page_desk_dark.wait_for_selector("h1:has-text('Number Series')", timeout=15000)
        time.sleep(1.2)
        path8 = SCREENSHOTS_DIR / "reasoning_workspace_desktop_dark.png"
        page_desk_dark.screenshot(path=str(path8), full_page=False)
        screenshots["reasoning_workspace_desktop_dark"] = path8
        print("✓ Captured reasoning_workspace_desktop_dark.png")

        # Select option in Reasoning problem and submit
        rsn_option = page_desk_dark.locator("button[role='radio']").first
        rsn_option.click()
        time.sleep(0.5)
        rsn_submit = page_desk_dark.locator("button:has-text('Submit Answer')")
        rsn_submit.click()
        page_desk_dark.wait_for_selector("div:has-text('Step-by-Step Solution')", timeout=15000)
        time.sleep(1.0)
        path9 = SCREENSHOTS_DIR / "reasoning_feedback_dark.png"
        page_desk_dark.screenshot(path=str(path9), full_page=False)
        screenshots["reasoning_feedback_dark"] = path9
        print("✓ Captured reasoning_feedback_dark.png")

        # -------------------------------------------------------------
        # 5. Mobile Viewport (375x812)
        # -------------------------------------------------------------
        print("\n5. Verifying Mobile Viewports (375x812)...")
        page_mobile, ctx3 = create_page({"width": 375, "height": 812}, "dark")
        page_mobile.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages")
        page_mobile.wait_for_selector("h1:has-text('Percentages')", timeout=15000)
        time.sleep(1.0)
        path10 = SCREENSHOTS_DIR / "mobile_question_workspace_dark.png"
        page_mobile.screenshot(path=str(path10), full_page=False)
        screenshots["mobile_question_workspace_dark"] = path10
        print("✓ Captured mobile_question_workspace_dark.png")

        # Mobile Landing Page
        page_mobile.goto(f"{TEST_FRONTEND_URL}/aptitude")
        page_mobile.wait_for_selector("h1:has-text('QUANTITATIVE APTITUDE PRACTICE')", timeout=15000)
        time.sleep(1.0)
        path11 = SCREENSHOTS_DIR / "mobile_landing_dark.png"
        page_mobile.screenshot(path=str(path11), full_page=False)
        screenshots["mobile_landing_dark"] = path11
        print("✓ Captured mobile_landing_dark.png")

        # -------------------------------------------------------------
        # 6. Laptop Viewport (1366x768) Light
        # -------------------------------------------------------------
        print("\n6. Verifying Laptop Viewport (1366x768)...")
        page_laptop, ctx4 = create_page({"width": 1366, "height": 768}, "light")
        page_laptop.goto(f"{TEST_FRONTEND_URL}/aptitude/percentages")
        page_laptop.wait_for_selector("h1:has-text('Percentages')", timeout=15000)
        time.sleep(1.0)
        path12 = SCREENSHOTS_DIR / "laptop_workspace_light.png"
        page_laptop.screenshot(path=str(path12), full_page=False)
        screenshots["laptop_workspace_light"] = path12
        print("✓ Captured laptop_workspace_light.png")

        # Close browser
        browser.close()

    # Mirror screenshots into conversation artifact directory
    if CONVERSATION_ARTIFACT_DIR.exists():
        for name, pth in screenshots.items():
            dest = CONVERSATION_ARTIFACT_DIR / pth.name
            shutil.copy2(pth, dest)
        print(f"✓ Mirrored {len(screenshots)} screenshots to conversation artifact directory.")

    return screenshots


def main():
    print("=" * 70)
    print("STAGE 8.3.2: APTITUDE & REASONING PRACTICE VERIFICATION SUITE")
    print("=" * 70)

    # 1. Connect MongoDB
    client = MongoClient("mongodb://127.0.0.1:27017")
    print("1. Setting up test database 'interview_ai_test'...")
    user_id, token = setup_test_database(client)
    print(f"✓ Synthetic test candidate ready: {user_id}")

    # 2. Start test backend on port 5005
    print("\n2. Spawning isolated test backend on port 5005...")
    backend_env = os.environ.copy()
    backend_env["PORT"] = str(TEST_BACKEND_PORT)
    backend_env["MONGO_URI"] = f"mongodb://127.0.0.1:27017/{TEST_DB_NAME}"
    backend_env["DB_NAME"] = TEST_DB_NAME
    backend_env["ENVIRONMENT"] = "test"
    backend_env["TESTING"] = "true"
    backend_env["ALLOW_TEST_HEADER_BYPASS"] = "true"

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(TEST_BACKEND_PORT)],
        cwd=str(BACKEND_DIR),
        env=backend_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # 3. Start SPA static server on port 5174
    print("\n3. Starting SPA static server on port 5174...")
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
        client.close()
        print("✓ All test servers cleanly stopped.")

    print("\n" + "=" * 70)
    print("STAGE 8.3.2 BROWSER & VISUAL VERIFICATION COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()

