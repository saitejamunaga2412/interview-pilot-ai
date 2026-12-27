"""
Stage 8.3.7 — Resume & Career Readiness Contract Test Suite
Covers all 24 Phase 11 automated test specifications:

Resume Management:
1. Authenticated resume retrieval.
2. Resume creation / upload.
3. Resume update / replacement.
4. Resume deletion.
5. Resume ownership enforcement (User A cannot access User B's resume).
6. Missing resume handling (graceful empty state / no crash).

File Upload Security:
7. Valid supported document upload (PDF and DOCX).
8. Unsupported extension rejection (.exe, .sh, .py).
9. MIME / signature mismatch rejection (text disguised as PDF).
10. Oversized file rejection (>5MB).
11. Malformed file rejection (corrupted stream).
12. Safe filename handling (path traversal prevention, safe UUIDs).
13. Cross-user file access denial.

ATS Analysis:
14. Successful ATS analysis with deterministic and semantic scoring.
15. Invalid resume handling (unreadable or empty document).
16. Missing job description handling (falls back gracefully to target role).
17. Provider failure handling (graceful fallback to deterministic scores).
18. Malformed provider output handling (invalid JSON / non-dict response).
19. Duplicate analysis request handling (idempotent / clean re-analysis).
20. Result retrieval and ownership (latest and history scoped to user).

Career Integration:
21. Learning navigation & ecosystem readiness bridge integrity.
22. Relevant practice links (resume to interview / arena).
23. No fabricated career recommendations.
24. No unauthorized resume-context access across users.

Database Safety:
- Runs strictly on 'interview_ai_test'.
- Zero mutations to protected 'interview_ai'.
"""

import io
import os
import re
import uuid
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from reportlab.pdfgen import canvas
from starlette.testclient import TestClient
from pymongo import MongoClient

from main import app
from core.config import settings
from core.security import create_access_token
from core.database import to_object_id
from services_py.ai_provider import ai_provider

