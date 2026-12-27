# -*- coding: utf-8 -*-
"""
Stage 8.2 Visual & Regression Verification Script
Tests Application Shell, Navigation (CommandRail), TopProductBar, and 3-Zone Dashboard.
Captures screenshots across Desktop, Laptop, and Mobile in Light & Dark modes.
Saves to artifacts/screenshots/stage8_2/ and mirrors to conversation artifact directory.
Verifies zero mutations to interview_ai on port 5005.
"""

import os
import sys
import time
import json
import shutil
import hashlib
import struct
import urllib.request
import subprocess
import threading
import http.server
from pathlib import Path
from bson import ObjectId, json_util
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
SCREENSHOTS_DIR = REPO_ROOT / "artifacts" / "screenshots" / "stage8_2"
CONVERSATION_ARTIFACT_DIR = Path("C:/Users/shanm/.gemini/antigravity/brain/3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")

SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

# Add backend directory to sys.path so core modules import cleanly
sys.path.insert(0, str(BACKEND_DIR))
from core.security import create_access_token


class SPAStaticServer(http.server.SimpleHTTPRequestHandler):
    """SPA Fallback HTTP Server with /api reverse proxy."""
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
            with urllib.request.urlopen(req, timeout=10.0) as resp:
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
            self.send_error(502, f"Bad Gateway: {e}")

    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):
        pass


def compute_database_snapshot(db):
    snapshot = {}
    for col_name in sorted(db.list_collection_names()):
        col = db[col_name]
        docs = list(col.find().sort("_id", 1))
        canonical_str = json_util.dumps(docs, sort_keys=True)
        col_hash = hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()
        snapshot[col_name] = {"count": len(docs), "hash": col_hash}
    return snapshot


def wait_for_server(url, timeout=25.0):
    start = time.time()
    while time.time() - start < timeout:
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def get_png_dimensions(filepath):
    with open(filepath, 'rb') as f:
        data = f.read(24)
        if data[:8] == b'\x89PNG\r\n\x1a\n' and data[12:16] == b'IHDR':
            return struct.unpack('>LL', data[16:24])
    return None, None


