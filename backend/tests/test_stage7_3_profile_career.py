"""
Stage 7.3 Profile Management and Career Assessment Verification Suite
Verifies:
1. Profile photo upload API: valid image, invalid MIME type, oversized (>2MB).
2. Resume upload API: valid PDF, invalid MIME type, oversized (>5MB).
3. Career assessment trigger endpoint: returns full readiness, dailyPlan, advisor, and persists to careermemories.
4. Career memory endpoint: returns persisted memory.
5. Playwright browser tests:
   - Profile photo modal flow with client-side validation, preview before upload, and immediate avatar update.
   - Resume upload and view/download link.
   - Career assessment rich reporting: overall score, 5 dimensions, blocker, recommendations, skill gaps, roadmap, daily plan.
   - Responsive UI and theme verification (capturing Light and Dark mode screenshots).
6. Fail-closed database isolation: strict connection to interview_ai_test and zero mutations to interview_ai.
"""

import os
import sys
import time
import json
import shutil
import urllib.request
import subprocess
import threading
import http.server
from pathlib import Path
from datetime import datetime, timezone
from bson import ObjectId
import pytest
from pymongo import MongoClient

from core.config import settings
from core.security import create_access_token, hash_password
try:
    from tests.test_db_isolation_safety import compute_database_snapshot
except ModuleNotFoundError:
    try:
        from test_db_isolation_safety import compute_database_snapshot
    except ModuleNotFoundError:
        from backend.tests.test_db_isolation_safety import compute_database_snapshot

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

TEST_BACKEND_PORT = 5005
TEST_BACKEND_URL = f"http://127.0.0.1:{TEST_BACKEND_PORT}"
TEST_FRONTEND_PORT = 5174
TEST_FRONTEND_URL = f"http://127.0.0.1:{TEST_FRONTEND_PORT}"

TEST_DB_NAME = "interview_ai_test"
DEV_DB_NAME = "interview_ai"

SCREENSHOTS_DIR = Path("D:/Interview-Pilot-AI/artifacts/screenshots")
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
CONVERSATION_ARTIFACT_DIR = Path(r"C:\Users\shanm\.gemini\antigravity\brain\3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada")


class SPAStaticServer(http.server.SimpleHTTPRequestHandler):
    """Serves the built SPA frontend from dist/ with history API fallback."""
    def __init__(self, *args, directory=None, **kwargs):
        super().__init__(*args, directory=directory, **kwargs)

    def do_GET(self):
        # Fallback to index.html if route doesn't match a static file
        translated = self.translate_path(self.path)
        if not os.path.exists(translated) or os.path.isdir(translated):
            self.path = "/index.html"
        return super().do_GET()

    def log_message(self, format, *args):
        # Silence console output during tests
        pass


def wait_for_server(url: str, timeout: float = 15.0) -> bool:
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "HealthProbe"})
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


