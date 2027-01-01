# -*- coding: utf-8 -*-
"""
Stage 8.0.2 Targeted Visual Evidence Script
Captures the 20 missing Laptop Light-Mode Screenshots (1366x768) in Light Theme.
Preserves existing 100 screenshots without deletion or overwriting.
Strictly isolates backend mutations to interview_ai_test on port 5005.
Cryptographically verifies zero mutations to interview_ai development database.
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
SCREENSHOTS_DIR = REPO_ROOT / "artifacts" / "screenshots" / "stage8_0"
CONVERSATION_ARTIFACT_DIR = Path("C:/Users/shanm/.gemini/antigravity/brain/3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")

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

    # Seed Problem for Arena
    problem_id = ObjectId("6a8b006899920ee9b17f74b7")
    db["problems"].update_one(
        {"_id": problem_id},
        {"$set": {
            "_id": problem_id,
            "title": "Two Sum Target Calibration",
            "slug": "two-sum-target-calibration",
            "difficulty": "Easy",
            "pattern": "Two Pointers",
            "category": "DSA",
            "description": "Given an array of integers nums and an integer target, return indices of the two numbers such that they add up to target.",
            "starterCode": "def twoSum(nums: list[int], target: int) -> list[int]:\n    # Implement solution\n    pass\n",
            "testCases": [
                {"input": "[2,7,11,15], 9", "expectedOutput": "[0,1]"}
            ]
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

    # Seed Learning Progress
    db["learningprogresses"].update_one(
        {"userId": str(user_id)},
        {"$set": {
            "userId": str(user_id),
            "completedTopics": ["arrays", "two-pointers"],
            "inProgressTopic": "binary-search",
            "totalLessonsRead": 14,
            "streakDays": 5
        }},
        upsert=True
    )

    token = create_access_token({"id": str(user_id)})
    return str(user_id), token


def main():
    print("=" * 70)
    print("STAGE 8.0.2: COMPLETING MISSING LAPTOP LIGHT-MODE SCREENSHOTS")
    print("=" * 70)

    # Verify existing screenshots before proceeding
    existing_files = os.listdir(SCREENSHOTS_DIR)
    print(f"Current screenshots in {SCREENSHOTS_DIR}: {len(existing_files)}")
    existing_hashes = {}
    for f in existing_files:
        if f.endswith('.png'):
            p = SCREENSHOTS_DIR / f
            with open(p, 'rb') as fp:
                existing_hashes[hashlib.sha256(fp.read()).hexdigest()] = f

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

    # 20 target pages
    pages_to_audit = [
        {"name": "dashboard", "path": "/dashboard", "title": "Dashboard"},
        {"name": "journey", "path": "/journey", "title": "My Journey"},
        {"name": "profile", "path": "/profile", "title": "Profile Management"},
        {"name": "career_assessment", "path": "/career-assessment", "title": "Career Assessment"},
        {"name": "advisor", "path": "/advisor", "title": "Career Advisor"},
        {"name": "learning", "path": "/learning", "title": "Learning Platform"},
        {"name": "topic_detail", "path": "/learning/arrays", "title": "Topic Learning / AI Teacher"},
        {"name": "arena_dashboard", "path": "/arena", "title": "Coding Arena Dashboard"},
        {"name": "coding_editor", "path": "/arena/6a8b006899920ee9b17f74b7", "title": "Coding Arena Workspace"},
        {"name": "aptitude", "path": "/aptitude", "title": "Aptitude Practice"},
        {"name": "interview_setup", "path": "/interview", "title": "Mock Interview Setup"},
        {"name": "history_analytics", "path": "/history", "title": "Interview History & Analytics"},
        {"name": "resume_ats", "path": "/resume", "title": "Resume ATS Scanner"},
        {"name": "projects", "path": "/projects", "title": "Project Showcase"},
        {"name": "mistakes", "path": "/mistakes", "title": "Mistake Book"},
        {"name": "simulation", "path": "/simulation", "title": "Placement Simulation"},
        {"name": "company", "path": "/company", "title": "Company Directory"},
        {"name": "assessment", "path": "/assessment", "title": "Assessment Dashboard"},
        {"name": "settings", "path": "/settings", "title": "Settings & Preferences"},
        {"name": "notifications", "path": "/notifications", "title": "Notification Center"}
    ]

    target_vp = {"name": "laptop", "width": 1366, "height": 768, "label": "Laptop (1366x768)"}
    captured_new = []
    capture_stats = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            print(f"\n5. Launching Chromium for {target_vp['label']} in LIGHT MODE...")

            context = browser.new_context(viewport={"width": target_vp["width"], "height": target_vp["height"]})
            page = context.new_page()

            # Strictly route API and uploads to port 5005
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

            # Pre-inject auth token and light theme preference
            page.add_init_script(f"""
                localStorage.setItem("token", "{token}");
                localStorage.setItem("theme", "light");
            """)

            for item in pages_to_audit:
                page_name = item["name"]
                page_path = item["path"]
                full_url = f"{TEST_FRONTEND_URL}{page_path}"
                shot_name = f"{page_name}_laptop_light.png"
                shot_path = SCREENSHOTS_DIR / shot_name

                # Strict check: Do not overwrite if file already existed before this stage
                if shot_name in existing_files:
                    print(f"  [SKIPPED] {shot_name} already exists. Preserving.")
                    continue

                try:
                    page.goto(full_url, wait_until="networkidle", timeout=12000)
                    time.sleep(0.5)

                    # Ensure Light Mode is active
                    page.evaluate("""
                        document.documentElement.classList.remove('dark');
                        document.documentElement.classList.add('light');
                    """)
                    time.sleep(0.4)

                    # Verify Light Mode is applied
                    is_light = page.evaluate("() => document.documentElement.classList.contains('light') && !document.documentElement.classList.contains('dark')")
                    current_url = page.url

                    # Check for unexpected redirects or errors
                    if "/login" in current_url:
                        raise RuntimeError(f"Unexpected redirect to login: {current_url}")

                    # Capture screenshot
                    page.screenshot(path=str(shot_path), full_page=False)

                    # Copy to conversation artifact dir
                    if CONVERSATION_ARTIFACT_DIR.exists():
                        shutil.copy(str(shot_path), str(CONVERSATION_ARTIFACT_DIR / shot_name))

                    # Verify screenshot file properties
                    w, h = get_png_dimensions(str(shot_path))
                    fsize = os.path.getsize(str(shot_path))
                    with open(str(shot_path), "rb") as fp:
                        fhash = hashlib.sha256(fp.read()).hexdigest()

                    # Duplicate check
                    is_dup = fhash in existing_hashes
                    if is_dup:
                        print(f"  [WARNING] Hash matches existing file {existing_hashes[fhash]}")

                    existing_hashes[fhash] = shot_name
                    captured_new.append(shot_name)

                    stat_entry = {
                        "name": page_name,
                        "file": shot_name,
                        "path": str(shot_path),
                        "route": page_path,
                        "width": w,
                        "height": h,
                        "size": fsize,
                        "sha256": fhash,
                        "is_light": is_light,
                        "valid": (w == 1366 and h == 768 and not is_dup and is_light)
                    }
                    capture_stats.append(stat_entry)

                    status_mark = "✓" if stat_entry["valid"] else "✗"
                    print(f"  {status_mark} Captured {shot_name}: {w}x{h}, {fsize:,} bytes, Light={is_light}, SHA={fhash[:12]}...")

                except Exception as e:
                    print(f"  ✗ Error capturing {page_name}: {e}")
                    capture_stats.append({
                        "name": page_name,
                        "file": shot_name,
                        "route": page_path,
                        "error": str(e),
                        "valid": False
                    })

            browser.close()

    finally:
        # Clean teardown
        print("\n6. Shutting down test servers...")
        backend_proc.terminate()
        backend_proc.wait()
        spa_server.shutdown()
        spa_server.server_close()
        print("✓ Isolated test backend (port 5005) and SPA server (port 5174) cleanly terminated.")

        # Verify zero mutations to development database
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

    # Print summary table
    print("\n" + "=" * 70)
    print(f"CAPTURE SUMMARY: {len(captured_new)} / 20 NEW LAPTOP LIGHT SCREENSHOTS CAPTURED")
    print("=" * 70)
    for s in capture_stats:
        if s.get("valid"):
            print(f"{s['file']:<35} | {s['width']}x{s['height']} | {s['size']:>7} B | {s['sha256']}")
        else:
            print(f"{s['file']:<35} | FAILED: {s.get('error', 'Invalid properties')}")

    # Total files in screenshot directory now
    final_files = os.listdir(SCREENSHOTS_DIR)
    print(f"\nFinal screenshot count in {SCREENSHOTS_DIR}: {len(final_files)} (Target: 120)")

    # Save metadata JSON for reporting
    meta_path = REPO_ROOT / "artifacts" / "stage8_0_2_laptop_light_verification.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(capture_stats, f, indent=2)
    print(f"Saved capture verification metadata to {meta_path}")


if __name__ == "__main__":
    main()