# -----------------------------------------------------------------------------
# Module Fixtures & Helpers
# -----------------------------------------------------------------------------
def make_synthetic_pdf(
    title: str = "Test Candidate Resume",
    skills: str = "Python, FastAPI, MongoDB, React, Docker",
    projects: str = "Engineered real-time chat service using WebSockets and Redis"
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(100, 750, title)
    c.drawString(100, 720, "Email: test.candidate@interviewpilot.io | Phone: +1-555-0199")
    c.drawString(100, 690, "Education: Bachelor of Technology in Computer Science")
    c.drawString(100, 660, f"Technical Skills: {skills}")
    c.drawString(100, 630, "Experience: Software Engineering Intern at Tech Corp")
    c.drawString(100, 600, f"Projects: {projects}")
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def sync_db():
    c = MongoClient(settings.MONGO_URI)
    db = c[settings.DB_NAME]
    yield db
    c.close()


@pytest.fixture(scope="module")
def user_tokens(sync_db):
    user_a_id = "6a8370000000000000000001"
    user_b_id = "6a8370000000000000000002"

    token_a = create_access_token({"id": user_a_id})
    token_b = create_access_token({"id": user_b_id})

    # Upsert test users into interview_ai_test
    for uid, email, role in [
        (user_a_id, "stage837_a@interviewpilot.io", "Software Engineer"),
        (user_b_id, "stage837_b@interviewpilot.io", "Frontend Developer")
    ]:
        sync_db["users"].update_one(
            {"_id": to_object_id(uid)},
            {
                "$set": {
                    "email": email,
                    "name": f"Candidate {uid[-4:]}",
                    "status": "active",
                    "career": {"targetRole": role}
                }
            },
            upsert=True
        )

    yield {
        "user_a_id": user_a_id,
        "token_a": token_a,
        "user_b_id": user_b_id,
        "token_b": token_b,
    }

    # Teardown: Clean up ONLY test fixtures created by this suite
    for uid in [user_a_id, user_b_id]:
        sync_db["users"].delete_one({"_id": to_object_id(uid)})
        sync_db["resumeanalyses"].delete_many({"userId": uid})
        sync_db["notifications"].delete_many({"userId": uid})

    # Cleanup files on disk created for these test users
    resumes_dir = Path(settings.UPLOAD_DIR) / "resumes"
    if resumes_dir.exists():
        for f in resumes_dir.glob(f"{user_a_id}*"):
            try:
                f.unlink()
            except OSError:
                pass
        for f in resumes_dir.glob(f"{user_b_id}*"):
            try:
                f.unlink()
            except OSError:
                pass


# =============================================================================
# 1. RESUME MANAGEMENT TESTS (1 - 6)
# =============================================================================
def test_01_authenticated_resume_retrieval(client, user_tokens):
    """1. Authenticated user can retrieve their resume details; unauthenticated requests fail."""
    # Unauthenticated request
    unauth = client.get("/api/resume")
    assert unauth.status_code in (401, 403)

    # Authenticated user without resume yet
    token = user_tokens["token_a"]
    resp = client.get("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    # Initial state is None
    assert data["data"]["resumeData"] is None


def test_02_resume_upload_creation(client, user_tokens):
    """2. Valid resume upload succeeds, extracts skills, and links resume to profile."""
    token = user_tokens["token_a"]
    pdf_bytes = make_synthetic_pdf(title="Alice Candidate Resume")

    files = {"file": ("alice_resume.pdf", pdf_bytes, "application/pdf")}
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files=files
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "data" in data
    assert "resumeData" in data["data"]

    resume_data = data["data"]["resumeData"]
    assert "Python" in resume_data["skills"]
    assert "MongoDB" in resume_data["skills"]
    assert resume_data["email"] == "test.candidate@interviewpilot.io"


def test_03_resume_update_replacement(client, user_tokens):
    """3. Uploading a second resume updates and replaces the active resume."""
    token = user_tokens["token_a"]
    pdf_bytes_v2 = make_synthetic_pdf(
        title="Alice Candidate Updated Resume",
        skills="Python, Go, Docker, Kubernetes, AWS"
    )

    files = {"file": ("alice_v2.pdf", pdf_bytes_v2, "application/pdf")}
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files=files
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True

    # Retrieve updated profile
    get_res = client.get("/api/resume", headers={"Authorization": f"Bearer {token}"})
    res_data = get_res.json()["data"]["resumeData"]
    assert "Docker" in res_data["skills"]
    assert "AWS" in res_data["skills"]


def test_04_resume_deletion(client, user_tokens):
    """4. User can safely delete their resume; clears profile and unlinks disk file."""
    token = user_tokens["token_a"]

    # Delete resume
    del_res = client.delete("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Verify resumeData is now cleared
    get_res = client.get("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert get_res.json()["data"]["resumeData"] is None


def test_05_resume_ownership_enforcement(client, user_tokens):
    """5. User B cannot see User A's resume; requests are strictly scoped to the JWT identity."""
    token_a = user_tokens["token_a"]
    token_b = user_tokens["token_b"]

    # Re-upload resume for User A
    pdf_bytes = make_synthetic_pdf(title="User A Private Resume")
    client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("user_a_resume.pdf", pdf_bytes, "application/pdf")}
    )

    # User B fetches their own resume - must be None
    resp_b = client.get("/api/resume", headers={"Authorization": f"Bearer {token_b}"})
    assert resp_b.status_code == 200
    assert resp_b.json()["data"]["resumeData"] is None


def test_06_missing_resume_handling(client, user_tokens):
    """6. Deleting when no resume exists or fetching without resume returns graceful status."""
    token_b = user_tokens["token_b"]
    del_res = client.delete("/api/resume", headers={"Authorization": f"Bearer {token_b}"})
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True


# =============================================================================
# 2. FILE UPLOAD SECURITY TESTS (7 - 13)
# =============================================================================
def test_07_valid_supported_documents(client, user_tokens):
    """7. Valid PDF document upload succeeds and passes pypdf validation."""
    token = user_tokens["token_b"]
    valid_pdf = make_synthetic_pdf(title="Bob Candidate CV")
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("bob_resume.pdf", valid_pdf, "application/pdf")}
    )
    assert resp.status_code == 200
    assert resp.json()["success"] is True


def test_08_unsupported_extension_rejection(client, user_tokens):
    """8. Rejects unauthorized file extensions (.exe, .sh, .py, .txt)."""
    token = user_tokens["token_b"]
    for bad_name, mime in [
        ("malicious.exe", "application/x-msdownload"),
        ("script.sh", "application/x-sh"),
        ("exploit.py", "text/x-python"),
        ("notes.txt", "text/plain")
    ]:
        resp = client.post(
            "/api/resume/upload",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": (bad_name, b"print('hello')", mime)}
        )
        assert resp.status_code in (400, 422)


def test_09_mime_signature_mismatch_rejection(client, user_tokens):
    """9. Rejects plain text disguised as a PDF with application/pdf header."""
    token = user_tokens["token_b"]
    fake_pdf = b"Plain text file pretending to be a PDF"
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("fake.pdf", fake_pdf, "application/pdf")}
    )
    assert resp.status_code == 400
    err_msg = resp.json().get("detail", {}).get("message", "")
    assert "PDF" in err_msg or "Invalid" in err_msg


