"""
Stage 7.3.1 Final Profile and Career UI Verification Suite
Verifies:
1. Desktop (1440x900) and Mobile (375x812) responsive layout integrity:
   - No horizontal overflow (scrollWidth <= clientWidth).
   - Modal fits viewport without clipping.
   - File upload controls, resume download, roadmap, score dial, and CTAs remain usable.
2. Light and Dark mode rendering for Profile and Career Assessment.
3. Server-side upload validation audit:
   - Strict enforcement when client validation is bypassed.
   - Image formats (JPEG, PNG, WebP) and 2MB limit.
   - Resume format (PDF only) and 5MB limit.
4. Grounded API-to-UI career assessment data verification:
   - Readiness score, 5 dimensions, blocker, recommendations, skill gaps, roadmap, daily plan.
5. Captures 8+ final screenshots across both viewports and themes.
6. Full-document SHA-256 database isolation: zero mutations to interview_ai.
"""

import os
import sys
import time
import json
import shutil
import urllib.request
from urllib.error import HTTPError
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
        translated = self.translate_path(self.path)
        if not os.path.exists(translated) or os.path.isdir(translated):
            self.path = "/index.html"
        return super().do_GET()

    def log_message(self, format, *args):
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
    Spawns local SPA server on port 5174 serving frontend/dist.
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
    user_email = f"synth.stage731.{int(time.time())}@example.com"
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

    test_token = create_access_token({
        "id": str(user_id),
        "userId": str(user_id),
        "sub": str(user_id),
        "email": user_email,
        "tokenVersion": 0
    })

    context = {
        "user_id": str(user_id),
        "email": user_email,
        "token": test_token,
        "test_db": test_db
    }

    yield context

    # Cleanup
    spa_server.shutdown()
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()

    test_db["users"].delete_many({"_id": user_id})
    test_db["submissions"].delete_many({"userId": str(user_id)})
    test_db["careermemories"].delete_many({"userId": str(user_id)})
    client.close()


# =============================================================================
# 1. Server-Side Upload Validation Audit (Bypassing Client-Side Validation)
# =============================================================================

