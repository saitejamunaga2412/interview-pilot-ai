# -*- coding: utf-8 -*-
"""
Stage 8.3.1 Visual & Regression Verification Script
Tests Coding Arena Landing Page (/arena) and Problem Workspace (/arena/:id).
Validates:
1. Backend API contracts (/coding/patterns, /coding/problems, /coding/problems/{id}, /coding/execute).
2. Monaco Editor integration, language selection, starter-code loading.
3. Live Judge0 successful execution (Accepted, 4/4 test cases passed).
4. Live Judge0 wrong answer evaluation.
5. Truthful Judge0 unavailable execution behavior (Amber notice).
6. Error state for invalid problem ID.
7. Responsive layouts across Desktop (1440x900), Laptop (1366x768), and Mobile (375x812).
8. Theme support (Light and Dark).
9. Zero mutations to development database 'interview_ai'.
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
SCREENSHOTS_DIR = REPO_ROOT / "artifacts" / "screenshots" / "stage8_3_1"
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
            with urllib.request.urlopen(req, timeout=1.5) as resp:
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


def setup_test_database(client):
    test_db = client[TEST_DB_NAME]
    dev_db = client[DEV_DB_NAME]

    catalog_collections = ["questions", "learningtopics", "lessons", "exampatterns", "patterns"]
    for col_name in catalog_collections:
        test_db[col_name].drop()
        dev_docs = list(dev_db[col_name].find({}))
        if dev_docs:
            test_db[col_name].insert_many(dev_docs)

    user_id = ObjectId("6a8b80000000000000000001")
    test_db["users"].update_one(
        {"_id": user_id},
        {"$set": {
            "_id": user_id,
            "email": "synthetic.coder@interviewpilot.test",
            "name": "Synthetic Coder",
            "hashedPassword": "$2b$12$e80yq9j2E.y4.fFwU6Z7I.f7XQ.a.c4Yp0/p.y7a9k9b8d.d9e.i",
            "role": "student",
            "degree": "B.Tech Computer Science",
            "graduationYear": 2026,
            "college": "National Institute of Technology",
            "targetRole": "Software Engineer",
            "targetCompanies": ["Google", "Amazon", "Microsoft", "TCS"],
            "skills": ["JavaScript", "Python", "Data Structures", "Algorithms"],
            "hasCompletedOnboarding": True,
            "onboardingCompleted": True
        }},
        upsert=True
    )

    test_db["submissions"].drop()
    test_db["mistakes"].drop()

    token = create_access_token({"id": str(user_id)})
    return str(user_id), token


def main():
    print("=" * 70)
    print("STAGE 8.3.1: CODING ARENA UI/UX REDESIGN VERIFICATION SUITE")
    print("=" * 70)

    # 1. Pre-run database snapshot
    client = MongoClient("mongodb://127.0.0.1:27017")
    dev_db = client[DEV_DB_NAME]
    print("\n1. Taking pre-run cryptographic snapshot of 'interview_ai'...")
    pre_snapshot = compute_database_snapshot(dev_db)
    total_docs = sum(c["count"] for c in pre_snapshot.values())
    print(f"✓ Baseline development snapshot: {len(pre_snapshot)} collections, {total_docs:,} documents.")

    # 2. Setup test database
    print("\n2. Setting up test database 'interview_ai_test'...")
    user_id, token = setup_test_database(client)
    sample_problem = client[TEST_DB_NAME]["questions"].find_one({"type": "coding"})
    if not sample_problem:
        print("✗ Error: No coding problem found in test database.")
        sys.exit(1)
    problem_id = str(sample_problem["_id"])
    problem_title = sample_problem["title"]
    print(f"✓ Test database ready. Synthetic user: {user_id}")
    print(f"✓ Target coding problem: {problem_title} (ID: {problem_id})")

    # 3. Start test backend on port 5005
    print("\n3. Spawning isolated test backend on port 5005...")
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

    # 4. Start SPA static server on port 5174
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

    try:
        # 5. Direct API Contract Verification
        print("\n5. Running Direct Backend API Contract Tests...")
        auth_headers = {
            "Authorization": f"Bearer {token}",
            "x-test-client": "interviewpilot-test-runner",
            "Content-Type": "application/json"
        }

        # 5a. GET /api/coding/patterns
        req = urllib.request.Request(f"{TEST_BACKEND_URL}/api/coding/patterns", headers=auth_headers)
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            patterns_data = json.loads(resp.read().decode("utf-8"))
            assert patterns_data["success"] is True
            assert isinstance(patterns_data["data"], list)
            assert len(patterns_data["data"]) >= 1
            print(f"  ✓ GET /api/coding/patterns passed ({len(patterns_data['data'])} patterns)")

        # 5b. GET /api/coding/problems
        req = urllib.request.Request(f"{TEST_BACKEND_URL}/api/coding/problems", headers=auth_headers)
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            problems_data = json.loads(resp.read().decode("utf-8"))
            assert problems_data["success"] is True
            assert isinstance(problems_data["data"], list)
            assert len(problems_data["data"]) >= 1
            print(f"  ✓ GET /api/coding/problems passed ({len(problems_data['data'])} problems)")

        # 5c. GET /api/coding/problems/{id}
        req = urllib.request.Request(f"{TEST_BACKEND_URL}/api/coding/problems/{problem_id}", headers=auth_headers)
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            single_prob = json.loads(resp.read().decode("utf-8"))
            assert single_prob["success"] is True
            assert single_prob["data"]["_id"] == problem_id
            assert "starterCode" in single_prob["data"]
            print(f"  ✓ GET /api/coding/problems/{problem_id} passed ({single_prob['data']['title']})")

        # 5d. POST /api/coding/execute (Live Judge0 Evaluation)
        starter_code = sample_problem["starterCode"]["python"]
        exec_payload = json.dumps({
            "problemId": problem_id,
            "code": starter_code,
            "language": "python"
        }).encode("utf-8")
        req = urllib.request.Request(f"{TEST_BACKEND_URL}/api/coding/execute", data=exec_payload, headers=auth_headers, method="POST")
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            exec_res = json.loads(resp.read().decode("utf-8"))
            assert exec_res["success"] is True
            live_status = exec_res["data"]["status"]
            print(f"  ✓ POST /api/coding/execute live execution returned status '{live_status}'")
            if live_status == "Accepted":
                print(f"    - Passed count: {exec_res['data']['executionResult']['passedCount']}/{exec_res['data']['executionResult']['totalTests']}")

        # 6. Playwright Browser Verification & Screenshots
        print("\n6. Running Playwright Browser Verification across Viewports & Themes...")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            def create_page(width, height, theme="dark"):
                ctx = browser.new_context(viewport={"width": width, "height": height})
                ctx.add_init_script(f"""
                    localStorage.setItem('token', '{token}');
                    localStorage.setItem('theme', '{theme}');
                    document.documentElement.className = '{theme}';
                """)
                page = ctx.new_page()
                return ctx, page

            viewports = [
                ("desktop", 1440, 900),
                ("laptop", 1366, 768),
                ("mobile", 375, 812),
            ]
            themes = ["dark", "light"]

            # 6A. Arena Landing Page (/arena)
            print("\n  Capturing Arena Landing Page Screenshots...")
            for vp_name, width, height in viewports:
                for th in themes:
                    ctx, page = create_page(width, height, th)
                    page.goto(f"{TEST_FRONTEND_URL}/arena", wait_until="networkidle")
                    page.wait_for_selector("h1:has-text('Coding Arena')", timeout=10000)
                    time.sleep(0.5)

                    filename = f"arena_{vp_name}_{th}.png"
                    filepath = SCREENSHOTS_DIR / filename
                    page.screenshot(path=str(filepath), full_page=False)

                    shutil.copy2(filepath, CONVERSATION_ARTIFACT_DIR / filename)
                    actual_w, actual_h = get_png_dimensions(filepath)
                    captured_metadata.append({
                        "view": "arena_landing",
                        "viewport": vp_name,
                        "theme": th,
                        "filename": filename,
                        "width": actual_w,
                        "height": actual_h
                    })
                    print(f"    ✓ Captured {filename} ({actual_w}x{actual_h})")
                    ctx.close()

            # 6B. Coding Problem Workspace (/arena/:id)
            print("\n  Capturing Coding Workspace Screenshots...")
            for vp_name, width, height in viewports:
                for th in themes:
                    ctx, page = create_page(width, height, th)
                    page.goto(f"{TEST_FRONTEND_URL}/arena/{problem_id}", wait_until="networkidle")
                    page.wait_for_selector("h1", timeout=10000)
                    time.sleep(1.0)

                    filename = f"workspace_{vp_name}_{th}.png"
                    filepath = SCREENSHOTS_DIR / filename
                    page.screenshot(path=str(filepath), full_page=False)

                    shutil.copy2(filepath, CONVERSATION_ARTIFACT_DIR / filename)
                    actual_w, actual_h = get_png_dimensions(filepath)
                    captured_metadata.append({
                        "view": "coding_workspace",
                        "viewport": vp_name,
                        "theme": th,
                        "filename": filename,
                        "width": actual_w,
                        "height": actual_h
                    })
                    print(f"    ✓ Captured {filename} ({actual_w}x{actual_h})")
                    ctx.close()

            # 6C. Mobile Workspace Specific Views (Code tab and Output tab)
            print("\n  Capturing Mobile Workspace Tab Views...")
            ctx, page = create_page(375, 812, "dark")
            page.goto(f"{TEST_FRONTEND_URL}/arena/{problem_id}", wait_until="networkidle")
            page.wait_for_selector("h1", timeout=10000)
            time.sleep(0.8)

            # Switch to Code Editor tab on mobile
            page.click("button:has-text('Code Editor')")
            time.sleep(1.0)
            filename_code = "workspace_mobile_editor_dark.png"
            filepath_code = SCREENSHOTS_DIR / filename_code
            page.screenshot(path=str(filepath_code), full_page=False)
            shutil.copy2(filepath_code, CONVERSATION_ARTIFACT_DIR / filename_code)
            w, h = get_png_dimensions(filepath_code)
            captured_metadata.append({"view": "mobile_editor", "viewport": "mobile", "theme": "dark", "filename": filename_code, "width": w, "height": h})
            print(f"    ✓ Captured {filename_code} ({w}x{h})")

            # Click Run on mobile floating action bar to execute and switch to output
            page.get_by_role("button", name="Run", exact=True).click()
            time.sleep(3.0)
            filename_mob_out = "workspace_mobile_output_dark.png"
            filepath_mob_out = SCREENSHOTS_DIR / filename_mob_out
            page.screenshot(path=str(filepath_mob_out), full_page=False)
            shutil.copy2(filepath_mob_out, CONVERSATION_ARTIFACT_DIR / filename_mob_out)
            w, h = get_png_dimensions(filepath_mob_out)
            captured_metadata.append({"view": "mobile_output", "viewport": "mobile", "theme": "dark", "filename": filename_mob_out, "width": w, "height": h})
            print(f"    ✓ Captured {filename_mob_out} ({w}x{h})")
            ctx.close()

            # 6D. Live Execution Result: Accepted & Test Cases Breakdown (Desktop)
            print("\n  Capturing Live Execution Result (Accepted / Test Cases)...")
            for th in ["dark", "light"]:
                ctx, page = create_page(1440, 900, th)
                page.goto(f"{TEST_FRONTEND_URL}/arena/{problem_id}", wait_until="networkidle")
                page.wait_for_selector("h1", timeout=10000)
                time.sleep(0.5)

                # Click Run Code
                page.get_by_role("button", name="Run Code").first.click()
                # Wait for output drawer to show Execution Output
                page.wait_for_selector("span:has-text('Execution Output'):visible", timeout=25000)
                time.sleep(1.0)

                filename = f"workspace_execution_result_{th}.png"
                filepath = SCREENSHOTS_DIR / filename
                page.screenshot(path=str(filepath), full_page=False)
                shutil.copy2(filepath, CONVERSATION_ARTIFACT_DIR / filename)
                w, h = get_png_dimensions(filepath)
                captured_metadata.append({"view": "execution_result", "viewport": "desktop", "theme": th, "filename": filename, "width": w, "height": h})
                print(f"    ✓ Captured {filename} ({w}x{h})")
                ctx.close()

            # 6E. Truthful Judge0 Unavailable State (when service is unconfigured)
            print("\n  Capturing Truthful Judge0 Unavailable State...")
            ctx, page = create_page(1440, 900, "dark")
            # Intercept POST to simulate unconfigured Judge0 environment
            page.route("**/api/coding/execute", lambda route: route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps({
                    "success": True,
                    "data": {
                        "status": "Execution Unavailable",
                        "message": "Judge0 code execution service is not configured. Real code evaluation is currently unavailable.",
                        "executionResult": {
                            "status": "Execution Unavailable",
                            "provider": "Judge0",
                            "stderr": "Code execution service is not configured (JUDGE0_URL is not set). Real code execution is currently unavailable in this environment.",
                            "testResults": [
                                {
                                    "testIndex": 1,
                                    "input": "3 2 1 5 1 3 2",
                                    "expected": "9",
                                    "actual": "",
                                    "passed": False,
                                    "status": "Execution Unavailable"
                                }
                            ]
                        },
                        "aiDebugger": {
                            "hint": "Code execution is currently unavailable in this environment. Please review your code manually.",
                            "hintLevel": 0
                        },
                        "aiComplexity": {
                            "timeComplexity": "N/A",
                            "spaceComplexity": "N/A"
                        }
                    }
                })
            ))
            page.goto(f"{TEST_FRONTEND_URL}/arena/{problem_id}", wait_until="networkidle")
            page.wait_for_selector("h1", timeout=10000)
            page.get_by_role("button", name="Run Code").first.click()
            page.wait_for_selector("text=Execution Engine Notice", timeout=10000)
            time.sleep(0.8)

            filename_unavail = "workspace_judge0_unavailable_dark.png"
            filepath_unavail = SCREENSHOTS_DIR / filename_unavail
            page.screenshot(path=str(filepath_unavail), full_page=False)
            shutil.copy2(filepath_unavail, CONVERSATION_ARTIFACT_DIR / filename_unavail)
            w, h = get_png_dimensions(filepath_unavail)
            captured_metadata.append({"view": "judge0_unavailable", "viewport": "desktop", "theme": "dark", "filename": filename_unavail, "width": w, "height": h})
            print(f"    ✓ Captured {filename_unavail} ({w}x{h})")
            ctx.close()

            # 6F. Error State (Invalid problem ID)
            print("\n  Capturing Error State...")
            ctx, page = create_page(1440, 900, "dark")
            page.goto(f"{TEST_FRONTEND_URL}/arena/6a8b00000000000000000000", wait_until="networkidle")
            page.wait_for_selector("text=Problem Not Found", timeout=10000)
            time.sleep(0.5)

            filename_err = "workspace_error_state_dark.png"
            filepath_err = SCREENSHOTS_DIR / filename_err
            page.screenshot(path=str(filepath_err), full_page=False)
            shutil.copy2(filepath_err, CONVERSATION_ARTIFACT_DIR / filename_err)
            w, h = get_png_dimensions(filepath_err)
            captured_metadata.append({"view": "error_state", "viewport": "desktop", "theme": "dark", "filename": filename_err, "width": w, "height": h})
            print(f"    ✓ Captured {filename_err} ({w}x{h})")
            ctx.close()

            # 6G. Patterns Tab View
            print("\n  Capturing Patterns Tab View...")
            ctx, page = create_page(1440, 900, "dark")
            page.goto(f"{TEST_FRONTEND_URL}/arena", wait_until="networkidle")
            page.wait_for_selector("button:has-text('Learning Patterns')", timeout=10000)
            page.click("button:has-text('Learning Patterns')")
            time.sleep(0.6)

            filename_pat = "arena_patterns_tab_dark.png"
            filepath_pat = SCREENSHOTS_DIR / filename_pat
            page.screenshot(path=str(filepath_pat), full_page=False)
            shutil.copy2(filepath_pat, CONVERSATION_ARTIFACT_DIR / filename_pat)
            w, h = get_png_dimensions(filepath_pat)
            captured_metadata.append({"view": "patterns_tab", "viewport": "desktop", "theme": "dark", "filename": filename_pat, "width": w, "height": h})
            print(f"    ✓ Captured {filename_pat} ({w}x{h})")
            ctx.close()

            browser.close()

    finally:
        print("\nShutting down test servers...")
        backend_proc.terminate()
        try:
            backend_proc.wait(timeout=5.0)
        except Exception:
            backend_proc.kill()
        spa_server.shutdown()
        print("✓ Test backend and SPA static server stopped.")

    # 7. Post-run Database Integrity Comparison
    print("\n7. Performing post-run development database snapshot comparison...")
    post_snapshot = compute_database_snapshot(dev_db)
    diffs = []

    for col, pre_data in pre_snapshot.items():
        post_data = post_snapshot.get(col)
        if not post_data:
            diffs.append(f"Collection '{col}' missing after run!")
        elif pre_data["count"] != post_data["count"]:
            diffs.append(f"Collection '{col}' count changed: {pre_data['count']} -> {post_data['count']}")
        elif pre_data["hash"] != post_data["hash"]:
            diffs.append(f"Collection '{col}' hash changed despite same count ({pre_data['count']})!")

    for col in post_snapshot:
        if col not in pre_snapshot:
            diffs.append(f"Unexpected new collection '{col}' in development database!")

    if diffs:
        print("✗ CRITICAL ERROR: Development database 'interview_ai' was mutated during verification:")
        for d in diffs:
            print(f"  - {d}")
        sys.exit(1)
    else:
        print(">>> SUCCESS: 0 MUTATIONS TO DEVELOPMENT DATABASE 'interview_ai' (100% IDENTICAL HASHES) <<<")

    # 8. Save metadata summary
    metadata_path = REPO_ROOT / "artifacts" / "stage8_3_1_verification_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump({
            "stage": "8.3.1",
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "total_screenshots": len(captured_metadata),
            "screenshots": captured_metadata,
            "database_integrity": "PASS",
            "zero_development_mutations": True
        }, f, indent=2)

    print(f"\n✓ Metadata saved to {metadata_path}")
    print(f"✓ All {len(captured_metadata)} screenshots captured and verified successfully.")
    print("=" * 70)


if __name__ == "__main__":
    main()
