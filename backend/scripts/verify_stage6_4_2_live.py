import os
import sys
import time
import json
import subprocess
from pathlib import Path

root_dir = Path(__file__).resolve().parent.parent.parent
backend_dir = root_dir / "backend"
frontend_dir = root_dir / "frontend"
python_exe = sys.executable

print("=== STAGE 6.4.2 LIVE SERVER & PLAYWRIGHT VERIFICATION ===")

# 1. Environment prep
backend_env = os.environ.copy()
backend_env["PYTHONPATH"] = str(backend_dir)
backend_env["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"  # Strict safety: never write to interview_ai
backend_env["DB_NAME"] = "interview_ai_test"
backend_env["PORT"] = "5000"
backend_env["GOOGLE_CLIENT_ID"] = ""
backend_env["GOOGLE_CLIENT_SECRET"] = ""
backend_env["GOOGLE_REDIRECT_URI"] = "http://localhost:5173/api/auth/google/callback"

# Register a synthetic user directly in interview_ai_test for the live test
from pymongo import MongoClient
import bcrypt

sync_client = MongoClient("mongodb://127.0.0.1:27017")
test_db = sync_client["interview_ai_test"]

ts = int(time.time() * 1000)
synthetic_email = f"live.user.{ts}@example.com"
synthetic_pwd = "LivePassword123!"
hashed = bcrypt.hashpw(synthetic_pwd.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

test_db.users.delete_many({"email": {"$regex": "^live\\.user\\."}})
test_db.users.insert_one({
    "name": "Live Synthetic User",
    "email": synthetic_email,
    "password": hashed,
    "careerGoal": "Full Stack Engineer",
    "authProvider": "local",
    "isActive": True,
    "isDeactivated": False,
    "isSuspended": False
})
print(f"[Setup] Created live synthetic test user in interview_ai_test")

# 2. Spawn backend server
print("[Spawn] Starting FastAPI backend on http://127.0.0.1:5000...")
backend_proc = subprocess.Popen(
    [python_exe, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "5000"],
    cwd=str(backend_dir),
    env=backend_env
)

# 3. Spawn frontend Vite server
print("[Spawn] Starting Vite frontend on http://127.0.0.1:5173...")
frontend_proc = subprocess.Popen(
    ["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
    cwd=str(frontend_dir)
)

import urllib.request

def wait_for_url(url, timeout=25):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status in (200, 401, 404, 302):
                    return True
        except urllib.error.HTTPError as e:
            if e.code in (200, 401, 404, 302):
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False

def kill_proc(proc):
    if proc:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        except Exception:
            pass

try:
    print("[Wait] Waiting for backend (port 5000)...")
    if not wait_for_url("http://127.0.0.1:5000/api/auth/profile", timeout=20):
        raise RuntimeError("Backend failed to start on port 5000 within timeout")
    print("Backend is responding on port 5000.")

    print("[Wait] Waiting for Vite frontend (port 5173)...")
    if not wait_for_url("http://127.0.0.1:5173/login", timeout=25):
        raise RuntimeError("Vite frontend failed to start on port 5173 within timeout")
    print("Vite frontend is responding on port 5173.")

    # 4. Playwright Chromium Live Verification
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        recorded_network = []
        console_logs = []
        page_errors = []

        page.on("request", lambda req: recorded_network.append(("REQ", req.method, req.url)))
        page.on("response", lambda res: recorded_network.append(("RES", str(res.status), res.url)))
        page.on("console", lambda msg: console_logs.append(f"[{msg.type}] {msg.text}"))
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        print("[Browser] Navigating to http://localhost:5173/login...")
        page.goto("http://localhost:5173/login", wait_until="networkidle")

        # Check page title and structure
        title = page.title()
        print(f"[Browser] Page Title: '{title}'")
        assert "InterviewPilot" in title or "Login" in title or len(title) > 0

        # Test A: Wrong Password Login
        print("[Browser] Testing login with incorrect password...")
        page.fill('input[type="email"]', synthetic_email)
        page.fill('input[type="password"]', "WrongPassword999!")
        page.click('button[type="submit"]')
        
        # Wait for error alert to appear
        time.sleep(1.0)
        page.wait_for_selector('text=Invalid email or password', timeout=5000)
        print("[Browser] Confirmed: UI displays 'Invalid email or password' on incorrect password.")

        # Inspect network request for login
        login_reqs = [url for kind, m, url in recorded_network if kind == "REQ" and "/api/auth/login" in url]
        print(f"[Browser] Outgoing login request URL: {login_reqs[-1]}")
        assert "http://localhost:5173/api/auth/login" in login_reqs[-1], "Request must be on port 5173 (Vite proxy)!"
        assert not any("localhost:5000" in u for kind, _, u in recorded_network), "Browser must NEVER call port 5000 directly!"

        # Test B: Valid Login
        print("[Browser] Testing login with valid credentials...")
        page.fill('input[type="password"]', synthetic_pwd)
        page.click('button[type="submit"]')

        # Wait for dashboard redirect
        page.wait_for_url("**/dashboard", timeout=10000)
        current_url = page.url
        print(f"[Browser] URL after successful login: {current_url}")
        assert "dashboard" in current_url

        # Test C: Google Button Click when unconfigured
        print("[Browser] Navigating back to /login to test Google button...")
        page.goto("http://localhost:5173/login", wait_until="networkidle")

        # Find Google button
        google_btn = page.locator('button:has-text("Google"), button:has-text("Continue with Google")')
        assert google_btn.is_visible(), "Google login button must be visible"

        print("[Browser] Clicking 'Continue with Google'...")
        google_btn.click()

        # Browser navigates to http://localhost:5173/api/auth/google
        # Vite proxies to port 5000
        # Backend 302 redirects back to http://localhost:5173/login?error=google_not_configured
        time.sleep(2.0)
        final_url = page.url
        print(f"[Browser] Final URL after Google click: {final_url}")
        assert "error=google_not_configured" in final_url, f"Expected error=google_not_configured in URL, got {final_url}"

        # Confirm UI notification rendered
        page.wait_for_selector('text=Google Sign-In is not configured on this server', timeout=5000)
        print("[Browser] Confirmed: UI clearly shows Google unconfigured notice.")

        # Confirm email and password inputs remain visible and operable
        assert page.is_visible('input[type="email"]'), "Email input must remain available"
        assert page.is_visible('input[type="password"]'), "Password input must remain available"
        print("[Browser] Confirmed: Email/password form remains fully available.")

        # Test D: Check Favicon
        favicon_res = page.evaluate("""async () => {
            try {
                const res = await fetch('/favicon.svg');
                return { status: res.status, ok: res.ok };
            } catch (e) {
                return { error: e.message };
            }
        }""")
        print(f"[Browser] Favicon fetch result: {favicon_res}")
        assert favicon_res.get("status") == 200, "Favicon must return 200 OK"

        browser.close()
        print("[Browser] Playwright live tests completed with 100% SUCCESS!")

finally:
    print("[Teardown] Shutting down backend and frontend subprocesses...")
    kill_proc(backend_proc)
    kill_proc(frontend_proc)

    # Clean up synthetic live user
    test_db.users.delete_many({"email": synthetic_email})
    print("[Teardown] Cleaned up live synthetic test account from interview_ai_test.")

print("=== ALL STAGE 6.4.2 LIVE CHECKS PASSED ===")