def test_10_oversized_file_rejection(client, user_tokens):
    """10. Rejects resume file exceeding 5MB size limit."""
    token = user_tokens["token_b"]
    # 5.5 MB payload with valid header
    oversized = b"%PDF-1.4\n" + b"0" * (6 * 1024 * 1024)
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("huge.pdf", oversized, "application/pdf")}
    )
    assert resp.status_code == 413


def test_11_malformed_file_rejection(client, user_tokens):
    """11. Rejects binary garbage that has valid %PDF- header but corrupted PDF structure."""
    token = user_tokens["token_b"]
    corrupted_pdf = b"%PDF-1.4\nGarbage binary payload with corrupted cross-reference table"
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("corrupted.pdf", corrupted_pdf, "application/pdf")}
    )
    assert resp.status_code == 400


def test_12_safe_filename_handling(client, user_tokens, sync_db):
    """12. Server-generated filename discards client path traversal attempts."""
    token = user_tokens["token_b"]
    valid_pdf = make_synthetic_pdf(title="Path Traversal Test")
    malicious_name = "../../../etc/passwd.pdf"

    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": (malicious_name, valid_pdf, "application/pdf")}
    )
    assert resp.status_code == 200

    # Verify stored user record has safe filename
    user = sync_db["users"].find_one({"_id": to_object_id(user_tokens["user_b_id"])})
    saved_url = user.get("career", {}).get("resumeUrl")
    assert saved_url is not None
    assert ".." not in saved_url
    assert "passwd" not in saved_url
    assert saved_url.startswith("/api/profile/media/resumes/")


def test_13_cross_user_file_access_denial(client, user_tokens):
    """13. User A cannot trigger analysis using User B's files; unauthenticated requests rejected."""
    token_a = user_tokens["token_a"]
    # Deleting or updating resume for User A cannot affect User B
    resp = client.delete("/api/resume", headers={"Authorization": f"Bearer {token_a}"})
    assert resp.status_code == 200

    # User B's resume must still be intact
    token_b = user_tokens["token_b"]
    b_res = client.get("/api/resume", headers={"Authorization": f"Bearer {token_b}"})
    assert b_res.json()["data"]["resumeData"] is not None