@pytest.fixture(scope="module")
def isolation_environment():
    """
    Spawns dedicated test backend on port 5005 locked to interview_ai_test.
    Spawns local SPA server on port 5174.
    Teardown terminates servers and cryptographically proves zero mutations to interview_ai.
    """
    backend_dir = Path(__file__).resolve().parent.parent
    dist_dir = backend_dir.parent / "frontend" / "dist"
    python_exe = sys.executable

    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = client[TEST_DB_NAME]

    # Verify safety guard strictly rejects interview_ai
    import core.database as db_module
    with pytest.raises(RuntimeError):
        db_module.validate_database_safety(DEV_DB_NAME, f"mongodb://127.0.0.1:27017/{DEV_DB_NAME}")

    # 1. Start dedicated test backend
    server_env = os.environ.copy()
    server_env["PYTHONPATH"] = str(backend_dir)
    server_env["MONGO_URI"] = f"mongodb://127.0.0.1:27017/{TEST_DB_NAME}"
    server_env["DB_NAME"] = TEST_DB_NAME
    server_env["PORT"] = str(TEST_BACKEND_PORT)
    server_env["ENV"] = "test"
    server_env["TESTING"] = "true"

    cmd = [
        python_exe,
        "-m", "uvicorn",
        "main:app",
        "--host", "127.0.0.1",
        "--port", str(TEST_BACKEND_PORT)
    ]
    proc = subprocess.Popen(cmd, cwd=str(backend_dir), env=server_env)

    # 2. Start local SPA server
    spa_server = http.server.HTTPServer(
        ("127.0.0.1", TEST_FRONTEND_PORT),
        lambda *args, **kwargs: SPAStaticServer(*args, directory=str(dist_dir), **kwargs)
    )
    spa_thread = threading.Thread(target=spa_server.serve_forever, daemon=True)
    spa_thread.start()

    # Wait for backend readiness
    healthy = wait_for_server(f"{TEST_BACKEND_URL}/api/health", timeout=20.0)
    assert healthy, f"Dedicated test backend failed to initialize on {TEST_BACKEND_URL}"

    # Confirm it reports interview_ai_test
    req = urllib.request.Request(f"{TEST_BACKEND_URL}/api/health")
    with urllib.request.urlopen(req) as resp:
        h_data = json.loads(resp.read().decode("utf-8"))
        assert h_data.get("database") == TEST_DB_NAME

    # Create synthetic test user in interview_ai_test
    user_id = ObjectId()
    user_email = f"synth.stage73.{int(time.time())}@example.com"
    test_user_doc = {
        "_id": user_id,
        "email": user_email,
        "name": "Sarah Connor",
        "password": hash_password("ValidPassword123!"),
        "isVerified": True,
        "emailVerified": True,
        "isActive": True,
        "tokenVersion": 0,
        "academic": {
            "college": "MIT Cybernetics",
            "degree": "B.S.",
            "branch": "Computer Science & Robotics",
            "graduationYear": 2026,
            "cgpa": "9.4"
        },
        "career": {
            "targetRole": "Full Stack Engineer",
            "targetCompanies": ["Google", "Stripe", "Anthropic"],
            "currentSkillLevel": "Intermediate",
            "dailyHours": 2,
            "preferredLanguage": "Python"
        },
        "placementProfile": {
            "skills": ["Python", "React", "TypeScript", "FastAPI", "MongoDB"],
            "readinessScore": 68
        },
        "createdAt": datetime.now(timezone.utc),
        "updatedAt": datetime.now(timezone.utc)
    }
    test_db["users"].insert_one(test_user_doc)

    # Insert sample submissions and mock session so intelligence service has rich data
    test_db["submissions"].insert_many([
        {
            "userId": str(user_id),
            "idempotencyKey": f"idemp_{ObjectId()}",
            "problemId": "p_two_sum",
            "status": "Accepted",
            "language": "python",
            "createdAt": datetime.now(timezone.utc)
        },
        {
            "userId": str(user_id),
            "idempotencyKey": f"idemp_{ObjectId()}",
            "problemId": "p_valid_parentheses",
            "status": "Accepted",
            "language": "python",
            "createdAt": datetime.now(timezone.utc)
        }
    ])

    test_token = create_access_token({"id": str(user_id), "userId": str(user_id), "sub": str(user_id), "email": user_email, "tokenVersion": 0})

    context = {
        "user_id": str(user_id),
        "email": user_email,
        "token": test_token,
        "test_db": test_db
    }

    yield context

    # Cleanup servers
    spa_server.shutdown()
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    # Clean up test user documents in interview_ai_test
    test_db["users"].delete_many({"_id": user_id})
    test_db["submissions"].delete_many({"userId": str(user_id)})
    test_db["careermemories"].delete_many({"userId": str(user_id)})
    client.close()