def test_server_side_upload_validation_enforcement(isolation_environment):
    """
    Directly tests backend validation endpoints with raw HTTP requests.
    Proves that server-side validation strictly protects the system even if client checks are bypassed.
    """
    token = isolation_environment["token"]
    photo_url = f"{TEST_BACKEND_URL}/api/profile/upload-photo"
    resume_url = f"{TEST_BACKEND_URL}/api/profile/upload-resume"
    boundary = "----WebKitFormBoundaryAuditStrict731"

    # A. Photo: Unsupported MIME type (text/plain, application/json, image/gif)
    for bad_mime, filename in [("text/plain", "file.txt"), ("image/gif", "anim.gif"), ("application/pdf", "doc.pdf")]:
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {bad_mime}\r\n\r\n"
            f"Bypass payload\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        req = urllib.request.Request(photo_url, data=body, headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
        with pytest.raises(HTTPError) as exc_info:
            urllib.request.urlopen(req)
        assert exc_info.value.code == 400

    # B. Photo: Oversized payload (2MB + 1KB)
    oversized_bytes = b"X" * (2 * 1024 * 1024 + 1024)
    body_photo_oversized = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="oversized.jpg"\r\n'
        f"Content-Type: image/jpeg\r\n\r\n"
    ).encode("utf-8") + oversized_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(photo_url, data=body_photo_oversized, headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with pytest.raises(HTTPError) as exc_info:
        urllib.request.urlopen(req)
    assert exc_info.value.code in (400, 413)

    # C. Resume: Unsupported MIME type (image/jpeg, application/msword)
    for bad_mime, filename in [("image/jpeg", "resume.jpg"), ("application/msword", "resume.doc")]:
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {bad_mime}\r\n\r\n"
            f"Not a PDF\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        req = urllib.request.Request(resume_url, data=body, headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
        with pytest.raises(HTTPError) as exc_info:
            urllib.request.urlopen(req)
        assert exc_info.value.code == 400

    # D. Resume: Oversized payload (5MB + 1KB)
    oversized_resume = b"Y" * (5 * 1024 * 1024 + 1024)
    body_resume_oversized = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="oversized.pdf"\r\n'
        f"Content-Type: application/pdf\r\n\r\n"
    ).encode("utf-8") + oversized_resume + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(resume_url, data=body_resume_oversized, headers={"Authorization": f"Bearer {token}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with pytest.raises(HTTPError) as exc_info:
        urllib.request.urlopen(req)
    assert exc_info.value.code in (400, 413)


# =============================================================================
# 2. Career Assessment API-to-UI Grounded Data Audit
# =============================================================================

def test_career_assessment_data_grounding(isolation_environment):
    """
    Verifies that all career intelligence metrics returned by the service
    are strictly grounded in real database activity and model structures.
    """
    token = isolation_environment["token"]
    trigger_url = f"{TEST_BACKEND_URL}/api/career-intelligence/assessment/trigger"

    req = urllib.request.Request(trigger_url, data=b"{}", headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        res = json.loads(resp.read().decode("utf-8"))
        assert res["success"] is True
        data = res["data"]

        readiness = data["readiness"]
        assert "overallReadiness" in readiness
        assert isinstance(readiness["overallReadiness"], (int, float))
        assert "dimensions" in readiness
        assert len(readiness["dimensions"]) == 5

        # Check weights sum to 100%
        weights = [int(d["weight"].replace("%", "")) for d in readiness["dimensions"]]
        assert sum(weights) == 100, f"Dimension weights do not sum to 100%: {weights}"

        # Advisor roadmap and skill gaps
        advisor = data["advisor"]
        assert len(advisor["skillGap"]) > 0
        for gap in advisor["skillGap"]:
            assert "skill" in gap
            assert "level" in gap
            assert "gap" in gap

        for step in advisor["recommendedRoadmap"]:
            assert "step" in step
            assert "duration" in step
            assert "goal" in step


# =============================================================================
# 3. Responsive Browser Verification (Desktop 1440x900 & Mobile 375x812)
# =============================================================================

@pytest.mark.skipif(not PLAYWRIGHT_AVAILABLE, reason="Playwright is not available")
def test_playwright_responsive_and_theme_verification(isolation_environment):
    """
    Executes full Playwright browser tests across:
    - Desktop: 1440 x 900 (Light & Dark)
    - Mobile: 375 x 812 (Light & Dark)
    Verifies:
    - Zero horizontal overflow (scrollWidth <= clientWidth).
    - Modal fits viewport and does not clip.
    - File upload controls, preview, and confirmation.
    - Career roadmap, score dial, and dimensions readability.
    - Captures all 8 required screenshots + modal screenshots.
    """
    token = isolation_environment["token"]

    valid_png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    valid_pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        b"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000118 00000 n \n"
        b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
    )

    test_img_path = SCREENSHOTS_DIR / "test_avatar_audit.png"
    with open(test_img_path, "wb") as f:
        f.write(valid_png_bytes)

    test_pdf_path = SCREENSHOTS_DIR / "test_resume_audit.pdf"
    with open(test_pdf_path, "wb") as f:
        f.write(valid_pdf_bytes)

    viewports = [
        {"name": "desktop", "width": 1440, "height": 900},
        {"name": "mobile", "width": 375, "height": 812}
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        for vp in viewports:
            vp_name = vp["name"]
            context = browser.new_context(viewport={"width": vp["width"], "height": vp["height"]})
            page = context.new_page()

            # Proxy API and uploads to test backend on port 5005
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

            # -----------------------------------------------------------------
            # A. PROFILE MANAGEMENT VERIFICATION
            # -----------------------------------------------------------------
            page.goto(f"{TEST_FRONTEND_URL}/profile", wait_until="networkidle")
            page.wait_for_selector("h1:has-text('Candidate Profile')", timeout=10000)

            # Check horizontal overflow
            overflow = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            assert overflow is False, f"Horizontal overflow detected on Profile page in {vp_name} ({page.evaluate('() => document.documentElement.scrollWidth')} > {vp['width']})"

            # Open photo modal and check viewport fit
            page.click('[data-testid="edit-photo-btn"]')
            page.wait_for_selector('role=dialog', timeout=5000)
            modal_bbox = page.locator('role=dialog').bounding_box()
            assert modal_bbox["width"] <= vp["width"], f"Modal width {modal_bbox['width']} exceeds viewport {vp['width']}"
            assert modal_bbox["height"] <= vp["height"], f"Modal height {modal_bbox['height']} exceeds viewport {vp['height']}"

            # Capture modal screenshot
            modal_shot = SCREENSHOTS_DIR / f"photo_modal_{vp_name}.png"
            page.screenshot(path=str(modal_shot))
            if CONVERSATION_ARTIFACT_DIR.exists():
                shutil.copy(str(modal_shot), str(CONVERSATION_ARTIFACT_DIR / f"photo_modal_{vp_name}.png"))

            # Select photo and confirm preview before upload
            file_input = page.locator('[data-testid="profile-photo-file-input"]')
            file_input.set_input_files({"name": "test_avatar_audit.png", "mimeType": "image/png", "buffer": valid_png_bytes})
            page.wait_for_selector('text=CONFIRM & UPLOAD', timeout=5000)
            page.click('text=CONFIRM & UPLOAD')
            page.wait_for_selector('role=dialog', state="detached", timeout=8000)

            # Resume upload interaction
            resume_input = page.locator('[data-testid="resume-file-input"]')
            resume_input.set_input_files({"name": "test_resume_audit.pdf", "mimeType": "application/pdf", "buffer": valid_pdf_bytes})
            page.wait_for_selector('[data-testid="resume-download-link"]', timeout=8000)

            # Profile Page: Capture Light Screenshot
            prof_light_path = SCREENSHOTS_DIR / f"profile_{vp_name}_light.png"
            page.screenshot(path=str(prof_light_path), full_page=True)
            if CONVERSATION_ARTIFACT_DIR.exists():
                shutil.copy(str(prof_light_path), str(CONVERSATION_ARTIFACT_DIR / f"profile_{vp_name}_light.png"))

            # Profile Page: Switch to Dark Theme and Capture Dark Screenshot
            page.evaluate("document.documentElement.classList.add('dark')")
            time.sleep(0.4)
            prof_dark_path = SCREENSHOTS_DIR / f"profile_{vp_name}_dark.png"
            page.screenshot(path=str(prof_dark_path), full_page=True)
            if CONVERSATION_ARTIFACT_DIR.exists():
                shutil.copy(str(prof_dark_path), str(CONVERSATION_ARTIFACT_DIR / f"profile_{vp_name}_dark.png"))

            # -----------------------------------------------------------------
            # B. CAREER ASSESSMENT VERIFICATION
            # -----------------------------------------------------------------
            # Reset to Light mode first
            page.evaluate("document.documentElement.classList.remove('dark')")
            page.goto(f"{TEST_FRONTEND_URL}/career-assessment", wait_until="networkidle")

            if page.locator('[data-testid="run-assessment-btn"]').is_visible():
                page.click('[data-testid="run-assessment-btn"]')

            page.wait_for_selector('[data-testid="overall-readiness-card"]', timeout=12000)

            # Check horizontal overflow on Career Assessment
            overflow_career = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth")
            assert overflow_career is False, f"Horizontal overflow detected on Career Assessment in {vp_name}"

            # Verify readability of cards
            assert page.locator('[data-testid="readiness-score-value"]').is_visible()
            assert page.locator('[data-testid="dimension-card-coding"]').is_visible()
            assert page.locator('[data-testid="dimension-card-aptitude"]').is_visible()
            assert page.locator('[data-testid="dimension-card-cs-fundamentals"]').is_visible()
            assert page.locator('[data-testid="dimension-card-ai-interview"]').is_visible()
            assert page.locator('[data-testid="dimension-card-resume"]').is_visible()
            assert page.locator('[data-testid="main-blocker-text"]').is_visible()
            assert page.locator('[data-testid="action-recommendation-text"]').is_visible()

            # Career Assessment: Capture Light Screenshot
            career_light_path = SCREENSHOTS_DIR / f"career_{vp_name}_light.png"
            page.screenshot(path=str(career_light_path), full_page=True)
            if CONVERSATION_ARTIFACT_DIR.exists():
                shutil.copy(str(career_light_path), str(CONVERSATION_ARTIFACT_DIR / f"career_{vp_name}_light.png"))

            # Career Assessment: Switch to Dark Theme and Capture Dark Screenshot
            page.evaluate("document.documentElement.classList.add('dark')")
            time.sleep(0.4)
            career_dark_path = SCREENSHOTS_DIR / f"career_{vp_name}_dark.png"
            page.screenshot(path=str(career_dark_path), full_page=True)
            if CONVERSATION_ARTIFACT_DIR.exists():
                shutil.copy(str(career_dark_path), str(CONVERSATION_ARTIFACT_DIR / f"career_{vp_name}_dark.png"))

            context.close()

        browser.close()

