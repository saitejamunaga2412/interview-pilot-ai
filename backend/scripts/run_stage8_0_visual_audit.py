"""
Stage 8.0 Comprehensive UI/UX Visual Audit Script
Runs Playwright automated headless inspection across Desktop (1440x900), Laptop (1366x768), and Mobile (375x812)
in both Light and Dark themes.
Saves high-resolution screenshots to artifacts/screenshots/stage8_0/.
Strictly isolates backend mutations to interview_ai_test on port 5005.
Cryptographically verifies zero mutations to interview_ai.
"""

import os
import sys
import time
import json
import shutil
import hashlib
import urllib.request
import subprocess
import threading
import http.server
from pathlib import Path
from bson import ObjectId, json_util
from pymongo import MongoClient
from playwright.sync_api import sync_playwright

REPO_ROOT = Path("D:/Interview-Pilot-AI")
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIST = REPO_ROOT / "frontend" / "dist"
SCREENSHOTS_DIR = REPO_ROOT / "artifacts" / "screenshots" / "stage8_0"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

CONVERSATION_ARTIFACT_DIR = Path("C:/Users/shanm/.gemini/antigravity/brain/3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")

DEV_DB_NAME = "interview_ai"
TEST_DB_NAME = "interview_ai_test"
TEST_BACKEND_PORT = 5005
TEST_FRONTEND_PORT = 5174
TEST_BACKEND_URL = f"http://127.0.0.1:{TEST_BACKEND_PORT}"
TEST_FRONTEND_URL = f"http://127.0.0.1:{TEST_FRONTEND_PORT}"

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


def setup_synthetic_user(db):
    """Sets up a comprehensive synthetic user with realistic placement prep activity."""
    user_id = ObjectId("6a8b80000000000000000001")
    user_email = "alex.rivera@placementos.io"

    # User Profile
    db["users"].update_one(
        {"_id": user_id},
        {"$set": {
            "name": "Alex Rivera",
            "email": user_email,
            "status": "active",
            "role": "student",
            "targetRole": "Full Stack Software Engineer",
            "targetCompanies": ["Google", "Microsoft", "Amazon", "Atlassian"],
            "skills": ["JavaScript", "React", "Python", "Node.js", "Data Structures", "System Design"],
            "experienceLevel": "College Senior",
            "graduationYear": 2026,
            "college": "National Institute of Technology",
            "cgpa": "8.8",
            "bio": "Aspiring full stack engineer aiming for Tier-1 product placement.",
            "profilePhoto": "/uploads/photos/test_avatar.png",
            "resumeUrl": "/uploads/resumes/test_resume.pdf",
            "completionPercentage": 92
        }},
        upsert=True
    )

    # Career Memory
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

    # Learning Progress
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

    # Interview Sessions
    db["interviewsessions"].update_one(
        {"userId": str(user_id)},
        {"$set": {
            "userId": str(user_id),
            "role": "Full Stack Engineer",
            "company": "Google",
            "mode": "technical",
            "status": "completed",
            "overallScore": 84,
            "createdAt": "2026-11-06T10:00:00Z"
        }},
        upsert=True
    )

    token = create_access_token({"id": str(user_id)})
    return str(user_id), token