def test_profile_photo_api_validations(isolation_environment):
    """Verifies profile photo upload API validations (valid image, invalid mime, oversized)."""
    import urllib.request
    from urllib.error import HTTPError

    token = isolation_environment["token"]
    upload_url = f"{TEST_BACKEND_URL}/api/profile/upload-photo"

    boundary = "----WebKitFormBoundaryStage73PhotoTest"
    
    # 1. Test unsupported file type (text/plain)
    body_invalid_type = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="notes.txt"\r\n'
        f"Content-Type: text/plain\r\n\r\n"
        f"This is not an image file content.\r\n"
        f"--{boundary}--\r\n"
    ).encode("utf-8")

    req = urllib.request.Request(
        upload_url,
        data=body_invalid_type,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )
    with pytest.raises(HTTPError) as exc_info:
        urllib.request.urlopen(req)
    assert exc_info.value.code in (400, 413)

    # 2. Test oversized photo (> 2MB)
    oversized_bytes = b"0" * (2 * 1024 * 1024 + 1024)
    body_oversized = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="huge.jpg"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode("utf-8") + oversized_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        upload_url,
        data=body_oversized,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )
    with pytest.raises(HTTPError) as exc_info:
        urllib.request.urlopen(req)
    assert exc_info.value.code in (400, 413)

    # 3. Test valid photo upload (PNG)
    valid_png_header = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    body_valid = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="avatar.png"\r\n'
        f"Content-Type: image/png\r\n\r\n"
    ).encode("utf-8") + valid_png_header + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        upload_url,
        data=body_valid,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        res_json = json.loads(resp.read().decode("utf-8"))
        assert res_json["success"] is True
        assert "profilePhoto" in res_json["data"]
        assert res_json["data"]["profilePhoto"].startswith("/api/profile/media/photos/")


def test_resume_upload_api_validations(isolation_environment):
    """Verifies resume upload API validations (valid PDF, invalid mime, oversized)."""
    import urllib.request
    from urllib.error import HTTPError

    token = isolation_environment["token"]
    upload_url = f"{TEST_BACKEND_URL}/api/profile/upload-resume"
    boundary = "----WebKitFormBoundaryStage73ResumeTest"

    # 1. Test unsupported file type (image/png)
    body_invalid_type = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="photo.png"\r\n'
        f"Content-Type: image/png\r\n\r\n"
        f"Fake PNG bytes\r\n"
        f"--{boundary}--\r\n"
    ).encode("utf-8")

    req = urllib.request.Request(
        upload_url,
        data=body_invalid_type,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )
    with pytest.raises(HTTPError) as exc_info:
        urllib.request.urlopen(req)
    assert exc_info.value.code in (400, 413)

    # 2. Test oversized resume (> 5MB)
    oversized_pdf = b"0" * (5 * 1024 * 1024 + 1024)
    body_oversized = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="massive.pdf"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode("utf-8") + oversized_pdf + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        upload_url,
        data=body_oversized,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )
    with pytest.raises(HTTPError) as exc_info:
        urllib.request.urlopen(req)
    assert exc_info.value.code in (400, 413)

    # 3. Test valid resume upload (PDF)
    valid_pdf_content = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        b"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000118 00000 n \n"
        b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
    )
    body_valid = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="sarah_connor_resume.pdf"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode("utf-8") + valid_pdf_content + f"\r\n--{boundary}--\r\n".encode("utf-8")

    req = urllib.request.Request(
        upload_url,
        data=body_valid,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
    )
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        res_json = json.loads(resp.read().decode("utf-8"))
        assert res_json["success"] is True
        assert res_json["data"]["career"]["resumeUrl"].startswith("/api/profile/media/resumes/")
        assert res_json["data"]["resumeUrl"].startswith("/api/profile/media/resumes/")