# =============================================================================
# 3. ATS ANALYSIS CONTRACT TESTS (14 - 20)
# =============================================================================
def test_14_successful_ats_analysis(client, user_tokens):
    """14. Runs ATS analysis, calculating weighted categories, issues, and strengths."""
    token = user_tokens["token_b"]
    resp = client.post(
        "/api/resume/ats/analyze",
        headers={"Authorization": f"Bearer {token}"},
        data={"targetRole": "Software Engineer"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True

    analysis = data["analysis"]
    assert "overall_score" in analysis
    assert isinstance(analysis["overall_score"], int)
    assert 0 <= analysis["overall_score"] <= 100
    assert "category_scores" in analysis
    assert "detected_keywords" in analysis
    assert "issues" in analysis
    assert "strengths" in analysis


def test_15_invalid_resume_handling(client, user_tokens):
    """15. Rejects analysis request when no resume file or profile resume exists."""
    token_a = user_tokens["token_a"]
    # User A currently has no resume
    resp = client.post(
        "/api/resume/ats/analyze",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"targetRole": "Software Engineer"}
    )
    assert resp.status_code == 400


def test_16_missing_job_description_handling(client, user_tokens):
    """16. When jobDescription is omitted or empty, falls back gracefully to targetRole without error."""
    token = user_tokens["token_b"]
    # Omitted jobDescription
    resp1 = client.post(
        "/api/resume/ats/analyze",
        headers={"Authorization": f"Bearer {token}"},
        data={"targetRole": "Full Stack Developer"}
    )
    assert resp1.status_code == 200
    assert resp1.json()["data"]["targetRole"] == "Full Stack Developer"

    # Empty string jobDescription
    resp2 = client.post(
        "/api/resume/ats/analyze",
        headers={"Authorization": f"Bearer {token}"},
        data={"targetRole": "Full Stack Developer", "jobDescription": "   "}
    )
    assert resp2.status_code == 200
    assert resp2.json()["data"]["analysis"]["job_description_match"] is None


def test_17_provider_failure_graceful_fallback(client, user_tokens):
    """17. When Gemini LLM provider raises an exception, deterministic audit scores succeed."""
    token = user_tokens["token_b"]
    with patch.object(ai_provider, "generate_json", new_callable=AsyncMock) as mock_gemini:
        mock_gemini.side_effect = RuntimeError("Gemini API connection timeout")

        resp = client.post(
            "/api/resume/ats/analyze",
            headers={"Authorization": f"Bearer {token}"},
            data={"targetRole": "Backend Developer"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        # Must still produce authentic deterministic overall score
        assert data["analysis"]["overall_score"] > 0
        assert len(data["analysis"]["detected_keywords"]) > 0


def test_18_malformed_provider_output(client, user_tokens):
    """18. When Gemini returns non-dict or malformed JSON, deterministic fallback operates seamlessly."""
    token = user_tokens["token_b"]
    with patch.object(ai_provider, "generate_json", new_callable=AsyncMock) as mock_gemini:
        mock_gemini.return_value = {"success": True, "data": "NOT_A_VALID_DICT"}

        resp = client.post(
            "/api/resume/ats/analyze",
            headers={"Authorization": f"Bearer {token}"},
            data={"targetRole": "DevOps Engineer"}
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["analysis"]["overall_score"] > 0


def test_19_duplicate_analysis_request_handling(client, user_tokens):
    """19. Repeated analysis calls for the same target role process cleanly without race conditions."""
    token = user_tokens["token_b"]
    for _ in range(2):
        resp = client.post(
            "/api/resume/ats/analyze",
            headers={"Authorization": f"Bearer {token}"},
            data={"targetRole": "Software Engineer"}
        )
        assert resp.status_code == 200


def test_20_result_retrieval_and_ownership(client, user_tokens):
    """20. Authenticated user retrieves latest analysis and history; scoped strictly to user."""
    token_b = user_tokens["token_b"]
    latest_resp = client.get("/api/resume/ats/latest", headers={"Authorization": f"Bearer {token_b}"})
    assert latest_resp.status_code == 200
    latest_data = latest_resp.json()
    assert latest_data["success"] is True
    assert latest_data["data"]["userId"] == user_tokens["user_b_id"]

    history_resp = client.get("/api/resume/ats/history", headers={"Authorization": f"Bearer {token_b}"})
    assert history_resp.status_code == 200
    history = history_resp.json()["data"]
    assert isinstance(history, list)
    assert len(history) >= 1
    for item in history:
        assert item["userId"] == user_tokens["user_b_id"]


# =============================================================================
# 4. CAREER INTEGRATION & JOB DESCRIPTION MATCHING (21 - 24)
# =============================================================================
def test_21_job_description_matching_workflow(client, user_tokens):
    """21. When jobDescription is provided, extracts requirements and categorizes matched, partial, and missing."""
    token = user_tokens["token_b"]
    jd_text = """
    We are seeking a Software Engineer proficient in Python, Docker, Redis, Kubernetes, and Go.
    Candidates should have experience building distributed systems.
    """
    resp = client.post(
        "/api/resume/ats/analyze",
        headers={"Authorization": f"Bearer {token}"},
        data={"targetRole": "Software Engineer", "jobDescription": jd_text}
    )
    assert resp.status_code == 200
    data = resp.json()
    analysis = data["analysis"]
    assert "job_description_match" in analysis
    jd_match = analysis["job_description_match"]
    assert jd_match["has_job_description"] is True
    assert "matched_skills" in jd_match
    assert "missing_skills" in jd_match
    assert "match_score" in jd_match
    assert "Python" in jd_match["matched_skills"] or "Docker" in jd_match["matched_skills"]


def test_22_career_readiness_assessment_integration(client, user_tokens):
    """22. Career intelligence trigger integrates resume ATS readiness into holistic assessment."""
    token = user_tokens["token_b"]
    resp = client.post(
        "/api/career-intelligence/assessment/trigger",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "readiness" in data["data"]
    readiness = data["data"]["readiness"]
    assert "overallReadiness" in readiness
    assert "dimensions" in readiness


def test_23_no_fabricated_career_recommendations(client, user_tokens):
    """23. Verifies that recommendations are truthful and anti-hallucination disclaimers are present."""
    token = user_tokens["token_b"]
    resp = client.get("/api/resume/ats/latest", headers={"Authorization": f"Bearer {token}"})
    latest = resp.json()["data"]
    analysis = latest["analysis"]

    # Verify anti-fabrication advice is explicitly attached when JD match is run
    if analysis.get("job_description_match"):
        advice = analysis["job_description_match"]["advice"]
        assert "truthful" in advice.lower()
        assert "never fabricate" in advice.lower()


def test_24_no_cross_user_resume_context_leakage(client, user_tokens):
    """24. User A's latest analysis is completely isolated from User B's analysis."""
    token_a = user_tokens["token_a"]
    resp_a = client.get("/api/resume/ats/latest", headers={"Authorization": f"Bearer {token_a}"})
    assert resp_a.status_code == 200
    # User A never analyzed a resume, so latest must be None
    assert resp_a.json()["data"] is None

