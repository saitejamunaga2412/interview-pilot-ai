# -*- coding: utf-8 -*-
"""
backend/scripts/run_stage8_3_7_verification.py

Playwright automated browser verification for Stage 8.3.7:
- Resume & Career Readiness UI/UX Redesign
- Resume Dashboard: Real verified candidate statistics, active resume document summary, practice bridges.
- Upload Experience: Supported formats (PDF, DOCX), 5MB size limit, private storage notice.
- Extracted Skills & Data: Normalized identity, technical skills, practical experience & projects, academic credentials.
- ATS Scanner & Job Description Match: Target role evaluation, optional job description input, radial score gauge, category breakdown, detected vs missing keywords, evidence-backed issue findings with why-it-matters and how-to-improve guidance.
- History: Historical ATS analysis runs, timestamps, inspectable details.
- Empty State: Clean, informative experience for new candidates without a resume.
- Responsive Viewports: Desktop (1440x900), Laptop (1366x768), Mobile (375x812).
- Theme Verification: Dark and Light modes.
- Strict test database isolation on interview_ai_test.

Captures screenshots under artifacts/screenshots/stage8_3_7/ and mirrors to conversation artifact directory.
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
from datetime import datetime, timedelta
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
SCREENSHOTS_DIR = ROOT_DIR / "artifacts" / "screenshots" / "stage8_3_7"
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


def seed_verification_fixtures(sync_db, user_id, user_empty_id):
    """Seed authentic candidate resume and ATS analysis documents."""
    sec_now = datetime.utcnow()
    user_oid = ObjectId(user_id)
    empty_oid = ObjectId(user_empty_id)

    # 1. Candidate Alpha with uploaded resume and ATS analysis
    resume_data = {
        "name": "Alex Chen",
        "email": "alex.chen@interviewpilot.io",
        "phone": "+1 (555) 234-5678",
        "linkedin": "https://linkedin.com/in/alexchen-dev",
        "github": "https://github.com/alexchen-dev",
        "education": [
            {
                "degree": "Bachelor of Technology in Computer Science & Engineering",
                "institution": "State University of Technology"
            }
        ],
        "skills": ["Python", "FastAPI", "MongoDB", "React", "Docker", "Node.js", "Git", "REST API", "SQL"],
        "projects": [
            {
                "title": "Distributed Task Scheduler",
                "description": "Engineered an asynchronous distributed task executor with Redis and FastAPI.",
                "highlights": [
                    "Reduced pipeline latency by 45% using connection pooling",
                    "Implemented JWT role-based authentication and rate limiting"
                ]
            },
            {
                "title": "Algorithmic Code Sandbox",
                "description": "Built secure multi-language code evaluation runner using isolated worker sandboxes.",
                "highlights": [
                    "Handled concurrent execution across Python, C++, and Java",
                    "Integrated real-time streaming output using WebSockets"
                ]
            }
        ],
        "experience": [
            "Software Engineering Intern — Cloud Systems (Summer 2025): Developed high-throughput microservice endpoints using Python and FastAPI."
        ]
    }

    ats_analysis_payload = {
        "overall_score": 82,
        "category_scores": {
            "keyword_match": 80,
            "skills_alignment": 85,
            "experience_relevance": 75,
            "projects_relevance": 82,
            "content_quality": 80,
            "structure": 90,
            "formatting": 88,
            "education": 90
        },
        "detected_keywords": ["Python", "FastAPI", "MongoDB", "React", "Docker", "Git", "REST API", "SQL"],
        "missing_keywords": ["Kubernetes", "Redis", "CI/CD", "Testing"],
        "keyword_categories": {
            "Languages": {"detected": ["Python", "JavaScript", "SQL"], "missing": ["Go", "TypeScript"]},
            "Backend / Frameworks": {"detected": ["FastAPI", "REST API", "MongoDB"], "missing": ["Redis", "PostgreSQL"]},
            "Engineering / Tools": {"detected": ["Git", "Docker"], "missing": ["CI/CD", "Kubernetes", "Testing"]}
        },
        "missing_sections": [],
        "formatting_issues": [],
        "issues": [
            {
                "title": "Missing CI/CD & Deployment Stack Keywords",
                "category": "KEYWORDS",
                "severity": "high",
                "evidence": "Technologies not detected in skills: Kubernetes, CI/CD, Testing",
                "why_it_matters": "Enterprise recruitment software indexes candidate repositories and resumes against automated delivery tools.",
                "how_to_fix": "Add CI/CD pipelines (e.g. GitHub Actions) to your project descriptions ONLY if you have actual hands-on competence."
            },
            {
                "title": "Strengthen Quantifiable Outcomes in Second Project",
                "category": "PROJECTS",
                "severity": "medium",
                "evidence": "Example: 'Handled concurrent execution across Python, C++, and Java'",
                "why_it_matters": "Measurable scale figures (e.g. requests/sec or test coverage) convey verifiable technical impact.",
                "how_to_fix": "Specify verifiable throughput or test-case concurrency metrics where truthful."
            }
        ],
        "strengths": [
            "Strong core alignment on 8 essential software engineering technologies.",
            "Clear technical degree in Computer Science & Engineering.",
            "Well-documented distributed systems projects with measurable performance improvements."
        ],
        "recommendations": [
            "Highlight automated testing and continuous integration tooling where practiced.",
            "Maintain concise 1-page format with current bullet layout."
        ],
        "bullet_improvements": [
            {
                "current_bullet": "Handled concurrent execution across Python, C++, and Java",
                "problem": "Lacks specific throughput or scale metric",
                "why_it_matters": "Verifiable outcomes differentiate experienced candidates",
                "suggested_structure": "Action Verb + Concurrency Scale + Technologies + Benchmark Result"
            }
        ],
        "job_description_match": {
            "has_job_description": True,
            "required_skills_count": 8,
            "matched_skills": ["Python", "FastAPI", "Docker", "REST API", "SQL"],
            "partially_represented_skills": ["MongoDB"],
            "missing_skills": ["Kubernetes", "Redis"],
            "match_score": 75,
            "advice": "Truthful recommendation: add missing skills ONLY if you have actual hands-on competence with them. Never fabricate work experience or project accomplishments."
        },
        "normalized_resume": {
            "contact": {
                "name": "Alex Chen",
                "email": "alex.chen@interviewpilot.io",
                "phone": "+1 (555) 234-5678",
                "linkedin": "https://linkedin.com/in/alexchen-dev",
                "github": "https://github.com/alexchen-dev"
            }
        },
        "word_count": 420
    }

    # Upsert Candidate Alpha
    sync_db["users"].update_one(
        {"_id": user_oid},
        {
            "$set": {
                "name": "Alex Chen",
                "email": "alex.chen@interviewpilot.io",
                "status": "active",
                "career": {
                    "targetRole": "Software Engineer",
                    "resumeUrl": "/uploads/resumes/alex_chen_resume.pdf"
                },
                "resumeData": resume_data,
                "resumeUploadedAt": sec_now - timedelta(days=2)
            }
        },
        upsert=True
    )

    # Upsert Candidate Beta (empty state candidate)
    sync_db["users"].update_one(
        {"_id": empty_oid},
        {
            "$set": {
                "name": "Taylor Student",
                "email": "taylor.student@interviewpilot.io",
                "status": "active",
                "career": {"targetRole": "Software Engineer"}
            },
            "$unset": {
                "resumeData": "",
                "resumeUploadedAt": "",
                "resumeUrl": ""
            }
        },
        upsert=True
    )

    # Seed ATS history for Candidate Alpha
    sync_db["resumeanalyses"].delete_many({"userId": user_id})
    sync_db["resumeanalyses"].insert_many([
        {
            "userId": user_id,
            "filename": "alex_chen_resume.pdf",
            "targetRole": "Software Engineer",
            "jobDescription": "Seeking Software Engineer with Python, FastAPI, Docker, and Redis experience.",
            "overallScore": 82,
            "categoryScores": ats_analysis_payload["category_scores"],
            "analysis": ats_analysis_payload,
            "createdAt": sec_now - timedelta(hours=3),
            "updatedAt": sec_now - timedelta(hours=3)
        },
        {
            "userId": user_id,
            "filename": "alex_chen_v1.pdf",
            "targetRole": "Backend Developer",
            "overallScore": 76,
            "categoryScores": {
                "keyword_match": 72, "skills_alignment": 75, "experience_relevance": 75,
                "projects_relevance": 80, "content_quality": 75, "structure": 88,
                "formatting": 85, "education": 90
            },
            "analysis": {
                "overall_score": 76,
                "detected_keywords": ["Python", "FastAPI", "MongoDB"],
                "missing_keywords": ["Redis", "PostgreSQL", "Docker"],
                "recommendations": ["Add containerization experience if available"]
            },
            "createdAt": sec_now - timedelta(days=5),
            "updatedAt": sec_now - timedelta(days=5)
        }
    ])


def clean_verification_fixtures(sync_db, user_id, user_empty_id):
    """Clean seeded documents cleanly."""
    sync_db["users"].delete_one({"_id": ObjectId(user_id)})
    sync_db["users"].delete_one({"_id": ObjectId(user_empty_id)})
    sync_db["resumeanalyses"].delete_many({"userId": user_id})


def run_verification():
    from playwright.sync_api import sync_playwright
    from core.security import create_access_token

    print("=" * 70)
    print("STAGE 8.3.7 AUTOMATED BROWSER VERIFICATION (Playwright)")
    print("=" * 70)

    # 1. Connect to isolated MongoDB
    mongo = MongoClient(os.environ["MONGO_URI"])
    sync_db = mongo[os.environ["DB_NAME"]]
    assert "test" in os.environ["DB_NAME"], "Must run on test database"

    user_id = "6a240f93ad13b23e263211aa"
    user_empty_id = "6a8370000000000000000099"

    token_alpha = create_access_token({"id": user_id, "email": "alex.chen@interviewpilot.io", "name": "Alex Chen"})
    token_empty = create_access_token({"id": user_empty_id, "email": "taylor.student@interviewpilot.io", "name": "Taylor Student"})

    seed_verification_fixtures(sync_db, user_id, user_empty_id)
    print("[1/5] Seeded realistic test fixtures in interview_ai_test.")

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

            # Inject candidate token into localStorage
            page.goto(f"{TEST_FRONTEND_URL}/login")
            page.evaluate(f"""() => {{
                localStorage.setItem('token', '{token_alpha}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            # 1. Resume Dashboard (Desktop Dark)
            page.goto(f"{TEST_FRONTEND_URL}/resume?view=dashboard")
            page.wait_for_selector("h1:has-text('Resume & Career Readiness')")
            time.sleep(1.0)
            capture_screen(page, "01_resume_dashboard_desktop_dark.png")

            # 2. Upload Experience (Desktop Dark)
            page.click("button:has-text('Upload File')")
            page.wait_for_selector("h1:has-text('Upload Resume')")
            time.sleep(0.8)
            capture_screen(page, "05_resume_upload_desktop_dark.png")

            # 3. Extracted Credentials & Skills (Desktop Dark)
            page.click("button:has-text('Extracted Skills & Content')")
            page.wait_for_selector("h1:has-text('Extracted Resume Data')")
            time.sleep(0.8)
            capture_screen(page, "07_resume_extracted_content_dark.png")

            # 4. ATS Scanner with Job Description Input (Desktop Dark)
            page.click("button:has-text('ATS Scanner')")
            page.wait_for_selector("h1:has-text('Resume ATS Analyzer')")
            time.sleep(1.0)
            capture_screen(page, "08_resume_ats_analyzer_scanner_dark.png")

            # Scroll down to show Category Breakdown and Keywords
            page.evaluate("window.scrollTo(0, 480)")
            time.sleep(0.6)
            capture_screen(page, "09_resume_ats_report_category_scores_dark.png")

            # Scroll further to show Job Description Match Card
            page.evaluate("window.scrollTo(0, 950)")
            time.sleep(0.6)
            capture_screen(page, "10_resume_ats_job_description_match_dark.png")

            # 5. Analysis History (Desktop Dark)
            page.evaluate("window.scrollTo(0, 0)")
            page.click("button:has-text('Analysis History')")
            page.wait_for_selector("h1:has-text('ATS Analysis History')")
            time.sleep(0.8)
            capture_screen(page, "11_resume_analysis_history_dark.png")

            ctx_desktop_dark.close()

            # Viewport 2: Desktop (1440x900) - Light Mode
            print("\n  [Testing Viewport: Desktop 1440x900 - Light Mode]")
            ctx_desktop_light = browser.new_context(
                viewport={"width": 1440, "height": 900},
                color_scheme="light"
            )
            page_light = ctx_desktop_light.new_page()
            page_light.goto(f"{TEST_FRONTEND_URL}/login")
            page_light.evaluate(f"""() => {{
                localStorage.setItem('token', '{token_alpha}');
                localStorage.setItem('theme', 'light');
                document.documentElement.classList.remove('dark');
            }}""")

            # Resume Dashboard in Light Theme
            page_light.goto(f"{TEST_FRONTEND_URL}/resume?view=dashboard")
            page_light.wait_for_selector("h1:has-text('Resume & Career Readiness')")
            time.sleep(1.0)
            capture_screen(page_light, "02_resume_dashboard_desktop_light.png")

            # Resume Upload in Light Theme
            page_light.click("button:has-text('Upload File')")
            page_light.wait_for_selector("h1:has-text('Upload Resume')")
            time.sleep(0.8)
            capture_screen(page_light, "06_resume_upload_desktop_light.png")

            ctx_desktop_light.close()

            # Viewport 3: Laptop (1366x768) - Dark Mode
            print("\n  [Testing Viewport: Laptop 1366x768 - Dark Mode]")
            ctx_laptop = browser.new_context(
                viewport={"width": 1366, "height": 768},
                color_scheme="dark"
            )
            page_laptop = ctx_laptop.new_page()
            page_laptop.goto(f"{TEST_FRONTEND_URL}/login")
            page_laptop.evaluate(f"""() => {{
                localStorage.setItem('token', '{token_alpha}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            page_laptop.goto(f"{TEST_FRONTEND_URL}/resume?view=dashboard")
            page_laptop.wait_for_selector("h1:has-text('Resume & Career Readiness')")
            time.sleep(0.8)
            capture_screen(page_laptop, "03_resume_dashboard_laptop_dark.png")
            ctx_laptop.close()

            # Viewport 4: Mobile (375x812) - Dark Mode
            print("\n  [Testing Viewport: Mobile 375x812 - Dark Mode]")
            ctx_mobile = browser.new_context(
                viewport={"width": 375, "height": 812},
                color_scheme="dark",
                is_mobile=True
            )
            page_mobile = ctx_mobile.new_page()
            page_mobile.goto(f"{TEST_FRONTEND_URL}/login")
            page_mobile.evaluate(f"""() => {{
                localStorage.setItem('token', '{token_alpha}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            page_mobile.goto(f"{TEST_FRONTEND_URL}/resume?view=dashboard")
            page_mobile.wait_for_selector("h1:has-text('Resume & Career Readiness')")
            time.sleep(1.0)
            capture_screen(page_mobile, "04_resume_dashboard_mobile_dark.png")
            ctx_mobile.close()

            # Viewport 5: Empty State Candidate (Desktop Dark)
            print("\n  [Testing Empty State for Candidate Without Resume]")
            ctx_empty = browser.new_context(
                viewport={"width": 1440, "height": 900},
                color_scheme="dark"
            )
            page_empty = ctx_empty.new_page()
            page_empty.goto(f"{TEST_FRONTEND_URL}/login")
            page_empty.evaluate(f"""() => {{
                localStorage.setItem('token', '{token_empty}');
                localStorage.setItem('theme', 'dark');
                document.documentElement.classList.add('dark');
            }}""")

            page_empty.goto(f"{TEST_FRONTEND_URL}/resume?view=dashboard")
            page_empty.wait_for_selector("h3:has-text('No resume on file')")
            time.sleep(0.8)
            capture_screen(page_empty, "12_resume_dashboard_empty_state_dark.png")
            ctx_empty.close()

            browser.close()

        print("\n[5/5] Visual verification completed successfully across all viewports!")

    finally:
        # Cleanup servers and fixtures
        clean_verification_fixtures(sync_db, user_id, user_empty_id)
        httpd.shutdown()
        backend_proc.terminate()
        try:
            backend_proc.wait(timeout=5)
        except Exception:
            backend_proc.kill()
        print("  ✓ Test servers stopped and test fixtures cleaned up.")


if __name__ == "__main__":
    run_verification()
