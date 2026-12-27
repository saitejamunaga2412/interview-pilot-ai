# -*- coding: utf-8 -*-
"""
backend/scripts/run_stage8_3_3_verification.py

Playwright automated browser verification for Stage 8.3.3:
- Assessment Dashboard: KPI cards, configuration card, score progression trend, recent attempts.
- Assessment History: Search, multi-filtering, attempt cards with score rings.
- Assessment Test: Pre-exam gate, active countdown timer, question palette, review flagging, autosave, confirmation modal.
- Assessment Result: 4 KPI metric cards, AI diagnostics, competency graph, action plan, detailed question review.
- Placement Simulation: Setup mode with 5-round roadmap, active multi-round workspace, official report card.
- Interview Result Dossier: Modernized ScoreCard gauge, strengths/weaknesses, PDF dossier card.
- Responsive Viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).
- Real theme testing: Dark mode and Light mode.
- Strict test database isolation on interview_ai_test.

Captures all screenshots under artifacts/screenshots/stage8_3_3/ and mirrors to conversation artifact directory.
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
SCREENSHOTS_DIR = ROOT_DIR / "artifacts" / "screenshots" / "stage8_3_3"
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
        except urllib.error.HTTPError as he:
            err_data = he.read()
            self.send_response(he.code)
            for k, v in he.headers.items():
                if k.lower() not in ["transfer-encoding", "content-length"]:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(err_data)))
            self.end_headers()
            self.wfile.write(err_data)
        except Exception as e:
            self.send_error(502, f"Bad Gateway: {e}")


def wait_for_server(url, timeout=20):
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as res:
                if res.status in (200, 404, 307):
                    return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def seed_test_data():
    """Seed test candidate and sample assessment attempts into interview_ai_test."""
    client = MongoClient("mongodb://127.0.0.1:27017")
    db = client["interview_ai_test"]

    candidate_id = "6a240f93ad13b23e263211aa"
    cand_oid = ObjectId(candidate_id)

    # 1. Candidate User
    db["users"].update_one(
        {"_id": cand_oid},
        {"$set": {
            "_id": cand_oid,
            "name": "Sarah Connor",
            "email": "sarah.c@placement.test",
            "emailVerified": True,
            "role": "student",
            "academic": {
                "college": "Apex Institute of Technology",
                "branch": "Computer Science & Engineering",
                "graduationYear": 2026,
                "cgpa": "8.8"
            },
            "career": {
                "targetRole": "Software Engineer",
                "targetCompany": "Google",
                "preferredLanguage": "Python"
            }
        }},
        upsert=True
    )

    # 2. Seed an Evaluated Assessment Attempt
    eval_attempt_id = ObjectId("6b240f93ad13b23e263211bb")
    db["assessmentattempts"].update_one(
        {"_id": eval_attempt_id},
        {"$set": {
            "_id": eval_attempt_id,
            "userId": candidate_id,
            "assessmentType": "Mixed",
            "company": "Google",
            "status": "Evaluated",
            "duration": 1800,
            "overallScore": 88,
            "maxScore": 100,
            "accuracy": 88.5,
            "strongTopics": ["Two Pointers", "Time & Work", "Tree Traversal"],
            "weakTopics": ["B+ Trees", "Distributed Deadlocks"],
            "aiFeedback": "Strong foundational problem-solving demonstrated across aptitude and algorithm sections. Candidate is primed for campus technical screens.",
            "topicAnalysis": "High proficiency in algorithmic complexity and arithmetic rate problems; slight review advised for disk indexing schemas.",
            "difficultyAnalysis": "Candidate comfortably meets Google OA Tier-1 technical requirements.",
            "companyReadinessImpact": "High probability of clearing initial online screening for Software Development Engineer role.",
            "recommendedLearningTopics": ["B+ Tree Relational Indexing", "Distributed Consensus Protocols"],
            "recommendedCodingProblems": ["Subarray Sum Equals K", "Lowest Common Ancestor in Binary Tree"],
            "sections": [
                {
                    "name": "Quantitative & Logical Screening",
                    "questions": [
                        {
                            "_id": "q_eval_1",
                            "questionId": {
                                "_id": "q_eval_1",
                                "questionText": "Pipe A can fill a tank in 6 hours, while Pipe B can empty it in 8 hours. In how many hours will the tank be full?",
                                "type": "MCQ",
                                "options": ["12 hours", "18 hours", "24 hours", "30 hours"]
                            },
                            "userAnswer": "24 hours",
                            "correctAnswer": "24 hours",
                            "status": "Correct",
                            "score": 1,
                            "maxScore": 1
                        },
                        {
                            "_id": "q_eval_2",
                            "questionId": {
                                "_id": "q_eval_2",
                                "questionText": "What data structure is standardly utilized for indexing relational tables to optimize range queries?",
                                "type": "MCQ",
                                "options": ["Hash Table", "B+ Tree", "Binary Search Tree", "Red-Black Tree"]
                            },
                            "userAnswer": "Hash Table",
                            "correctAnswer": "B+ Tree",
                            "status": "Incorrect",
                            "score": 0,
                            "maxScore": 1
                        }
                    ]
                }
            ],
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400))
        }},
        upsert=True
    )

    # 3. Seed an In-Progress Assessment Attempt for Testing the Active Workspace
    active_attempt_id = ObjectId("6c240f93ad13b23e263211cc")
    db["assessmentattempts"].update_one(
        {"_id": active_attempt_id},
        {"$set": {
            "_id": active_attempt_id,
            "userId": candidate_id,
            "assessmentType": "Mixed",
            "company": "Amazon",
            "status": "In Progress",
            "duration": 1800,
            "answers": {},
            "reviewFlags": {},
            "sections": [
                {
                    "name": "General Placement Diagnostic",
                    "questions": [
                        {
                            "_id": "q_act_1",
                            "questionId": {
                                "_id": "q_act_1",
                                "title": "Time & Work Rate",
                                "questionText": "Pipe A can fill a tank in 6 hours, and Pipe B can empty it in 8 hours. If both pipes are opened simultaneously, in how many hours will the tank be full?",
                                "type": "MCQ",
                                "options": ["12 hours", "18 hours", "24 hours", "30 hours"]
                            }
                        },
                        {
                            "_id": "q_act_2",
                            "questionId": {
                                "_id": "q_act_2",
                                "title": "Optimal Subarray Search",
                                "questionText": "What is the optimal time complexity to find if a pair exists with target sum K in a sorted array of N elements?",
                                "type": "MCQ",
                                "options": ["O(N^2)", "O(N log N)", "O(N)", "O(log N)"]
                            }
                        },
                        {
                            "_id": "q_act_3",
                            "questionId": {
                                "_id": "q_act_3",
                                "title": "Operating Systems Coffman Conditions",
                                "questionText": "Which of the following conditions is NOT one of the four necessary Coffman conditions for a deadlock to occur?",
                                "type": "MCQ",
                                "options": ["Mutual Exclusion", "Hold and Wait", "Preemption Allowed", "Circular Wait"]
                            }
                        }
                    ]
                }
            ],
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }},
        upsert=True
    )

    # 4. Seed Interview History for /result page
    db["interviewresults"].update_one(
        {"userId": candidate_id},
        {"$set": {
            "userId": candidate_id,
            "sessions": [
                {
                    "_id": "session_mock_1",
                    "role": "Software Engineer",
                    "overallScore": 82,
                    "date": time.strftime("%Y-%m-%d"),
                    "categoryScores": {
                        "technical": 85,
                        "communication": 80,
                        "problemSolving": 82
                    }
                }
            ],
            "overallScore": 82
        }},
        upsert=True
    )

    client.close()
    return str(eval_attempt_id), str(active_attempt_id), candidate_id


def main():
    print("[Stage 8.3.3] Seeding test database...")
    eval_attempt_id, active_attempt_id, candidate_id = seed_test_data()

    # Generate test auth token
    from core.security import create_access_token
    token = create_access_token({"id": candidate_id})

    # Start Backend process
    print(f"[Stage 8.3.3] Starting test backend on port {TEST_BACKEND_PORT}...")
    backend_env = os.environ.copy()
    backend_env["ENVIRONMENT"] = "test"
    backend_env["ALLOW_TEST_HEADER_BYPASS"] = "true"
    backend_env["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
    backend_env["DB_NAME"] = "interview_ai_test"

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(TEST_BACKEND_PORT)],
        cwd=str(ROOT_DIR / "backend"),
        env=backend_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )

    # Start Frontend SPA Server with Reverse Proxy
    print(f"[Stage 8.3.3] Starting SPAStaticServer on port {TEST_FRONTEND_PORT}...")
    class Handler(SPAStaticServer):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(FRONTEND_DIST), **kwargs)

    frontend_server = http.server.ThreadingHTTPServer(("127.0.0.1", TEST_FRONTEND_PORT), Handler)
    frontend_thread = threading.Thread(target=frontend_server.serve_forever, daemon=True)
    frontend_thread.start()

    try:
        assert wait_for_server(f"{TEST_BACKEND_URL}/health") or wait_for_server(f"{TEST_BACKEND_URL}/api/auth/csrf"), "Backend failed to start"
        assert wait_for_server(TEST_FRONTEND_URL), "Frontend failed to start"
        print("[Stage 8.3.3] Both Backend and Frontend online. Launching Playwright...")

        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # Helper for setup
            def setup_page(width, height, is_dark=True):
                context = browser.new_context(viewport={"width": width, "height": height})
                page = context.new_page()

                # Preload token and theme
                page.goto(f"{TEST_FRONTEND_URL}/login")
                page.evaluate(f"""() => {{
                    localStorage.setItem('auth_token', '{token}');
                    localStorage.setItem('token', '{token}');
                    localStorage.setItem('user', JSON.stringify({{
                        id: '{candidate_id}',
                        name: 'Sarah Connor',
                        email: 'sarah.c@placement.test',
                        role: 'student'
                    }}));
                    localStorage.setItem('theme', '{'dark' if is_dark else 'light'}');
                    if ({'true' if is_dark else 'false'}) {{
                        document.documentElement.classList.add('dark');
                    }} else {{
                        document.documentElement.classList.remove('dark');
                    }}
                }}""")
                return page, context

            captured = []

            # ─────────────────────────────────────────────────────────────
            # 1. Assessment Dashboard (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("1. Capturing Assessment Dashboard (Desktop 1440x900 Dark)...")
            p_dash, ctx_dash = setup_page(1440, 900, is_dark=True)
            p_dash.goto(f"{TEST_FRONTEND_URL}/assessment")
            p_dash.wait_for_selector("h1:has-text('MOCK ASSESSMENT PLATFORM')", timeout=15000)
            time.sleep(1.0)
            path1 = SCREENSHOTS_DIR / "assessment_dashboard_dark.png"
            p_dash.screenshot(path=str(path1), full_page=True)
            captured.append(path1)
            ctx_dash.close()

            # ─────────────────────────────────────────────────────────────
            # 2. Assessment History (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("2. Capturing Assessment History (Desktop 1440x900 Dark)...")
            p_hist, ctx_hist = setup_page(1440, 900, is_dark=True)
            p_hist.goto(f"{TEST_FRONTEND_URL}/assessment/history")
            p_hist.wait_for_selector("h1:has-text('ASSESSMENT ATTEMPT HISTORY')", timeout=15000)
            time.sleep(1.0)
            path2 = SCREENSHOTS_DIR / "assessment_history_dark.png"
            p_hist.screenshot(path=str(path2), full_page=True)
            captured.append(path2)
            ctx_hist.close()

            # ─────────────────────────────────────────────────────────────
            # 3. Assessment Test Gate Screen (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("3. Capturing Assessment Test Gate Screen (Desktop 1440x900 Dark)...")
            p_gate, ctx_gate = setup_page(1440, 900, is_dark=True)
            # Ensure local storage remaining time is cleared so gate shows
            p_gate.evaluate(f"() => localStorage.removeItem('assessment_{active_attempt_id}_time_left')")
            p_gate.goto(f"{TEST_FRONTEND_URL}/assessment/test/{active_attempt_id}")
            p_gate.wait_for_selector("button:has-text('BEGIN EXAMINATION')", timeout=15000)
            time.sleep(1.0)
            path3 = SCREENSHOTS_DIR / "assessment_test_gate_dark.png"
            p_gate.screenshot(path=str(path3), full_page=True)
            captured.append(path3)

            # ─────────────────────────────────────────────────────────────
            # 4. Active Assessment Workspace (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("4. Capturing Active Assessment Workspace (Desktop 1440x900 Dark)...")
            p_gate.click("button:has-text('BEGIN EXAMINATION')")
            p_gate.wait_for_selector("h3:has-text('Question Palette')", timeout=15000)
            time.sleep(1.0)
            
            # Select an option and mark for review
            options = p_gate.query_selector_all("label")
            if len(options) >= 3:
                options[2].click()
            time.sleep(0.5)

            p_gate.click("button:has-text('Mark for Review')")
            time.sleep(0.5)

            path4 = SCREENSHOTS_DIR / "assessment_test_workspace_dark.png"
            p_gate.screenshot(path=str(path4), full_page=True)
            captured.append(path4)

            # ─────────────────────────────────────────────────────────────
            # 5. Assessment Submit Confirmation Modal (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("5. Capturing Submit Confirmation Modal (Desktop 1440x900 Dark)...")
            p_gate.click("button:has-text('FINISH & SUBMIT')")
            p_gate.wait_for_selector("h3:has-text('Submit Examination Dossier?')", timeout=5000)
            time.sleep(0.5)
            path5 = SCREENSHOTS_DIR / "assessment_submit_modal_dark.png"
            p_gate.screenshot(path=str(path5), full_page=True)
            captured.append(path5)
            ctx_gate.close()

            # ─────────────────────────────────────────────────────────────
            # 6. Assessment Result Dossier (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("6. Capturing Assessment Result Dossier (Desktop 1440x900 Dark)...")
            p_res, ctx_res = setup_page(1440, 900, is_dark=True)
            p_res.goto(f"{TEST_FRONTEND_URL}/assessment/result/{eval_attempt_id}")
            p_res.wait_for_selector("h1:has-text('ASSESSMENT REPORT & DIAGNOSTICS')", timeout=15000)
            time.sleep(1.0)
            path6 = SCREENSHOTS_DIR / "assessment_result_dossier_dark.png"
            p_res.screenshot(path=str(path6), full_page=True)
            captured.append(path6)
            ctx_res.close()

            # ─────────────────────────────────────────────────────────────
            # 7. Placement Simulation Setup (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("7. Capturing Placement Simulation Setup (Desktop 1440x900 Dark)...")
            p_sim, ctx_sim = setup_page(1440, 900, is_dark=True)
            p_sim.goto(f"{TEST_FRONTEND_URL}/simulation")
            p_sim.wait_for_selector("h1:has-text('REAL PLACEMENT SIMULATION DRIVE')", timeout=15000)
            time.sleep(1.0)
            path7 = SCREENSHOTS_DIR / "placement_simulation_setup_dark.png"
            p_sim.screenshot(path=str(path7), full_page=True)
            captured.append(path7)

            # ─────────────────────────────────────────────────────────────
            # 8. Placement Simulation Active Workspace (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("8. Capturing Placement Simulation Active Workspace (Desktop 1440x900 Dark)...")
            p_sim.click("button:has-text('START PLACEMENT SIMULATION')")
            p_sim.wait_for_selector("h2:has-text('Aptitude')", timeout=15000)
            time.sleep(1.5)
            path8 = SCREENSHOTS_DIR / "placement_simulation_active_dark.png"
            p_sim.screenshot(path=str(path8), full_page=True)
            captured.append(path8)

            # ─────────────────────────────────────────────────────────────
            # 9. Placement Simulation Final Report (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("9. Capturing Placement Simulation Report (Desktop 1440x900 Dark)...")
            p_sim.click("button:has-text('FINISH & SUBMIT')")
            time.sleep(0.5)
            p_sim.click("button:has-text('Confirm & Finish')")
            p_sim.wait_for_selector("h1:has-text('PLACEMENT SIMULATION REPORT')", timeout=15000)
            time.sleep(1.0)
            path9 = SCREENSHOTS_DIR / "placement_simulation_report_dark.png"
            p_sim.screenshot(path=str(path9), full_page=True)
            captured.append(path9)
            ctx_sim.close()

            # ─────────────────────────────────────────────────────────────
            # 10. Interview Result Dossier /result (1440x900 Desktop, Dark)
            # ─────────────────────────────────────────────────────────────
            print("10. Capturing Interview Result Dossier (Desktop 1440x900 Dark)...")
            p_inv_res, ctx_inv_res = setup_page(1440, 900, is_dark=True)
            p_inv_res.goto(f"{TEST_FRONTEND_URL}/result")
            p_inv_res.wait_for_selector("h1:has-text('Interview Performance Report')", timeout=15000)
            time.sleep(1.0)
            path10 = SCREENSHOTS_DIR / "interview_result_dossier_dark.png"
            p_inv_res.screenshot(path=str(path10), full_page=True)
            captured.append(path10)
            ctx_inv_res.close()

            # ─────────────────────────────────────────────────────────────
            # 11. Theme Switched Workspace (/assessment light) (1440x900 Desktop, Light)
            # ─────────────────────────────────────────────────────────────
            print("11. Capturing Light Mode Assessment Dashboard (Desktop 1440x900 Light)...")
            p_light, ctx_light = setup_page(1440, 900, is_dark=False)
            p_light.goto(f"{TEST_FRONTEND_URL}/assessment")
            p_light.wait_for_selector("h1:has-text('MOCK ASSESSMENT PLATFORM')", timeout=15000)
            time.sleep(1.0)
            path11 = SCREENSHOTS_DIR / "theme_switched_workspace_light.png"
            p_light.screenshot(path=str(path11), full_page=True)
            captured.append(path11)
            ctx_light.close()

            # ─────────────────────────────────────────────────────────────
            # 12. Laptop Workspace (/assessment/result/:id) (1366x768 Laptop, Light)
            # ─────────────────────────────────────────────────────────────
            print("12. Capturing Laptop Workspace (Laptop 1366x768 Light)...")
            p_lap, ctx_lap = setup_page(1366, 768, is_dark=False)
            p_lap.goto(f"{TEST_FRONTEND_URL}/assessment/result/{eval_attempt_id}")
            p_lap.wait_for_selector("h1:has-text('ASSESSMENT REPORT & DIAGNOSTICS')", timeout=15000)
            time.sleep(1.0)
            path12 = SCREENSHOTS_DIR / "laptop_workspace_light.png"
            p_lap.screenshot(path=str(path12), full_page=True)
            captured.append(path12)
            ctx_lap.close()

            # ─────────────────────────────────────────────────────────────
            # 13. Mobile Assessment Test (375x812 Mobile, Dark)
            # ─────────────────────────────────────────────────────────────
            print("13. Capturing Mobile Assessment Test (Mobile 375x812 Dark)...")
            p_mob_test, ctx_mob_test = setup_page(375, 812, is_dark=True)
            p_mob_test.goto(f"{TEST_FRONTEND_URL}/assessment/test/{active_attempt_id}")
            p_mob_test.wait_for_selector("button:has-text('BEGIN EXAMINATION')", timeout=15000)
            p_mob_test.click("button:has-text('BEGIN EXAMINATION')")
            time.sleep(1.0)
            path13 = SCREENSHOTS_DIR / "mobile_assessment_test_dark.png"
            p_mob_test.screenshot(path=str(path13), full_page=True)
            captured.append(path13)
            ctx_mob_test.close()

            # ─────────────────────────────────────────────────────────────
            # 14. Mobile Simulation Setup (375x812 Mobile, Dark)
            # ─────────────────────────────────────────────────────────────
            print("14. Capturing Mobile Simulation Setup (Mobile 375x812 Dark)...")
            p_mob_sim, ctx_mob_sim = setup_page(375, 812, is_dark=True)
            p_mob_sim.goto(f"{TEST_FRONTEND_URL}/simulation")
            p_mob_sim.wait_for_selector("h1:has-text('REAL PLACEMENT SIMULATION DRIVE')", timeout=15000)
            time.sleep(1.0)
            path14 = SCREENSHOTS_DIR / "mobile_simulation_setup_dark.png"
            p_mob_sim.screenshot(path=str(path14), full_page=True)
            captured.append(path14)
            ctx_mob_sim.close()

            browser.close()

            print(f"[Stage 8.3.3] Captured {len(captured)} screenshots successfully.")

            # Mirror all screenshots to conversation artifact directory
            if CONV_ARTIFACTS_DIR.exists():
                print("[Stage 8.3.3] Mirroring screenshots to conversation artifact directory...")
                for s in captured:
                    dest = CONV_ARTIFACTS_DIR / s.name
                    shutil.copy2(s, dest)
                print(f"[Stage 8.3.3] Mirrored {len(captured)} screenshots to {CONV_ARTIFACTS_DIR}")

    finally:
        print("[Stage 8.3.3] Terminating frontend and backend servers...")
        try:
            frontend_server.shutdown()
        except Exception:
            pass
        try:
            backend_proc.terminate()
            backend_proc.wait(timeout=5)
        except Exception:
            try:
                backend_proc.kill()
            except Exception:
                pass
        print("[Stage 8.3.3] Cleanup complete.")


if __name__ == "__main__":
    main()