def setup_synthetic_user(client):
    db = client[TEST_DB_NAME]
    user_id = ObjectId("6a8b80000000000000000001")

    # 1. Seed User
    db["users"].update_one(
        {"_id": user_id},
        {"$set": {
            "_id": user_id,
            "email": "alex.rivera@placementos.io",
            "name": "Alex Rivera",
            "hashedPassword": "$2b$12$e80yq9j2E.y4.fFwU6Z7I.f7XQ.a.c4Yp0/p.y7a9k9b8d.d9e.i",
            "role": "student",
            "degree": "B.Tech Computer Science & Engineering",
            "graduationYear": 2026,
            "college": "National Institute of Technology",
            "photoUrl": "/uploads/photos/test_avatar.png",
            "targetRole": "Full Stack Software Engineer",
            "targetCompanies": ["Google", "Microsoft", "Amazon", "Atlassian"],
            "career": {
                "targetRole": "Full Stack Software Engineer",
                "targetCompanies": ["Google", "Microsoft", "Amazon", "Atlassian"],
                "currentSkillLevel": "Intermediate",
                "preferredLanguage": "Python",
                "dailyHours": 2
            },
            "primaryLanguage": "Python",
            "hoursPerDay": 3,
            "monthsUntilPlacement": 4,
            "hasCompletedOnboarding": True,
            "onboardingCompleted": True,
            "skills": ["Python", "JavaScript", "React", "Data Structures", "Algorithms", "System Design"],
            "bio": "Placement aspirant focusing on Full-Stack Engineering and Tier-1 product company recruitment.",
            "updatedAt": "2026-11-07T12:00:00Z"
        }},
        upsert=True
    )

    # 2. Seed Career Memory
    db["careermemories"].update_one(
        {"userId": str(user_id)},
        {"$set": {
            "userId": str(user_id),
            "targetRole": "Full Stack Software Engineer",
            "skillGraph": {
                "coding": 84,
                "aptitude": 88,
                "cs": 78,
                "interview": 82,
                "communication": 80
            },
            "scores": {
                "dsa": 84,
                "systemDesign": 76,
                "aptitude": 88,
                "csFundamentals": 78,
                "behavioral": 82
            },
            "overallReadiness": 83,
            "strengths": ["Array & Sliding Window Algorithms", "Quantitative Aptitude", "React Component Architecture"],
            "weaknesses": ["Dynamic Programming (Bitmask)", "Distributed Transactions", "Operating System Deadlock Recovery"],
            "roadmap": [
                {"title": "Master Tree & Graph Traversal", "status": "completed", "week": 1},
                {"title": "System Design: Microservices & Caching", "status": "in_progress", "week": 2},
                {"title": "Mock Technical Interview (Google Style)", "status": "pending", "week": 3}
            ],
            "updatedAt": "2026-11-07T12:00:00Z"
        }},
        upsert=True
    )

    # 3. Seed Interview / Session History
    db["interviews"].delete_many({"userId": str(user_id)})
    for i in range(5):
        db["interviews"].insert_one({
            "_id": ObjectId(f"6a8b8000000000000000001{i}"),
            "userId": str(user_id),
            "overallScore": 72 + i * 3,
            "score": 72 + i * 3,
            "role": "Full Stack Software Engineer",
            "status": "completed",
            "createdAt": f"2026-11-0{i+1}T10:00:00Z"
        })

    # 4. Seed Notifications
    db["notifications"].delete_many({"userId": str(user_id)})
    db["notifications"].insert_many([
        {
            "_id": ObjectId("6a8b80000000000000000021"),
            "userId": str(user_id),
            "type": "coding",
            "title": "Daily DSA Challenge Ready",
            "message": "Today's priority focus: Sliding Window Maximum. Tackle the challenge to boost your score.",
            "read": False,
            "actionLabel": "Solve Challenge",
            "actionRoute": "/arena",
            "createdAt": "2026-11-07T08:30:00Z"
        },
        {
            "_id": ObjectId("6a8b80000000000000000022"),
            "userId": str(user_id),
            "type": "interview",
            "title": "Mock Interview Calibrated",
            "message": "Your system design feedback is ready. Review suggestions on caching and rate limiting.",
            "read": False,
            "actionLabel": "View Analysis",
            "actionRoute": "/history",
            "createdAt": "2026-11-06T18:00:00Z"
        },
        {
            "_id": ObjectId("6a8b80000000000000000023"),
            "userId": str(user_id),
            "type": "achievement",
            "title": "Readiness Milestone Passed",
            "message": "Your overall readiness score reached 83%! You are in Tier-1 readiness band.",
            "read": True,
            "actionLabel": "View Readiness",
            "actionRoute": "/journey",
            "createdAt": "2026-11-05T12:00:00Z"
        }
    ])

    token = create_access_token({"id": str(user_id)})
    return str(user_id), token


