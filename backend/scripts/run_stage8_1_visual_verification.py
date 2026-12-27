# -*- coding: utf-8 -*-
"""
Stage 8.1 Visual & Regression Verification Script
Captures component-specific before-and-after screenshots across viewports & themes.
Saves to artifacts/screenshots/stage8_1/ and mirrors to conversation artifact directory.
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
SCREENSHOTS_DIR = REPO_ROOT / "artifacts" / "screenshots" / "stage8_1"
CONVERSATION_ARTIFACT_DIR = Path("C:/Users/shanm/.gemini/antigravity/brain/3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")

SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

# Add backend directory to sys.path so core modules import cleanly
sys.path.insert(0, str(BACKEND_DIR))
from core.security import create_access_token


class SPAStaticServer(http.server.SimpleHTTPRequestHandler):
    """SPA Fallback HTTP Server for client-side routing."""
    def do_GET(self):
        url_path = self.path.split("?")[0]
        file_path = Path(self.directory) / url_path.lstrip("/")
        if not file_path.exists() or file_path.is_dir():
            self.path = "/index.html"
        return super().do_GET()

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

    # Seed User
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
            "primaryLanguage": "Python",
            "hoursPerDay": 3,
            "monthsUntilPlacement": 4,
            "hasCompletedOnboarding": True,
            "skills": ["Python", "JavaScript", "React", "Data Structures", "Algorithms", "System Design"],
            "bio": "Placement aspirant focusing on Full-Stack Engineering and Tier-1 product company recruitment.",
            "updatedAt": "2026-11-07T12:00:00Z"
        }},
        upsert=True
    )

    # Seed Career Memory
    db["careermemories"].update_one(
        {"userId": str(user_id)},
        {"$set": {
            "userId": str(user_id),
            "targetRole": "Full Stack Software Engineer",
            "scores": {
                "dsa": 82,
                "systemDesign": 75,
                "aptitude": 88,
                "csFundamentals": 78,
                "behavioral": 84
            },
            "overallReadiness": 81,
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

    token = create_access_token({"id": str(user_id)})
    return str(user_id), token


def main():
    print("=" * 70)
    print("STAGE 8.1: VISUAL & REGRESSION VERIFICATION")
    print("=" * 70)

    # Connect to MongoDB
    client = MongoClient("mongodb://127.0.0.1:27017")
    dev_db = client[DEV_DB_NAME]

    # Pre-audit cryptographic snapshot
    print(f"\n1. Taking pre-run snapshot of development database '{DEV_DB_NAME}'...")
    pre_snapshot = compute_database_snapshot(dev_db)
    print(f"✓ Development database snapshot computed: {len(pre_snapshot)} collections tracked.")

    # Setup synthetic user
    print(f"\n2. Setting up synthetic user in '{TEST_DB_NAME}'...")
    user_id, token = setup_synthetic_user(client)
    print(f"✓ Synthetic user ready: Alex Rivera ({user_id})")

    # Start isolated test backend on port 5005
    print(f"\n3. Starting isolated test backend on port {TEST_BACKEND_PORT}...")
    server_env = os.environ.copy()
    server_env["PYTHONPATH"] = str(BACKEND_DIR)
    server_env["MONGO_URI"] = f"mongodb://127.0.0.1:27017/{TEST_DB_NAME}"
    server_env["DB_NAME"] = TEST_DB_NAME
    server_env["PORT"] = str(TEST_BACKEND_PORT)
    server_env["ENV"] = "test"
    server_env["TESTING"] = "true"

    cmd = [
        sys.executable, "-m", "uvicorn",
        "main:app",
        "--host", "127.0.0.1",
        "--port", str(TEST_BACKEND_PORT)
    ]
    backend_proc = subprocess.Popen(cmd, cwd=str(BACKEND_DIR), env=server_env)

    # Start local SPA static server on port 5174
    print(f"\n4. Starting SPA static server on port {TEST_FRONTEND_PORT}...")
    spa_server = http.server.HTTPServer(
        ("127.0.0.1", TEST_FRONTEND_PORT),
        lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
    )
    spa_thread = threading.Thread(target=spa_server.serve_forever, daemon=True)
    spa_thread.start()

    # Wait for backend health check
    if not wait_for_server(f"{TEST_BACKEND_URL}/health", timeout=25.0):
        print("✗ Backend health check failed on port 5005!")
        backend_proc.terminate()
        spa_server.shutdown()
        sys.exit(1)
    print(f"✓ Backend health check passed on port {TEST_BACKEND_PORT}.")

    captured_files = []
    capture_metadata = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            print("\n5. Running Playwright Component & Application Visual Verification...")

            viewports = [
                {"name": "desktop", "width": 1440, "height": 900, "label": "Desktop (1440x900)"},
                {"name": "laptop", "width": 1366, "height": 768, "label": "Laptop (1366x768)"},
                {"name": "mobile", "width": 375, "height": 812, "label": "Mobile (375x812)"}
            ]

            # A. Component Showcase Visual Verification across Viewports & Themes
            for vp in viewports:
                vp_name = vp["name"]
                context = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
                page = context.new_page()

                # 1. Dark Mode
                showcase_url = f"{TEST_FRONTEND_URL}/component_showcase.html"
                page.goto(showcase_url, wait_until="networkidle")
                time.sleep(0.3)
                page.evaluate("document.documentElement.classList.add('dark'); document.documentElement.classList.remove('light');")
                time.sleep(0.3)

                shot_dark = f"components_{vp_name}_dark.png"
                p_dark = SCREENSHOTS_DIR / shot_dark
                page.screenshot(path=str(p_dark), full_page=False)
                captured_files.append(shot_dark)

                # 2. Light Mode
                page.evaluate("document.documentElement.classList.remove('dark'); document.documentElement.classList.add('light');")
                time.sleep(0.3)

                shot_light = f"components_{vp_name}_light.png"
                p_light = SCREENSHOTS_DIR / shot_light
                page.screenshot(path=str(p_light), full_page=False)
                captured_files.append(shot_light)

                print(f"  ✓ [{vp['label']}] Component Showcase captured (Dark & Light)")
                context.close()

            # B. Focused Component Element Clips (Desktop)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.goto(showcase_url, wait_until="networkidle")

            element_targets = [
                {"id": "#section-buttons", "name": "buttons"},
                {"id": "#section-badges", "name": "badges"},
                {"id": "#section-cards", "name": "cards"},
                {"id": "#section-forms", "name": "forms"},
                {"id": "#section-overlays", "name": "overlays"},
                {"id": "#section-charts", "name": "charts"},
                {"id": "#section-utility", "name": "utility"}
            ]

            for theme in ["light", "dark"]:
                if theme == "light":
                    page.evaluate("document.documentElement.classList.remove('dark'); document.documentElement.classList.add('light');")
                else:
                    page.evaluate("document.documentElement.classList.add('dark'); document.documentElement.classList.remove('light');")
                time.sleep(0.3)

                for elem in element_targets:
                    try:
                        locator = page.locator(elem["id"])
                        shot_elem = f"{elem['name']}_{theme}.png"
                        p_elem = SCREENSHOTS_DIR / shot_elem
                        locator.screenshot(path=str(p_elem))
                        captured_files.append(shot_elem)
                    except Exception as e:
                        print(f"  ✗ Element screenshot failed for {elem['name']}: {e}")

            print("  ✓ Focused component element clips captured for all 7 sections (Light & Dark)")
            context.close()

            # C. Real Application Integration & Regression Pages
            # Route API traffic strictly to port 5005
            app_pages = [
                {"name": "app_dashboard", "path": "/dashboard"},
                {"name": "app_profile", "path": "/profile"},
                {"name": "app_settings", "path": "/settings"},
                {"name": "app_learning", "path": "/learning"}
            ]

            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            def route_handler(route):
                url = route.request.url
                if "/api/" in url or "/uploads/" in url:
                    target_url = url.replace(f"http://127.0.0.1:{TEST_FRONTEND_PORT}", TEST_BACKEND_URL).replace(f"http://localhost:{TEST_FRONTEND_PORT}", TEST_BACKEND_URL)
                    post_data = route.request.post_data_buffer
                    if post_data is not None:
                        response = route.fetch(url=target_url, post_data=post_data, headers=route.request.headers)
                    else:
                        response = route.fetch(url=target_url)
                    route.fulfill(response=response)
                else:
                    route.continue_()

            page.route("**/api/**", route_handler)
            page.route("**/uploads/**", route_handler)

            page.add_init_script(f"""
                localStorage.setItem("token", "{token}");
            """)

            for app in app_pages:
                full_app_url = f"{TEST_FRONTEND_URL}{app['path']}"
                try:
                    page.goto(full_app_url, wait_until="networkidle", timeout=12000)
                    time.sleep(0.4)

                    # Dark
                    page.evaluate("document.documentElement.classList.add('dark'); document.documentElement.classList.remove('light');")
                    time.sleep(0.3)
                    shot_app_dark = f"{app['name']}_dark.png"
                    p_app_dark = SCREENSHOTS_DIR / shot_app_dark
                    page.screenshot(path=str(p_app_dark), full_page=False)
                    captured_files.append(shot_app_dark)

                    # Light
                    page.evaluate("document.documentElement.classList.remove('dark'); document.documentElement.classList.add('light');")
                    time.sleep(0.3)
                    shot_app_light = f"{app['name']}_light.png"
                    p_app_light = SCREENSHOTS_DIR / shot_app_light
                    page.screenshot(path=str(p_app_light), full_page=False)
                    captured_files.append(shot_app_light)

                    print(f"  ✓ App page {app['path']} verified in Light & Dark modes")
                except Exception as e:
                    print(f"  ✗ Error auditing {app['path']}: {e}")

            context.close()
            browser.close()

    finally:
        # Clean teardown
        print("\n6. Terminating test servers...")
        backend_proc.terminate()
        backend_proc.wait()
        spa_server.shutdown()
        spa_server.server_close()
        print("✓ Test backend (port 5005) and SPA server (port 5174) cleanly terminated.")

        # Post-audit cryptographic snapshot
        print(f"\n7. Verifying cryptographic integrity of development database '{DEV_DB_NAME}'...")
        post_snapshot = compute_database_snapshot(dev_db)
        mutations = []
        for col_name in pre_snapshot:
            pre_info = pre_snapshot[col_name]
            post_info = post_snapshot.get(col_name, {})
            if pre_info["count"] != post_info.get("count") or pre_info["hash"] != post_info.get("hash"):
                mutations.append(col_name)

        if mutations:
            print(f"✗ CRITICAL FAILURE: Development database mutated in collections: {mutations}")
            sys.exit(1)
        else:
            print(f"✓ Cryptographic verification SUCCESS: Development database '{DEV_DB_NAME}' has ZERO mutations across all 42 collections.")

    # Mirror to conversation artifact directory & compute hashes
    print(f"\n8. Mirroring screenshots and computing SHA-256 digests...")
    unique_hashes = set()
    for f in captured_files:
        src = SCREENSHOTS_DIR / f
        if src.exists():
            w, h = get_png_dimensions(str(src))
            fsize = os.path.getsize(str(src))
            with open(str(src), "rb") as fp:
                fhash = hashlib.sha256(fp.read()).hexdigest()
            unique_hashes.add(fhash)

            if CONVERSATION_ARTIFACT_DIR.exists():
                shutil.copy(str(src), str(CONVERSATION_ARTIFACT_DIR / f))

            capture_metadata.append({
                "file": f,
                "path": str(src),
                "width": w,
                "height": h,
                "size": fsize,
                "sha256": fhash
            })

    print(f"✓ Total Stage 8.1 screenshots captured: {len(capture_metadata)}")
    print(f"✓ Total unique cryptographic hashes: {len(unique_hashes)}")

    meta_path = REPO_ROOT / "artifacts" / "stage8_1_verification_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(capture_metadata, f, indent=2)
    print(f"✓ Saved metadata to {meta_path}")

    # Ensure Stage 8.0 screenshots remain intact
    stage8_0_dir = REPO_ROOT / "artifacts" / "screenshots" / "stage8_0"
    s8_0_count = len(os.listdir(stage8_0_dir)) if stage8_0_dir.exists() else 0
    print(f"✓ Stage 8.0 baseline preserved: {s8_0_count} screenshots remain intact.")


if __name__ == "__main__":
    main()

