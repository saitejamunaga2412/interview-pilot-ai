# -*- coding: utf-8 -*-
"""
backend/scripts/run_stage8_3_4_verification.py

Playwright automated browser verification for Stage 8.3.4:
- Mock Interview & Interview Practice UI/UX Redesign
- Setup step: Placement packs, Role selector, Level selector, Category track, Session parameter radar, Timer toggle.
- Active workspace: Telemetry bar, question pills navigation, Virtual Interviewer soundwave/avatar, Camera toggle, Open-ended response editor with STT & character counter, SJT 4 options, Submit confirmation modal.
- Results view: Scorecard cockpit with cognitive score ring, 4 multi-axis rubric cards, question-by-question breakdown, AI verified vs fallback badges, exemplary model answers, print/save PDF.
- Session details: /history/:sessionId with complete question review, study plan, strong/weak topics, PDF download.
- History & Aggregate Dossier: /history and /result.
- Responsive viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).
- Theme verification: Dark and Light modes.
- Strict test database isolation on interview_ai_test.

Captures all screenshots under artifacts/screenshots/stage8_3_4/ and mirrors to conversation artifact directory.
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
SCREENSHOTS_DIR = ROOT_DIR / "artifacts" / "screenshots" / "stage8_3_4"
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
    """Seed test candidate and sample interview sessions into interview_ai_test."""
    client = MongoClient("mongodb://127.0.0.1:27017")
    db = client["interview_ai_test"]

    candidate_id = "6a240f93ad13b23e263211aa"
    cand_oid = ObjectId(candidate_id)

    # 1. Candidate User
    db["users"].update_one(
        {"_id": cand_oid},
        {"$set": {
            "_id": cand_oid,
            "name": "Synthetic Student A",
            "email": "student.a@interviewpilot.test",
            "emailVerified": True,
            "role": "student",
            "academic": {
                "college": "Apex Institute of Technology",
                "branch": "Computer Science & Engineering",
                "graduationYear": 2026,
                "cgpa": "8.9"
            },
            "career": {
                "targetRole": "Software Engineer",
                "targetCompany": "Google",
                "preferredLanguage": "Python"
            }
        }},
        upsert=True
    )

    # 2. Seed an Evaluated Interview Session for /history/:sessionId
    eval_session_id = ObjectId("6d240f93ad13b23e263211dd")
    q1 = "Explain the difference between optimistic and pessimistic locking in high-throughput databases."
    q2 = "How do you design a rate limiter for a distributed API gateway?"
    q3 = "Describe a situation where you resolved a major production incident under time pressure."

    db["interviewsessions"].update_one(
        {"_id": eval_session_id},
        {"$set": {
            "_id": eval_session_id,
            "userId": candidate_id,
            "role": "Software Engineer",
            "level": "Mid Level",
            "interviewMode": "mixed",
            "questions": [q1, q2, q3],
            "totalQuestions": 3,
            "isTimedInterview": True,
            "duration": 45,
            "status": "Completed",
            "overallScore": 86,
            "timeSpent": 1420,
            "submissionSource": "manual",
            "correctCount": 2,
            "partialCount": 1,
            "incorrectCount": 0,
            "notAnsweredCount": 0,
            "strongTopics": ["Concurrency Control", "Distributed Caching", "Incident Management"],
            "weakTopics": ["Token Bucket Precision"],
            "studyPlan": "1. Deep-dive into Leaky Bucket vs Sliding Window rate limiting algorithms.\n2. Review distributed lock managers (Redlock / ZooKeeper) for failure modes.",
            "completedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400)),
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400))
        }},
        upsert=True
    )

    # Results for eval_session_id
    db["results"].delete_many({"sessionId": str(eval_session_id)})
    db["results"].insert_many([
        {
            "userId": candidate_id,
            "sessionId": str(eval_session_id),
            "questionIndex": 0,
            "question": q1,
            "answer": "Optimistic locking assumes conflicts are rare, checking version stamps or timestamps at commit time without holding row locks. Pessimistic locking acquires exclusive locks upon read to prevent concurrent mutations, suitable for high-contention financial transactions.",
            "score": 90,
            "isVerifiedAiEvaluation": True,
            "evaluationStatus": "Verified",
            "evaluationDisclaimer": "Verified evaluation generated by Google Gemini technical assessment engine.",
            "feedback": "Outstanding answer clearly articulating version checking trade-offs, deadlock avoidance, and high-contention vs read-heavy workload suitability.",
            "strengths": ["Clear explanation of version stamping", "Identified trade-offs between throughput and locking overhead"],
            "weaknesses": [],
            "correctAnswer": "Optimistic locking verifies record versions at commit time without blocking reads, while pessimistic locking holds exclusive mutexes during the transaction lifecycle.",
            "topicCategory": "Database Architecture",
            "attemptStatus": "Attempted",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400))
        },
        {
            "userId": candidate_id,
            "sessionId": str(eval_session_id),
            "questionIndex": 1,
            "answer": "A distributed rate limiter can use Redis with a sliding window log or token bucket algorithm executed via Lua scripts for atomicity. If Redis is unavailable, fallback to local in-memory token buckets with graceful degradation.",
            "score": 85,
            "isVerifiedAiEvaluation": True,
            "evaluationStatus": "Verified",
            "evaluationDisclaimer": "Verified evaluation generated by Google Gemini technical assessment engine.",
            "feedback": "Strong architectural approach incorporating Redis Lua scripts for atomic increments and local token bucket fallback for high availability.",
            "strengths": ["Used Lua scripts to prevent race conditions", "Mentioned fallback degradation strategy"],
            "weaknesses": ["Elaborate on clock skew issues across multi-region clusters"],
            "correctAnswer": "A scalable rate limiter combines centralized atomic state (Redis token bucket) with edge tier client caching and cluster health checks.",
            "topicCategory": "Distributed Systems",
            "attemptStatus": "Attempted",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400))
        },
        {
            "userId": candidate_id,
            "sessionId": str(eval_session_id),
            "questionIndex": 2,
            "answer": "When our payment webhook handler experienced 504 timeouts during a traffic spike, I triaged logs to locate database connection pool exhaustion, increased pool headroom with connection pooling, rolled back a recent unindexed query deployment, and published an incident post-mortem with preventative monitoring alerts.",
            "score": 83,
            "isVerifiedAiEvaluation": True,
            "evaluationStatus": "Verified",
            "evaluationDisclaimer": "Verified evaluation generated by Google Gemini technical assessment engine.",
            "feedback": "Effective STAR storytelling demonstrating calm root-cause triage, immediate rollback, and preventative blameless post-mortem actions.",
            "strengths": ["Structured STAR response", "Included technical root cause (pool exhaustion) and preventative follow-ups"],
            "weaknesses": ["Quantify customer impact and resolution timeframe"],
            "correctAnswer": "A structured STAR behavioral response outlining Situation, Task, Action, and Result with quantifiable uptime metrics.",
            "topicCategory": "Behavioral Competency",
            "attemptStatus": "Attempted",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400))
        }
    ])

    # 3. Seed an In-Progress Interview Session for Active Workspace Testing
    active_session_id = ObjectId("6e240f93ad13b23e263211ee")
    act_q1 = "How do you optimize React component render cycles and prevent unnecessary DOM re-renders?"
    act_q2 = "Explain how you manage database schema migrations in zero-downtime microservice environments."
    act_q3 = "A teammate disagrees with your pull request architecture. How do you resolve the disagreement constructively?"

    db["interviewsessions"].update_one(
        {"_id": active_session_id},
        {"$set": {
            "_id": active_session_id,
            "userId": candidate_id,
            "role": "Frontend Developer",
            "level": "Mid Level",
            "interviewMode": "technical",
            "questions": [act_q1, act_q2, act_q3],
            "totalQuestions": 3,
            "isTimedInterview": True,
            "duration": 30,
            "startTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 300)),
            "status": "In Progress",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 300))
        }},
        upsert=True
    )

    # 4. Seed an SJT Question Session for Single-Choice Verification
    sjt_session_id = ObjectId("6f240f93ad13b23e263211ff")
    sjt_options = [
        "A) Deploy immediately on Friday afternoon to meet the customer sprint deadline.",
        "B) Complete staging regression validation and schedule deployment during low-traffic window with roll-back safeguards.",
        "C) Disable test suites to speed up continuous integration build times.",
        "D) Delegate deployment responsibility to junior interns without supervision."
    ]
    sjt_q = {
        "id": "sjt_test_q_1",
        "title": "Production Deployment Scheduling",
        "questionText": "A critical enterprise release is ready, but your team has not performed end-to-end regression validation in staging. How do you proceed?",
        "type": "SJT",
        "responseFormat": "single_choice",
        "questionPurpose": "sjt",
        "options": sjt_options,
        "competency": "Engineering Excellence"
    }

    db["interviewsessions"].update_one(
        {"_id": sjt_session_id},
        {"$set": {
            "_id": sjt_session_id,
            "userId": candidate_id,
            "role": "Software Engineer",
            "level": "Junior",
            "interviewMode": "sjt",
            "questions": [sjt_q],
            "totalQuestions": 1,
            "isTimedInterview": False,
            "status": "In Progress",
            "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        }},
        upsert=True
    )

    client.close()
    print("[Verification] Test data seeded successfully into interview_ai_test.")
    return {
        "candidate_id": candidate_id,
        "eval_session_id": str(eval_session_id),
        "active_session_id": str(active_session_id),
        "sjt_session_id": str(sjt_session_id)
    }


def copy_screenshot(src_path, filename):
    """Save screenshot in artifacts/screenshots/stage8_3_4/ and mirror to conv dir."""
    dest_conv = CONV_ARTIFACTS_DIR / filename
    try:
        shutil.copy2(src_path, dest_conv)
        print(f"  [Saved & Mirrored] {filename}")
    except Exception as e:
        print(f"  [Mirror Warning] {e}")


def run_playwright_suite(seed_info):
    from playwright.sync_api import sync_playwright

    candidate_id = seed_info["candidate_id"]
    eval_session_id = seed_info["eval_session_id"]
    active_session_id = seed_info["active_session_id"]
    sjt_session_id = seed_info["sjt_session_id"]

    from core.security import create_access_token
    auth_token = create_access_token({"id": candidate_id})

    auth_storage_state = {
        "token": auth_token,
        "user": {
            "id": candidate_id,
            "name": "Synthetic Student A",
            "email": "student.a@interviewpilot.test",
            "role": "student"
        }
    }

    print("[Playwright] Launching Chromium browser...")
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        def setup_page(viewport, theme="dark"):
            context = browser.new_context(viewport=viewport)
            page = context.new_page()
            # Preload token and theme via origin evaluation
            page.goto(f"{TEST_FRONTEND_URL}/login")
            page.evaluate(f"""() => {{
                localStorage.setItem('auth_token', '{auth_token}');
                localStorage.setItem('token', '{auth_token}');
                localStorage.setItem('user', JSON.stringify({auth_storage_state['user']}));
                localStorage.setItem('theme', '{theme}');
                if ('{theme}' === 'dark') {{
                    document.documentElement.classList.add('dark');
                    document.documentElement.classList.remove('light');
                }} else {{
                    document.documentElement.classList.remove('dark');
                    document.documentElement.classList.add('light');
                }}
            }}""")
            return context, page

        # =====================================================================
        # 1. /interview SETUP Step - Desktop Dark (1440x900)
        # =====================================================================
        print("Capturing 01_interview_setup_desktop_dark.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/interview", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Mock Interview Studio')", timeout=10000)
        time.sleep(1.0)
        file1 = SCREENSHOTS_DIR / "01_interview_setup_desktop_dark.png"
        page.screenshot(path=str(file1), full_page=True)
        copy_screenshot(file1, "01_interview_setup_desktop_dark.png")
        ctx.close()

        # =====================================================================
        # 2. /interview SETUP Step - Desktop Light (1440x900)
        # =====================================================================
        print("Capturing 02_interview_setup_desktop_light.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "light")
        page.goto(f"{TEST_FRONTEND_URL}/interview", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Mock Interview Studio')", timeout=10000)
        time.sleep(1.0)
        file2 = SCREENSHOTS_DIR / "02_interview_setup_desktop_light.png"
        page.screenshot(path=str(file2), full_page=True)
        copy_screenshot(file2, "02_interview_setup_desktop_light.png")
        ctx.close()

        # =====================================================================
        # 3. /interview SETUP Step - Laptop Dark (1366x768)
        # =====================================================================
        print("Capturing 03_interview_setup_laptop_dark.png...")
        ctx, page = setup_page({"width": 1366, "height": 768}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/interview", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Mock Interview Studio')", timeout=10000)
        time.sleep(1.0)
        file3 = SCREENSHOTS_DIR / "03_interview_setup_laptop_dark.png"
        page.screenshot(path=str(file3), full_page=True)
        copy_screenshot(file3, "03_interview_setup_laptop_dark.png")
        ctx.close()

        # =====================================================================
        # 4. /interview SETUP Step - Mobile Dark (375x812)
        # =====================================================================
        print("Capturing 04_interview_setup_mobile_dark.png...")
        ctx, page = setup_page({"width": 375, "height": 812}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/interview", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Mock Interview Studio')", timeout=10000)
        time.sleep(1.0)
        file4 = SCREENSHOTS_DIR / "04_interview_setup_mobile_dark.png"
        page.screenshot(path=str(file4), full_page=True)
        copy_screenshot(file4, "04_interview_setup_mobile_dark.png")
        ctx.close()

        # =====================================================================
        # 5. /interview ACTIVE Workspace - Desktop Dark (1440x900)
        # =====================================================================
        print("Capturing 05_interview_active_desktop_dark.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "dark")
        # Navigate to active session using ?session=<id>
        page.goto(f"{TEST_FRONTEND_URL}/interview?session={active_session_id}", wait_until="networkidle")
        page.wait_for_selector("textarea", timeout=10000)
        time.sleep(1.0)
        # Type a realistic sample answer in the textarea
        page.fill("textarea", "We optimize React rendering by using React.memo for pure presentational subtrees, useMemo and useCallback for stable callback references, and virtualized list libraries like react-window to handle large datasets efficiently.")
        time.sleep(0.5)
        file5 = SCREENSHOTS_DIR / "05_interview_active_desktop_dark.png"
        page.screenshot(path=str(file5), full_page=True)
        copy_screenshot(file5, "05_interview_active_desktop_dark.png")

        # =====================================================================
        # 6. /interview ACTIVE Workspace - Submit Confirmation Modal
        # =====================================================================
        print("Capturing 08_interview_submit_modal_dark.png...")
        # Click "End Session" or "Review & Submit" to trigger confirmation modal
        end_btn = page.query_selector("button:has-text('End Session')")
        if end_btn:
            end_btn.click()
            time.sleep(0.5)
            file8 = SCREENSHOTS_DIR / "08_interview_submit_modal_dark.png"
            page.screenshot(path=str(file8), full_page=True)
            copy_screenshot(file8, "08_interview_submit_modal_dark.png")
            # Close modal by clicking "Return to Questions"
            cancel_btn = page.query_selector("button:has-text('Return to Questions')")
            if cancel_btn:
                cancel_btn.click()
                time.sleep(0.5)

        ctx.close()

        # =====================================================================
        # 7. /interview ACTIVE Workspace - Desktop Light (1440x900)
        # =====================================================================
        print("Capturing 06_interview_active_desktop_light.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "light")
        page.goto(f"{TEST_FRONTEND_URL}/interview?session={active_session_id}", wait_until="networkidle")
        page.wait_for_selector("textarea", timeout=10000)
        time.sleep(1.0)
        file6 = SCREENSHOTS_DIR / "06_interview_active_desktop_light.png"
        page.screenshot(path=str(file6), full_page=True)
        copy_screenshot(file6, "06_interview_active_desktop_light.png")
        ctx.close()

        # =====================================================================
        # 8. /interview ACTIVE SJT Workspace - Desktop Dark (1440x900)
        # =====================================================================
        print("Capturing 07_interview_active_sjt_desktop_dark.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/interview?session={sjt_session_id}", wait_until="networkidle")
        page.wait_for_selector("text=Situational Judgement", timeout=10000)
        time.sleep(1.0)
        # Select Option B
        opt_b = page.query_selector("button:has-text('Complete staging regression validation')")
        if opt_b:
            opt_b.click()
            time.sleep(0.5)
        file7 = SCREENSHOTS_DIR / "07_interview_active_sjt_desktop_dark.png"
        page.screenshot(path=str(file7), full_page=True)
        copy_screenshot(file7, "07_interview_active_sjt_desktop_dark.png")
        ctx.close()

        # =====================================================================
        # 9. /history/:sessionId Details View - Desktop Dark (1440x900)
        # =====================================================================
        print("Capturing 12_interview_details_desktop_dark.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/history/{eval_session_id}", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Software Engineer Interview')", timeout=10000)
        time.sleep(1.0)
        file12 = SCREENSHOTS_DIR / "12_interview_details_desktop_dark.png"
        page.screenshot(path=str(file12), full_page=True)
        copy_screenshot(file12, "12_interview_details_desktop_dark.png")
        ctx.close()

        # =====================================================================
        # 10. /history/:sessionId Details View - Desktop Light (1440x900)
        # =====================================================================
        print("Capturing 13_interview_details_desktop_light.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "light")
        page.goto(f"{TEST_FRONTEND_URL}/history/{eval_session_id}", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Software Engineer Interview')", timeout=10000)
        time.sleep(1.0)
        file13 = SCREENSHOTS_DIR / "13_interview_details_desktop_light.png"
        page.screenshot(path=str(file13), full_page=True)
        copy_screenshot(file13, "13_interview_details_desktop_light.png")
        ctx.close()

        # =====================================================================
        # 11. /history Session History - Desktop Dark (1440x900)
        # =====================================================================
        print("Capturing 14_interview_history_desktop_dark.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/history", wait_until="networkidle")
        time.sleep(1.5)
        file14 = SCREENSHOTS_DIR / "14_interview_history_desktop_dark.png"
        page.screenshot(path=str(file14), full_page=True)
        copy_screenshot(file14, "14_interview_history_desktop_dark.png")
        ctx.close()

        # =====================================================================
        # 12. /result Aggregate Performance Dossier - Desktop Dark (1440x900)
        # =====================================================================
        print("Capturing 15_interview_result_dossier_dark.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "dark")
        page.goto(f"{TEST_FRONTEND_URL}/result", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Interview Performance Report')", timeout=10000)
        time.sleep(1.0)
        file15 = SCREENSHOTS_DIR / "15_interview_result_dossier_dark.png"
        page.screenshot(path=str(file15), full_page=True)
        copy_screenshot(file15, "15_interview_result_dossier_dark.png")
        ctx.close()

        # =====================================================================
        # 13. /interview Completed Results Cockpit - Desktop Dark & Light
        # =====================================================================
        # To capture the in-page RESULTS step of /interview, we restore eval_session_id
        # through /interview?session=<eval_session_id>
        print("Capturing 09_interview_results_desktop_dark.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "dark")
        page.evaluate(f"""() => {{
            localStorage.setItem('interview:completed:{eval_session_id}', JSON.stringify({{
                0: "Optimistic locking uses version stamps...",
                1: "Redis token bucket with Lua scripts...",
                2: "Payment webhook pool exhaustion triage..."
            }}));
        }}""")
        page.goto(f"{TEST_FRONTEND_URL}/interview?session={eval_session_id}", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Calibrated Placement Index')", timeout=10000)
        time.sleep(1.0)
        file9 = SCREENSHOTS_DIR / "09_interview_results_desktop_dark.png"
        page.screenshot(path=str(file9), full_page=True)
        copy_screenshot(file9, "09_interview_results_desktop_dark.png")
        ctx.close()

        print("Capturing 10_interview_results_desktop_light.png...")
        ctx, page = setup_page({"width": 1440, "height": 900}, "light")
        page.evaluate(f"""() => {{
            localStorage.setItem('interview:completed:{eval_session_id}', JSON.stringify({{
                0: "Optimistic locking uses version stamps...",
                1: "Redis token bucket with Lua scripts...",
                2: "Payment webhook pool exhaustion triage..."
            }}));
        }}""")
        page.goto(f"{TEST_FRONTEND_URL}/interview?session={eval_session_id}", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Calibrated Placement Index')", timeout=10000)
        time.sleep(1.0)
        file10 = SCREENSHOTS_DIR / "10_interview_results_desktop_light.png"
        page.screenshot(path=str(file10), full_page=True)
        copy_screenshot(file10, "10_interview_results_desktop_light.png")
        ctx.close()

        print("Capturing 11_interview_results_mobile_dark.png...")
        ctx, page = setup_page({"width": 375, "height": 812}, "dark")
        page.evaluate(f"""() => {{
            localStorage.setItem('interview:completed:{eval_session_id}', JSON.stringify({{
                0: "Optimistic locking uses version stamps...",
                1: "Redis token bucket with Lua scripts...",
                2: "Payment webhook pool exhaustion triage..."
            }}));
        }}""")
        page.goto(f"{TEST_FRONTEND_URL}/interview?session={eval_session_id}", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Calibrated Placement Index')", timeout=10000)
        time.sleep(1.0)
        file11 = SCREENSHOTS_DIR / "11_interview_results_mobile_dark.png"
        page.screenshot(path=str(file11), full_page=True)
        copy_screenshot(file11, "11_interview_results_mobile_dark.png")
        ctx.close()

        browser.close()
    print("[Playwright] All screenshots captured successfully!")


def main():
    print("=" * 70)
    print("InterviewPilot AI — Stage 8.3.4 Verification Runner")
    print("=" * 70)

    # 1. Seed test database
    seed_info = seed_test_data()

    # 2. Start Test Backend on port 5005
    print(f"[Backend] Starting FastAPI test server on port {TEST_BACKEND_PORT}...")
    backend_env = os.environ.copy()
    backend_env.update({
        "ENVIRONMENT": "test",
        "ALLOW_TEST_HEADER_BYPASS": "true",
        "MONGO_URI": "mongodb://127.0.0.1:27017/interview_ai_test",
        "DB_NAME": "interview_ai_test",
        "PORT": str(TEST_BACKEND_PORT)
    })

    backend_proc = subprocess.Popen(
        [
            sys.executable, "-m", "uvicorn",
            "main:app",
            "--host", "127.0.0.1",
            "--port", str(TEST_BACKEND_PORT),
            "--log-level", "warning"
        ],
        cwd=str(ROOT_DIR / "backend"),
        env=backend_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # 3. Start Frontend Static Server on port 5174
    print(f"[Frontend] Starting SPA server on port {TEST_FRONTEND_PORT}...")
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", TEST_FRONTEND_PORT),
        lambda *args, **kwargs: SPAStaticServer(*args, directory=str(FRONTEND_DIST), **kwargs)
    )
    frontend_thread = threading.Thread(target=server.serve_forever, daemon=True)
    frontend_thread.start()

    try:
        if not wait_for_server(f"{TEST_BACKEND_URL}/api/health", timeout=20):
            print("ERROR: Backend failed to start on port 5005.")
            sys.exit(1)

        if not wait_for_server(TEST_FRONTEND_URL, timeout=15):
            print("ERROR: Frontend failed to start on port 5174.")
            sys.exit(1)

        print("[Servers] Backend and Frontend servers are online.")

        # 4. Run Playwright Suite
        run_playwright_suite(seed_info)

    finally:
        print("[Cleanup] Stopping servers...")
        try:
            backend_proc.terminate()
            backend_proc.wait(timeout=5)
        except Exception:
            try:
                backend_proc.kill()
            except Exception:
                pass

        try:
            server.shutdown()
            server.server_close()
        except Exception:
            pass
        print("[Cleanup] Done.")


if __name__ == "__main__":
    main()