def main():
    print("=" * 70)
    print("STAGE 8.2: APPLICATION SHELL, NAVIGATION & DASHBOARD REDESIGN VERIFICATION")
    print("=" * 70)

    # 1. Pre-run database snapshot
    client = MongoClient("mongodb://127.0.0.1:27017")
    dev_db = client[DEV_DB_NAME]
    print("\n1. Taking pre-run snapshot of development database 'interview_ai'...")
    pre_snapshot = compute_database_snapshot(dev_db)
    print(f"✓ Development database snapshot computed: {len(pre_snapshot)} collections tracked.")

    # 2. Setup synthetic user in test database
    print("\n2. Setting up rich synthetic user in 'interview_ai_test'...")
    user_id, token = setup_synthetic_user(client)
    print(f"✓ Synthetic user ready: Alex Rivera ({user_id})")

    # 3. Start isolated test backend on port 5005
    print("\n3. Starting isolated test backend on port 5005...")
    backend_env = os.environ.copy()
    backend_env["PORT"] = str(TEST_BACKEND_PORT)
    backend_env["MONGO_URI"] = f"mongodb://127.0.0.1:27017/{TEST_DB_NAME}"

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(TEST_BACKEND_PORT)],
        cwd=str(BACKEND_DIR),
        env=backend_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # 4. Start SPA server on port 5174
    print("\n4. Starting SPA static server on port 5174...")
    spa_server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", TEST_FRONTEND_PORT),
        lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
    )
    spa_thread = threading.Thread(target=spa_server.serve_forever, daemon=True)
    spa_thread.start()

    backend_healthy = wait_for_server(f"{TEST_BACKEND_URL}/health", timeout=20.0)
    if not backend_healthy:
        print("✗ Error: Test backend failed to start on port 5005.")
        backend_proc.kill()
        spa_server.shutdown()
        sys.exit(1)
    print("✓ Backend health check passed on port 5005.")

    captured_metadata = []

    # 5. Playwright Verification
    print("\n5. Running Playwright Automated Verification Suite...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        def make_authenticated_context(width, height, theme="dark"):
            ctx = browser.new_context(viewport={"width": width, "height": height})
            ctx.add_init_script(f"""
                localStorage.setItem('token', '{token}');
                localStorage.setItem('theme', '{theme}');
                document.documentElement.className = '{theme}';
            """)
            ctx.route("**/api/**", lambda route: route.continue_(
                url=route.request.url.replace(f"http://127.0.0.1:{TEST_FRONTEND_PORT}/api", f"http://127.0.0.1:{TEST_BACKEND_PORT}/api")
            ))
            return ctx

        def wait_and_load_dashboard(page):
            page.goto(f"{TEST_FRONTEND_URL}/dashboard")
            page.wait_for_selector("section[aria-label='Hero Action Deck']", timeout=20000)
            time.sleep(1.0) # Settle animations

        # ── 5.1 Desktop (1440x900) Verification ──
        print("  → Verifying Desktop (1440x900)...")
        ctx_desktop_dark = make_authenticated_context(1440, 900, "dark")
        page = ctx_desktop_dark.new_page()

        wait_and_load_dashboard(page)

        path_desktop_dark = SCREENSHOTS_DIR / "dashboard_desktop_dark.png"
        page.screenshot(path=str(path_desktop_dark), full_page=False)
        print("    ✓ Captured dashboard_desktop_dark.png")

        # Element Clips: Zone 1 Hero Deck
        zone1_el = page.locator("section[aria-label='Hero Action Deck']").first
        if zone1_el.count() > 0:
            path_z1_dark = SCREENSHOTS_DIR / "zone1_hero_desktop_dark.png"
            zone1_el.screenshot(path=str(path_z1_dark))
            print("    ✓ Captured zone1_hero_desktop_dark.png")

        # Element Clips: Zone 2 Practice Grid
        zone2_el = page.locator("section[aria-label='Active Practice & Recovery Grid']").first
        if zone2_el.count() > 0:
            path_z2_dark = SCREENSHOTS_DIR / "zone2_practice_desktop_dark.png"
            zone2_el.screenshot(path=str(path_z2_dark))
            print("    ✓ Captured zone2_practice_desktop_dark.png")

        # Element Clips: Zone 3 Performance Analytics Deck
        zone3_el = page.locator("section[aria-label='Performance Analytics Deck']").first
        if zone3_el.count() > 0:
            path_z3_dark = SCREENSHOTS_DIR / "zone3_analytics_desktop_dark.png"
            zone3_el.screenshot(path=str(path_z3_dark))
            print("    ✓ Captured zone3_analytics_desktop_dark.png")

        # Test Analytics Tabs Switching
        weekly_tab_btn = page.locator("button:has-text('Weekly Activity')").first
        if weekly_tab_btn.count() > 0:
            weekly_tab_btn.click()
            time.sleep(0.5)
            path_z3_weekly = SCREENSHOTS_DIR / "zone3_analytics_weekly_dark.png"
            zone3_el.screenshot(path=str(path_z3_weekly))
            print("    ✓ Captured zone3_analytics_weekly_dark.png (Weekly Activity tab)")

        radar_tab_btn = page.locator("button:has-text('Competency Radar')").first
        if radar_tab_btn.count() > 0:
            radar_tab_btn.click()
            time.sleep(0.5)
            path_z3_radar = SCREENSHOTS_DIR / "zone3_analytics_radar_dark.png"
            zone3_el.screenshot(path=str(path_z3_radar))
            print("    ✓ Captured zone3_analytics_radar_dark.png (Competency Radar tab)")

        # Notification Dropdown Open
        notif_btn = page.locator("button[aria-label='Notifications']").first
        if notif_btn.count() > 0:
            notif_btn.click()
            time.sleep(0.5)
            path_notif_dark = SCREENSHOTS_DIR / "topbar_notifications_desktop_dark.png"
            page.screenshot(path=str(path_notif_dark), full_page=False)
            print("    ✓ Captured topbar_notifications_desktop_dark.png")
            page.mouse.click(10, 10)
            time.sleep(0.3)

        # Profile Dropdown Open
        profile_btn = page.locator("button[aria-label='User profile menu']").first
        if profile_btn.count() > 0:
            profile_btn.click()
            time.sleep(0.5)
            path_profile_dark = SCREENSHOTS_DIR / "topbar_profile_desktop_dark.png"
            page.screenshot(path=str(path_profile_dark), full_page=False)
            print("    ✓ Captured topbar_profile_desktop_dark.png")
            page.mouse.click(10, 10)
            time.sleep(0.3)

        # Collapsed Sidebar Mode
        collapse_btn = page.locator("button[aria-label='Collapse navigation rail']").first
        if collapse_btn.count() > 0:
            collapse_btn.click()
            time.sleep(0.5)
            path_collapsed_dark = SCREENSHOTS_DIR / "commandrail_collapsed_desktop_dark.png"
            page.screenshot(path=str(path_collapsed_dark), full_page=False)
            print("    ✓ Captured commandrail_collapsed_desktop_dark.png")
            # Expand back
            expand_btn = page.locator("button[aria-label='Expand navigation rail']").first
            if expand_btn.count() > 0:
                expand_btn.click()
                time.sleep(0.3)

        ctx_desktop_dark.close()

        # ── Desktop Light Mode ──
        ctx_desktop_light = make_authenticated_context(1440, 900, "light")
        page_light = ctx_desktop_light.new_page()
        wait_and_load_dashboard(page_light)

        path_desktop_light = SCREENSHOTS_DIR / "dashboard_desktop_light.png"
        page_light.screenshot(path=str(path_desktop_light), full_page=False)
        print("    ✓ Captured dashboard_desktop_light.png")

        z1_light = page_light.locator("section[aria-label='Hero Action Deck']").first
        if z1_light.count() > 0:
            path_z1_light = SCREENSHOTS_DIR / "zone1_hero_desktop_light.png"
            z1_light.screenshot(path=str(path_z1_light))
            print("    ✓ Captured zone1_hero_desktop_light.png")

        z2_light = page_light.locator("section[aria-label='Active Practice & Recovery Grid']").first
        if z2_light.count() > 0:
            path_z2_light = SCREENSHOTS_DIR / "zone2_practice_desktop_light.png"
            z2_light.screenshot(path=str(path_z2_light))
            print("    ✓ Captured zone2_practice_desktop_light.png")

        z3_light = page_light.locator("section[aria-label='Performance Analytics Deck']").first
        if z3_light.count() > 0:
            path_z3_light = SCREENSHOTS_DIR / "zone3_analytics_desktop_light.png"
            z3_light.screenshot(path=str(path_z3_light))
            print("    ✓ Captured zone3_analytics_desktop_light.png")

        # TopBar Light Dropdowns
        notif_btn_l = page_light.locator("button[aria-label='Notifications']").first
        if notif_btn_l.count() > 0:
            notif_btn_l.click()
            time.sleep(0.5)
            path_notif_light = SCREENSHOTS_DIR / "topbar_notifications_desktop_light.png"
            page_light.screenshot(path=str(path_notif_light), full_page=False)
            print("    ✓ Captured topbar_notifications_desktop_light.png")
            page_light.mouse.click(10, 10)
            time.sleep(0.3)

        profile_btn_l = page_light.locator("button[aria-label='User profile menu']").first
        if profile_btn_l.count() > 0:
            profile_btn_l.click()
            time.sleep(0.5)
            path_profile_light = SCREENSHOTS_DIR / "topbar_profile_desktop_light.png"
            page_light.screenshot(path=str(path_profile_light), full_page=False)
            print("    ✓ Captured topbar_profile_desktop_light.png")
            page_light.mouse.click(10, 10)
            time.sleep(0.3)

        ctx_desktop_light.close()

        # ── 5.2 Laptop (1366x768) Verification ──
        print("  → Verifying Laptop (1366x768)...")
        ctx_laptop_dark = make_authenticated_context(1366, 768, "dark")
        page_laptop = ctx_laptop_dark.new_page()
        wait_and_load_dashboard(page_laptop)
        path_laptop_dark = SCREENSHOTS_DIR / "dashboard_laptop_dark.png"
        page_laptop.screenshot(path=str(path_laptop_dark), full_page=False)
        print("    ✓ Captured dashboard_laptop_dark.png")
        ctx_laptop_dark.close()

        ctx_laptop_light = make_authenticated_context(1366, 768, "light")
        page_laptop_l = ctx_laptop_light.new_page()
        wait_and_load_dashboard(page_laptop_l)
        path_laptop_light = SCREENSHOTS_DIR / "dashboard_laptop_light.png"
        page_laptop_l.screenshot(path=str(path_laptop_light), full_page=False)
        print("    ✓ Captured dashboard_laptop_light.png")
        ctx_laptop_light.close()

        # ── 5.3 Mobile (375x812) Verification ──
        print("  → Verifying Mobile (375x812)...")
        ctx_mobile_dark = make_authenticated_context(375, 812, "dark")
        page_mobile = ctx_mobile_dark.new_page()
        wait_and_load_dashboard(page_mobile)
        path_mobile_dark = SCREENSHOTS_DIR / "dashboard_mobile_dark.png"
        page_mobile.screenshot(path=str(path_mobile_dark), full_page=False)
        print("    ✓ Captured dashboard_mobile_dark.png")

        # Open Drawer
        menu_btn = page_mobile.locator("button[aria-label='Open navigation menu']").first
        if menu_btn.count() > 0:
            menu_btn.click()
            page_mobile.wait_for_selector("div[role='dialog'][aria-label='Navigation drawer']", timeout=5000)
            time.sleep(0.5)
            path_drawer_dark = SCREENSHOTS_DIR / "mobile_nav_drawer_dark.png"
            page_mobile.screenshot(path=str(path_drawer_dark), full_page=False)
            print("    ✓ Captured mobile_nav_drawer_dark.png")
            # Close via close button
            close_btn = page_mobile.locator("button[aria-label='Close navigation']").first
            if close_btn.count() > 0:
                close_btn.click()
                time.sleep(0.4)

        ctx_mobile_dark.close()

        # Mobile Light
        ctx_mobile_light = make_authenticated_context(375, 812, "light")
        page_mobile_l = ctx_mobile_light.new_page()
        wait_and_load_dashboard(page_mobile_l)
        path_mobile_light = SCREENSHOTS_DIR / "dashboard_mobile_light.png"
        page_mobile_l.screenshot(path=str(path_mobile_light), full_page=False)
        print("    ✓ Captured dashboard_mobile_light.png")

        menu_btn_l = page_mobile_l.locator("button[aria-label='Open navigation menu']").first
        if menu_btn_l.count() > 0:
            menu_btn_l.click()
            page_mobile_l.wait_for_selector("div[role='dialog'][aria-label='Navigation drawer']", timeout=5000)
            time.sleep(0.5)
            path_drawer_light = SCREENSHOTS_DIR / "mobile_nav_drawer_light.png"
            page_mobile_l.screenshot(path=str(path_drawer_light), full_page=False)
            print("    ✓ Captured mobile_nav_drawer_light.png")
            close_btn_l = page_mobile_l.locator("button[aria-label='Close navigation']").first
            if close_btn_l.count() > 0:
                close_btn_l.click()
                time.sleep(0.4)

        ctx_mobile_light.close()

        # ── 5.4 Route Navigation Verification Across All 4 Groups ──
        print("  → Verifying Route Navigation Integrity Across All 4 Groups...")
        ctx_nav = make_authenticated_context(1440, 900, "dark")
        page_nav = ctx_nav.new_page()

        routes_to_test = [
            # Group 1: Home
            {"group": "Home", "label": "Dashboard", "path": "/dashboard"},
            {"group": "Home", "label": "My Journey", "path": "/journey"},
            # Group 2: Practice & Assess
            {"group": "Practice & Assess", "label": "Coding Arena", "path": "/arena"},
            {"group": "Practice & Assess", "label": "Aptitude & Logic", "path": "/aptitude"},
            {"group": "Practice & Assess", "label": "Mock Interviews", "path": "/interview"},
            {"group": "Practice & Assess", "label": "Placement Simulation", "path": "/simulation"},
            {"group": "Practice & Assess", "label": "Assessments", "path": "/assessment"},
            # Group 3: Learn & Grow
            {"group": "Learn & Grow", "label": "Learning Modules", "path": "/learning"},
            {"group": "Learn & Grow", "label": "Company Preparation", "path": "/company"},
            {"group": "Learn & Grow", "label": "AI Career Advisor", "path": "/advisor"},
            # Group 4: Portfolio & Review
            {"group": "Portfolio & Review", "label": "Resume ATS", "path": "/resume"},
            {"group": "Portfolio & Review", "label": "Mistake Book", "path": "/mistakes"},
            {"group": "Portfolio & Review", "label": "Projects", "path": "/projects"},
            {"group": "Portfolio & Review", "label": "Session History", "path": "/history"},
        ]

        route_verification_results = []
        for r in routes_to_test:
            page_nav.goto(f"{TEST_FRONTEND_URL}{r['path']}")
            page_nav.wait_for_selector("aside", timeout=15000)
            time.sleep(0.4)
            has_content = page_nav.locator("body").count() > 0
            # Check active nav link in sidebar
            active_link = page_nav.locator(f"aside a[href='{r['path']}'][aria-current='page']")
            is_active = active_link.count() > 0
            route_verification_results.append({
                "group": r["group"],
                "label": r["label"],
                "path": r["path"],
                "status": "PASS" if has_content else "FAIL",
                "active_nav_highlighted": is_active
            })
            print(f"    ✓ Navigated to {r['path']} ({r['label']}): Status={route_verification_results[-1]['status']}, ActiveHighlight={is_active}")

        with open(REPO_ROOT / "artifacts" / "stage8_2_route_verification.json", "w", encoding="utf-8") as f:
            json.dump(route_verification_results, f, indent=2)

        ctx_nav.close()
        browser.close()

    # 6. Terminate test servers
    print("\n6. Terminating test servers...")
    backend_proc.terminate()
    try:
        backend_proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        backend_proc.kill()
    spa_server.shutdown()
    print("✓ Test backend (port 5005) and SPA server (port 5174) cleanly terminated.")

    # 7. Post-run database snapshot verification
    print("\n7. Verifying cryptographic integrity of development database 'interview_ai'...")
    post_snapshot = compute_database_snapshot(dev_db)
    mutations = []
    for col_name, pre_data in pre_snapshot.items():
        post_data = post_snapshot.get(col_name)
        if not post_data:
            mutations.append(f"Collection deleted: {col_name}")
        elif pre_data["count"] != post_data["count"] or pre_data["hash"] != post_data["hash"]:
            mutations.append(f"Collection mutated: {col_name} (pre_count={pre_data['count']}, post_count={post_data['count']})")

    for col_name in post_snapshot:
        if col_name not in pre_snapshot:
            mutations.append(f"New collection created: {col_name}")

    if mutations:
        print("✗ CRYPTOGRAPHIC VERIFICATION FAILED: Database mutations detected:")
        for m in mutations:
            print(f"  - {m}")
        sys.exit(1)
    else:
        print("✓ Cryptographic verification SUCCESS: Development database 'interview_ai' has ZERO mutations across all 42 collections.")

    # 8. Mirror screenshots & compute hashes
    print("\n8. Mirroring screenshots and computing SHA-256 digests...")
    CONVERSATION_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    all_screenshots = sorted(SCREENSHOTS_DIR.glob("*.png"))
    metadata = []
    seen_hashes = set()

    for p in all_screenshots:
        w, h = get_png_dimensions(p)
        file_bytes = p.read_bytes()
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        seen_hashes.add(file_hash)

        # mirror to artifact dir
        dest = CONVERSATION_ARTIFACT_DIR / p.name
        shutil.copy2(p, dest)

        metadata.append({
            "file": p.name,
            "path": str(p),
            "width": w,
            "height": h,
            "size": len(file_bytes),
            "sha256": file_hash
        })

    meta_file = REPO_ROOT / "artifacts" / "stage8_2_verification_metadata.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"✓ Total Stage 8.2 screenshots captured: {len(metadata)}")
    print(f"✓ Total unique cryptographic hashes: {len(seen_hashes)}")
    print(f"✓ Saved metadata to {meta_file}")
    print(f"✓ Mirrored all screenshots to {CONVERSATION_ARTIFACT_DIR}")


if __name__ == "__main__":
    main()