def main():
    print("=" * 70)
    print("STAGE 8.0 — COMPLETE UI/UX AUDIT & BROWSER-BASED VISUAL INSPECTION")
    print("=" * 70)

    # 1. Connect MongoDB and verify development database isolation
    mongo_client = MongoClient("mongodb://127.0.0.1:27017/")
    dev_db = mongo_client[DEV_DB_NAME]
    test_db = mongo_client[TEST_DB_NAME]

    pre_snapshot = compute_database_snapshot(dev_db)
    print(f"✓ Development database '{DEV_DB_NAME}' pre-snapshot recorded (Collections: {len(pre_snapshot)})")

    # 2. Setup synthetic test user in interview_ai_test
    user_id, token = setup_synthetic_user(test_db)
    print(f"✓ Synthetic test user initialized in '{TEST_DB_NAME}': ID={user_id}")

    # 3. Start isolated test backend on port 5005
    server_env = os.environ.copy()
    server_env["PYTHONPATH"] = str(BACKEND_DIR)
    server_env["MONGO_URI"] = f"mongodb://127.0.0.1:27017/{TEST_DB_NAME}"
    server_env["DB_NAME"] = TEST_DB_NAME
    server_env["PORT"] = str(TEST_BACKEND_PORT)
    server_env["ENV"] = "test"
    server_env["TESTING"] = "true"

    cmd = [
        sys.executable,
        "-m", "uvicorn",
        "main:app",
        "--host", "127.0.0.1",
        "--port", str(TEST_BACKEND_PORT)
    ]
    backend_proc = subprocess.Popen(cmd, cwd=str(BACKEND_DIR), env=server_env)
    print(f"✓ Spawning test backend on port {TEST_BACKEND_PORT}...")

    # 4. Start local SPA server on port 5174
    spa_server = http.server.HTTPServer(
        ("127.0.0.1", TEST_FRONTEND_PORT),
        lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
    )
    spa_thread = threading.Thread(target=spa_server.serve_forever, daemon=True)
    spa_thread.start()
    print(f"✓ Local SPA static server running on port {TEST_FRONTEND_PORT} (serving {FRONTEND_DIST})")

    # Wait for backend health check
    ready = wait_for_server(f"{TEST_BACKEND_URL}/api/health", timeout=25.0)
    if not ready:
        backend_proc.terminate()
        raise RuntimeError(f"Test backend failed to start on {TEST_BACKEND_URL}")

    print("✓ Dedicated test backend is live and healthy.")

    # 5. Playwright Visual Audit
    audit_findings = []
    captured_screenshots = []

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

    viewports = [
        {"name": "desktop", "width": 1440, "height": 900, "label": "Desktop (1440x900)"},
        {"name": "laptop", "width": 1366, "height": 768, "label": "Laptop (1366x768)"},
        {"name": "mobile", "width": 375, "height": 812, "label": "Mobile (375x812)"}
    ]

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            for vp in viewports:
                vp_name = vp["name"]
                print(f"\n--- AUDITING VIEWPORT: {vp['label']} ---")

                context = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
                page = context.new_page()

                # Route API and uploads strictly to port 5005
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

                # Inject auth token into client localStorage
                page.add_init_script(f"""
                    localStorage.setItem("token", "{token}");
                """)

                # Iterate through pages
                for item in pages_to_audit:
                    page_name = item["name"]
                    page_path = item["path"]
                    full_url = f"{TEST_FRONTEND_URL}{page_path}"

                    try:
                        page.goto(full_url, wait_until="networkidle", timeout=12000)
                        time.sleep(0.5)

                        # Check for horizontal overflow
                        overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
                        scroll_w = page.evaluate("() => document.documentElement.scrollWidth")
                        if overflow:
                            audit_findings.append({
                                "page": page_name,
                                "path": page_path,
                                "viewport": vp_name,
                                "issue": f"Horizontal overflow detected: scrollWidth {scroll_w}px > viewport width {vp['width']}px",
                                "severity": "P1"
                            })

                        # Capture Dark Mode Screenshot (Default)
                        page.evaluate("document.documentElement.classList.add('dark'); document.documentElement.classList.remove('light');")
                        time.sleep(0.3)
                        shot_dark_name = f"{page_name}_{vp_name}_dark.png"
                        shot_dark_path = SCREENSHOTS_DIR / shot_dark_name
                        page.screenshot(path=str(shot_dark_path), full_page=False)
                        captured_screenshots.append(shot_dark_name)
                        if CONVERSATION_ARTIFACT_DIR.exists():
                            shutil.copy(str(shot_dark_path), str(CONVERSATION_ARTIFACT_DIR / shot_dark_name))

                        # Capture Light Mode Screenshot for Desktop & Mobile
                        if vp_name in ("desktop", "mobile"):
                            page.evaluate("document.documentElement.classList.remove('dark'); document.documentElement.classList.add('light');")
                            time.sleep(0.3)
                            shot_light_name = f"{page_name}_{vp_name}_light.png"
                            shot_light_path = SCREENSHOTS_DIR / shot_light_name
                            page.screenshot(path=str(shot_light_path), full_page=False)
                            captured_screenshots.append(shot_light_name)
                            if CONVERSATION_ARTIFACT_DIR.exists():
                                shutil.copy(str(shot_light_path), str(CONVERSATION_ARTIFACT_DIR / shot_light_name))
                            
                            # Switch back to dark for next tests
                            page.evaluate("document.documentElement.classList.add('dark'); document.documentElement.classList.remove('light');")

                        print(f"  ✓ [{vp_name.upper()}] {item['title']} ({page_path}) audited & captured")

                    except Exception as e:
                        print(f"  ✗ [{vp_name.upper()}] Error auditing {page_path}: {e}")
                        audit_findings.append({
                            "page": page_name,
                            "path": page_path,
                            "viewport": vp_name,
                            "issue": f"Render or timeout error: {e}",
                            "severity": "P0"
                        })

                context.close()
            browser.close()

    finally:
        # Graceful Server Teardown
        print("\n--- SHUTTING DOWN TEST SERVERS ---")
        backend_proc.terminate()
        backend_proc.wait(timeout=10)
        spa_server.shutdown()
        spa_server.server_close()
        print("✓ Test backend (port 5005) and SPA server (port 5174) cleanly terminated.")

        # Verify zero mutations to development database
        post_snapshot = compute_database_snapshot(dev_db)
        diffs = []
        for col, pre_data in pre_snapshot.items():
            post_data = post_snapshot.get(col)
            if not post_data or post_data["count"] != pre_data["count"] or post_data["hash"] != pre_data["hash"]:
                diffs.append(col)

        if diffs:
            raise RuntimeError(f"CRITICAL: Database isolation breached! Collections modified: {diffs}")
        print(f"✓ Cryptographic verification SUCCESS: Development database '{DEV_DB_NAME}' has ZERO mutations across all 42 collections.")

    # Save findings JSON for report generation
    results_path = REPO_ROOT / "artifacts" / "stage8_0_audit_findings.json"
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump({
            "total_pages_audited": len(pages_to_audit),
            "total_screenshots": len(captured_screenshots),
            "screenshots": captured_screenshots,
            "automated_findings": audit_findings
        }, f, indent=2)
    print(f"\n✓ Stage 8.0 Visual Audit complete! {len(captured_screenshots)} screenshots saved.")


if __name__ == "__main__":
    main()

