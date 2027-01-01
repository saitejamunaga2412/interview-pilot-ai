# -*- coding: utf-8 -*-
"""
backend/scripts/run_stage8_3_8_verification.py

Playwright automated browser verification for Stage 8.3.8:
- Company Preparation & Placement Readiness UI/UX Redesign
- Company Directory: Dynamic cards from API, real filters (search, tier, difficulty), resource badges.
- Company Details: Overview, eligibility, skills, hiring process timeline, supported exam patterns, preparation resources (coding, aptitude, mock interview), study roadmap, AI mentor.
- Honest state for unsupported company exam patterns (e.g. Google).
- Responsive Viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).
- Theme Verification: Dark and Light modes.
- Strict test database isolation on interview_ai_test.

Captures screenshots under artifacts/screenshots/stage8_3_8/ and mirrors to conversation artifact directory.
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
sys.path.insert(0, str(ROOT_DIR / "backend"))
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
SCREENSHOTS_DIR = ROOT_DIR / "artifacts" / "screenshots" / "stage8_3_8"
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


def main():
    print("=" * 70)
    print("Stage 8.3.8 — Playwright Browser & Visual Verification")
    print("=" * 70)

    from core.security import create_access_token
    from playwright.sync_api import sync_playwright

    user_id = "6a240f93ad13b23e263211aa"
    token = create_access_token({"id": user_id})

    # 1. Connect to isolated test database
    mc = MongoClient("mongodb://127.0.0.1:27017/", serverSelectionTimeoutMS=5000)
    sync_db = mc["interview_ai_test"]
    assert "test" in sync_db.name, "Refusing non-test database"
    print("[1/5] Connected to test database interview_ai_test.")

    # 2. Start Test Backend on port 5005
    backend_env = os.environ.copy()
    backend_env["PORT"] = str(TEST_BACKEND_PORT)
    backend_env["ENV"] = "test"
    backend_env["TESTING"] = "true"

    cmd = [
        sys.executable, "-m", "uvicorn", "main:app",
        "--host", "127.0.0.1", "--port", str(TEST_BACKEND_PORT)
    ]
    print(f"[2/5] Starting test backend server on {TEST_BACKEND_URL}...")
    backend_proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT_DIR / "backend"),
        env=backend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    # 3. Start Frontend SPA Static Server on port 5174 using ThreadingHTTPServer
    print(f"[3/5] Starting multi-threaded static frontend server on {TEST_FRONTEND_URL}...")
    server_address = ("127.0.0.1", TEST_FRONTEND_PORT)
    handler = lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
    httpd = http.server.ThreadingHTTPServer(server_address, handler)
    httpd_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    httpd_thread.start()

    try:
        assert wait_for_server(f"{TEST_BACKEND_URL}/health", timeout=25), "Backend server failed to start"
        assert wait_for_server(TEST_FRONTEND_URL, timeout=10), "Frontend server failed to start"
        print("  ✓ Both test servers online and responsive.")

        # 4. Playwright Browser Automation
        print("[4/5] Executing Playwright browser test suite...")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            def capture_screen(page, name):
                target_path = SCREENSHOTS_DIR / name
                page.screenshot(path=str(target_path), full_page=True)
                print(f"  ✓ Captured: {name}")
                if CONV_ARTIFACTS_DIR.exists():
                    shutil.copy2(target_path, CONV_ARTIFACTS_DIR / name)

            # Viewport 1: Desktop (1440x900) - Dark Mode
            print("\n  [Testing Viewport: Desktop 1440x900 - Dark Mode]")
            ctx_desktop_dark = browser.new_context(
                viewport={"width": 1440, "height": 900},
                color_scheme="dark"
            )
            page = ctx_desktop_dark.new_page()

            # Set auth and dark mode
            page.goto(f"{TEST_FRONTEND_URL}/login")
            page.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            # 1. Company Directory (Desktop Dark)
            page.goto(f"{TEST_FRONTEND_URL}/company")
            page.wait_for_selector("h1:has-text('Company Preparation Hub')")
            time.sleep(1.0)
            capture_screen(page, "01_company_directory_desktop_dark.png")

            # 2. Search & Filter (Desktop Dark)
            page.fill("input[placeholder*='Search by company']", "TCS")
            time.sleep(0.5)
            capture_screen(page, "05_company_search_filter_desktop_dark.png")

            # 3. Empty Search State (Desktop Dark)
            page.fill("input[placeholder*='Search by company']", "NonExistentCompanyXYZ99")
            time.sleep(0.5)
            capture_screen(page, "14_company_directory_empty_state_dark.png")

            # Reset search and open TCS details
            page.fill("input[placeholder*='Search by company']", "")
            time.sleep(0.5)
            page.goto(f"{TEST_FRONTEND_URL}/company/TCS")
            page.wait_for_selector("h1:has-text('TCS')")
            time.sleep(1.0)
            capture_screen(page, "06_company_details_tcs_overview_desktop_dark.png")

            # Tab 2: Hiring Process
            page.click("button:has-text('Hiring Process')")
            time.sleep(0.6)
            capture_screen(page, "08_company_details_tcs_hiring_process_desktop_dark.png")

            # Tab 3: Preparation Hub
            page.click("button:has-text('Preparation Hub')")
            time.sleep(0.8)
            capture_screen(page, "09_company_details_tcs_prep_hub_desktop_dark.png")

            # Tab 4: Study Roadmap
            page.click("button:has-text('Study Roadmap')")
            time.sleep(0.6)
            capture_screen(page, "11_company_details_tcs_roadmap_desktop_dark.png")

            # 4. Unsupported company (Google) showing unavailable exam pattern
            page.goto(f"{TEST_FRONTEND_URL}/company/Google")
            page.wait_for_selector("h1:has-text('Google')")
            page.click("button:has-text('Preparation Hub')")
            time.sleep(0.8)
            capture_screen(page, "12_company_details_unsupported_pattern_google_desktop_dark.png")

            # Viewport 2: Desktop (1440x900) - Light Mode
            print("\n  [Testing Viewport: Desktop 1440x900 - Light Mode]")
            ctx_desktop_light = browser.new_context(
                viewport={"width": 1440, "height": 900},
                color_scheme="light"
            )
            page_light = ctx_desktop_light.new_page()
            page_light.goto(f"{TEST_FRONTEND_URL}/login")
            page_light.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('theme', 'light');
                document.documentElement.classList.remove('dark');
            }}""")

            page_light.goto(f"{TEST_FRONTEND_URL}/company")
            page_light.wait_for_selector("h1:has-text('Company Preparation Hub')")
            time.sleep(1.0)
            capture_screen(page_light, "02_company_directory_desktop_light.png")

            page_light.goto(f"{TEST_FRONTEND_URL}/company/TCS")
            page_light.wait_for_selector("h1:has-text('TCS')")
            time.sleep(1.0)
            capture_screen(page_light, "07_company_details_tcs_overview_desktop_light.png")

            page_light.click("button:has-text('Preparation Hub')")
            time.sleep(0.8)
            capture_screen(page_light, "10_company_details_tcs_prep_hub_desktop_light.png")

            # Viewport 3: Laptop (1366x768) - Dark Mode
            print("\n  [Testing Viewport: Laptop 1366x768 - Dark Mode]")
            ctx_laptop_dark = browser.new_context(
                viewport={"width": 1366, "height": 768},
                color_scheme="dark"
            )
            page_laptop = ctx_laptop_dark.new_page()
            page_laptop.goto(f"{TEST_FRONTEND_URL}/login")
            page_laptop.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            page_laptop.goto(f"{TEST_FRONTEND_URL}/company")
            page_laptop.wait_for_selector("h1:has-text('Company Preparation Hub')")
            time.sleep(1.0)
            capture_screen(page_laptop, "03_company_directory_laptop_dark.png")

            # Viewport 4: Mobile (375x812) - Dark Mode
            print("\n  [Testing Viewport: Mobile 375x812 - Dark Mode]")
            ctx_mobile_dark = browser.new_context(
                viewport={"width": 375, "height": 812},
                color_scheme="dark",
                is_mobile=True
            )
            page_mobile = ctx_mobile_dark.new_page()
            page_mobile.goto(f"{TEST_FRONTEND_URL}/login")
            page_mobile.evaluate(f"""() => {{
                localStorage.setItem('token', '{token}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            page_mobile.goto(f"{TEST_FRONTEND_URL}/company")
            page_mobile.wait_for_selector("h1:has-text('Company Preparation Hub')")
            time.sleep(1.0)
            capture_screen(page_mobile, "04_company_directory_mobile_dark.png")

            page_mobile.goto(f"{TEST_FRONTEND_URL}/company/TCS")
            page_mobile.wait_for_selector("h1:has-text('TCS')")
            time.sleep(1.0)
            capture_screen(page_mobile, "13_company_details_tcs_mobile_dark.png")

            browser.close()

        print("\n[5/5] Visual verification completed successfully!")
        return 0

    finally:
        print("Cleaning up test processes...")
        backend_proc.terminate()
        try:
            backend_proc.wait(timeout=5)
        except Exception:
            backend_proc.kill()
        httpd.shutdown()
        mc.close()

if __name__ == "__main__":
    sys.exit(main())