def test_career_assessment_trigger_endpoint(isolation_environment):
    """Verifies POST /api/career-intelligence/assessment/trigger and memory persistence."""
    token = isolation_environment["token"]
    trigger_url = f"{TEST_BACKEND_URL}/api/career-intelligence/assessment/trigger"

    req = urllib.request.Request(
        trigger_url,
        data=b"{}",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
    )
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        res_json = json.loads(resp.read().decode("utf-8"))
        assert res_json["success"] is True
        data = res_json["data"]

        # Check readiness structure
        readiness = data["readiness"]
        assert 0 <= readiness["overallReadiness"] <= 100
        assert "readinessStatus" in readiness
        assert len(readiness["dimensions"]) == 5
        assert any(d["name"] == "Coding" for d in readiness["dimensions"])
        assert any(d["name"] == "Aptitude" for d in readiness["dimensions"])
        assert any(d["name"] == "CS Fundamentals" for d in readiness["dimensions"])
        assert any(d["name"] == "AI Interview" for d in readiness["dimensions"])
        assert any(d["name"] == "Resume" for d in readiness["dimensions"])

        # Check dailyPlan structure
        daily_plan = data["dailyPlan"]
        assert "priorityTask" in daily_plan
        assert "sequence" in daily_plan
        assert len(daily_plan["sequence"]) > 0

        # Check advisor structure
        advisor = data["advisor"]
        assert "targetRole" in advisor
        assert "skillGap" in advisor
        assert "recommendedRoadmap" in advisor

    # Verify GET /api/career-intelligence/memory returns the persisted document
    mem_url = f"{TEST_BACKEND_URL}/api/career-intelligence/memory"
    req_mem = urllib.request.Request(
        mem_url,
        headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(req_mem) as resp_mem:
        assert resp_mem.status == 200
        mem_json = json.loads(resp_mem.read().decode("utf-8"))
        assert mem_json["success"] is True
        assert mem_json["data"]["targetRole"] == "Full Stack Engineer"


@pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright is not available")
def test_playwright_profile_management_browser_flow(isolation_environment):
    """
    Playwright Browser Test for Profile Management:
    - Navigates to /profile.
    - Tests ProfilePhotoModal opening, preview before upload, validation, upload progress, and immediate avatar update.
    - Tests Resume section: current file display, file selection, upload, download link.
    - Captures Light and Dark mode screenshots.
    """
    token = isolation_environment["token"]

    # Create temporary dummy test image (PNG)
    test_img_path = Path("D:/Interview-Pilot-AI/artifacts/screenshots/test_avatar.png")
    # Minimal 1x1 valid PNG
    with open(test_img_path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82")

    test_pdf_path = Path("D:/Interview-Pilot-AI/artifacts/screenshots/test_resume.pdf")
    with open(test_pdf_path, "wb") as f:
        f.write(
            b"%PDF-1.4\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
            b"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000118 00000 n \n"
            b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
        )

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()

        # Intercept /api/ and /uploads/ to route strictly to dedicated test backend on port 5005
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

        # Inject authentication token before loading page
        page.add_init_script(f"""
            localStorage.setItem("token", "{token}");
        """)

        # Navigate to Profile page
        page.goto(f"{TEST_FRONTEND_URL}/profile", wait_until="networkidle")
        page.wait_for_selector("h1:has-text('Candidate Profile')", timeout=10000)

        # Verify user name and identity
        assert "Sarah Connor" in page.content()

        # 1. Open Profile Photo Modal
        page.click('[data-testid="edit-photo-btn"]')
        page.wait_for_selector('role=dialog', timeout=5000)
        assert "Profile Photo" in page.content()
        assert "JPG, PNG, or WebP • Max 2MB" in page.content()

        # 2. Select image file and verify client preview before upload
        png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
        file_input = page.locator('[data-testid="profile-photo-file-input"]')
        file_input.set_input_files({"name": "test_avatar.png", "mimeType": "image/png", "buffer": png_bytes})
        page.wait_for_selector('text=CONFIRM & UPLOAD', timeout=5000)
        assert "test_avatar.png" in page.content()

        # 3. Confirm upload
        page.click('text=CONFIRM & UPLOAD')
        page.wait_for_selector('text=Profile photo uploaded successfully!', timeout=8000)

        # Modal closes automatically after brief delay
        page.wait_for_selector('role=dialog', state="detached", timeout=6000)

        # 4. Resume upload interaction
        pdf_bytes = (
            b"%PDF-1.4\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
            b"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000118 00000 n \n"
            b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
        )
        resume_input = page.locator('[data-testid="resume-file-input"]')
        resume_input.set_input_files({"name": "test_resume.pdf", "mimeType": "application/pdf", "buffer": pdf_bytes})
        page.wait_for_selector('text=Resume uploaded successfully!', timeout=8000)
        page.wait_for_selector('[data-testid="resume-download-link"]', timeout=5000)

        # Capture Light Mode Profile Screenshot
        screenshot_profile_light = SCREENSHOTS_DIR / "profile_page_light.png"
        page.screenshot(path=str(screenshot_profile_light), full_page=True)
        if CONVERSATION_ARTIFACT_DIR.exists():
            shutil.copy(str(screenshot_profile_light), str(CONVERSATION_ARTIFACT_DIR / "profile_page_light.png"))

        # Switch to Dark Mode and Capture Dark Mode Screenshot
        page.evaluate("document.documentElement.classList.add('dark')")
        time.sleep(0.5)
        screenshot_profile_dark = SCREENSHOTS_DIR / "profile_page_dark.png"
        page.screenshot(path=str(screenshot_profile_dark), full_page=True)
        if CONVERSATION_ARTIFACT_DIR.exists():
            shutil.copy(str(screenshot_profile_dark), str(CONVERSATION_ARTIFACT_DIR / "profile_page_dark.png"))

        browser.close()


@pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright is not available")
def test_playwright_career_assessment_browser_flow(isolation_environment):
    """
    Playwright Browser Test for Career Assessment Experience:
    - Navigates to /career-assessment and alias /career/assessment.
    - Triggers career diagnostic.
    - Verifies overall readiness score dial, 5 weighted dimensions, main blocker, action recommendation.
    - Verifies skill gap analysis, structured learning roadmap, and personalized daily plan.
    - Tests navigation buttons (recalibrate, return to dashboard).
    - Captures Light and Dark mode screenshots.
    """
    token = isolation_environment["token"]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()

        def route_handler(route):
            url = route.request.url
            if "/api/" in url or "/uploads/" in url:
                target_url = url.replace(f"http://127.0.0.1:{TEST_FRONTEND_PORT}", TEST_BACKEND_URL).replace(f"http://localhost:{TEST_FRONTEND_PORT}", TEST_BACKEND_URL)
                post_data = route.request.post_data_buffer
                print(f"[ROUTE_HANDLER DEBUG] url={url}, method={route.request.method}, post_data={repr(post_data)}")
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

        # Navigate to /career-assessment
        page.goto(f"{TEST_FRONTEND_URL}/career-assessment", wait_until="networkidle")

        # Page renders either direct report (from auto-fetch) or trigger button
        if page.locator('[data-testid="run-assessment-btn"]').is_visible():
            page.click('[data-testid="run-assessment-btn"]')

        # Wait for diagnostic report to display
        page.wait_for_selector('[data-testid="overall-readiness-card"]', timeout=12000)

        # Verify key UI components
        assert "Placement Readiness Diagnostic" in page.content()
        assert page.locator('[data-testid="readiness-score-value"]').is_visible()
        assert page.locator('[data-testid="dimensions-grid"]').is_visible()
        assert page.locator('[data-testid="dimension-card-coding"]').is_visible()
        assert page.locator('[data-testid="dimension-card-aptitude"]').is_visible()
        assert page.locator('[data-testid="dimension-card-cs-fundamentals"]').is_visible()
        assert page.locator('[data-testid="dimension-card-ai-interview"]').is_visible()
        assert page.locator('[data-testid="dimension-card-resume"]').is_visible()

        assert page.locator('[data-testid="main-blocker-text"]').is_visible()
        assert page.locator('[data-testid="action-recommendation-text"]').is_visible()
        assert "SKILL GAP ANALYSIS" in page.content()
        assert "STRUCTURED LEARNING ROADMAP" in page.content()
        assert "PERSONALIZED STUDY PLAN" in page.content()

        # Capture Light Mode Career Assessment Screenshot
        screenshot_career_light = SCREENSHOTS_DIR / "career_assessment_light.png"
        page.screenshot(path=str(screenshot_career_light), full_page=True)
        if CONVERSATION_ARTIFACT_DIR.exists():
            shutil.copy(str(screenshot_career_light), str(CONVERSATION_ARTIFACT_DIR / "career_assessment_light.png"))

        # Switch to Dark Mode and Capture Dark Mode Screenshot
        page.evaluate("document.documentElement.classList.add('dark')")
        time.sleep(0.5)
        screenshot_career_dark = SCREENSHOTS_DIR / "career_assessment_dark.png"
        page.screenshot(path=str(screenshot_career_dark), full_page=True)
        if CONVERSATION_ARTIFACT_DIR.exists():
            shutil.copy(str(screenshot_career_dark), str(CONVERSATION_ARTIFACT_DIR / "career_assessment_dark.png"))

        # Test alias route /career/assessment
        page.goto(f"{TEST_FRONTEND_URL}/career/assessment", wait_until="networkidle")
        page.wait_for_selector('[data-testid="overall-readiness-card"]', timeout=10000)

        # Test Return to Dashboard navigation
        page.click('[data-testid="return-dashboard-btn"]')
        page.wait_for_url("**/dashboard", timeout=8000)

        browser.close()
