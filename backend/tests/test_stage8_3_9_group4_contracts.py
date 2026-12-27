"""
backend/tests/test_stage8_3_9_group4_contracts.py

Backend Contract & Isolation Verification for Stage 8.3.9 Group 4:
- Journey F: Resume Upload -> Content Extraction -> ATS Analysis -> Job Description Comparison -> Recommendations -> History -> Safe Deletion
- Strict Multi-User Isolation (User A vs User B) on Resumes, ATS Analyses, and History
- Upload Security & Validation (PDF signature, DOCX/ZIP rejection, size limits, empty/corrupt PDFs)
- Deletion Intent Lifecycle & Replacement Resume Protection
"""

import io
import os
import pytest
from datetime import datetime
from pathlib import Path
from fastapi.testclient import TestClient
from bson import ObjectId
from pymongo import MongoClient
from reportlab.pdfgen import canvas

from main import app
from core.config import settings
from core.security import create_access_token

client = TestClient(app)

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token(data={"id": USER_A_ID, "userId": USER_A_ID, "email": "student.a@interviewpilot.test", "name": "Student A", "tokenVersion": 0})
TOKEN_B = create_access_token(data={"id": USER_B_ID, "userId": USER_B_ID, "email": "student.b@interviewpilot.test", "name": "Student B", "tokenVersion": 0})

HEADERS_A = {"Authorization": f"Bearer {TOKEN_A}"}
HEADERS_B = {"Authorization": f"Bearer {TOKEN_B}"}


def make_synthetic_pdf(
    title: str = "Test Candidate Resume",
    skills: str = "Python, FastAPI, MongoDB, React, Docker, SQL",
    projects: str = "Engineered real-time distributed service using FastAPI, MongoDB and Docker."
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(100, 750, title)
    c.drawString(100, 720, "Email: student.a@interviewpilot.test | Phone: +1-555-0199")
    c.drawString(100, 690, "Education: Bachelor of Technology in Computer Science")
    c.drawString(100, 660, f"Technical Skills: {skills}")
    c.drawString(100, 630, "Experience: Software Engineering Intern at Tech Corp")
    c.drawString(100, 600, f"Projects: {projects}")
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture(scope="module")
def sync_db():
    mc = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = mc["interview_ai_test"]
    assert "test" in db.name, f"Refusing to run tests on non-test DB: {db.name}"
    yield db
    mc.close()


@pytest.fixture(autouse=True)
def clean_user_state(sync_db):
    """Ensure User A and User B start with clean profile and resume states for each test."""
    for uid, email, name in [
        (USER_A_ID, "student.a@interviewpilot.test", "Student A"),
        (USER_B_ID, "student.b@interviewpilot.test", "Student B")
    ]:
        sync_db["users"].update_one(
            {"_id": ObjectId(uid)},
            {
                "$set": {
                    "email": email,
                    "name": name,
                    "status": "active",
                    "career": {"targetRole": "Software Engineer"}
                },
                "$unset": {
                    "resumeData": "",
                    "resumeUploadedAt": "",
                    "resumeUrl": "",
                    "pendingResumeDeletion": ""
                }
            },
            upsert=True
        )


# =============================================================================
# 1. PDF Upload & Text Extraction Contracts
# =============================================================================

def test_journey_f_valid_synthetic_pdf_upload_and_extraction(sync_db):
    """
    POST /api/resume/upload with valid synthetic PDF:
    - Extracts candidate name, email, skills, education, and projects
    - Saves file in uploads/resumes with safe user-prefixed filename
    - Updates MongoDB user document with resumeData and career.resumeUrl
    """
    pdf_bytes = make_synthetic_pdf(title="Alex Candidate")
    files = {"file": ("alex_resume.pdf", pdf_bytes, "application/pdf")}

    res = client.post("/api/resume/upload", files=files, headers=HEADERS_A)
    assert res.status_code == 200, f"Upload failed: {res.text}"
    body = res.json()
    assert body["success"] is True

    data = body["data"]
    resume_data = data["resumeData"]
    assert "skills" in resume_data
    assert "Python" in resume_data["skills"]
    assert "React" in resume_data["skills"]
    assert "FastAPI" in resume_data["skills"] or "MongoDB" in resume_data["skills"]
    assert len(resume_data["education"]) > 0

    # Verify MongoDB persistence
    user_doc = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert user_doc is not None
    assert user_doc.get("resumeData") is not None
    assert user_doc["resumeData"]["name"] == "Alex Candidate"
    assert "/api/profile/media/resumes/" in user_doc["career"]["resumeUrl"]


def test_journey_f_invalid_file_signature_rejection():
    """
    POST /api/resume/upload with text content renamed to .pdf:
    - Must reject with HTTP 400 Bad Request
    - Must specify invalid PDF document or missing header signature
    """
    fake_pdf = b"This is just plain text, not a real PDF document!"
    files = {"file": ("fake_resume.pdf", fake_pdf, "application/pdf")}

    res = client.post("/api/resume/upload", files=files, headers=HEADERS_A)
    assert res.status_code == 400
    detail = res.json().get("detail", {})
    msg = detail.get("message", str(detail))
    assert "%PDF-" in msg or "signature" in msg.lower() or "invalid" in msg.lower()


def test_journey_f_docx_and_zip_explicit_rejection():
    """
    POST /api/resume/upload with DOCX extension or ZIP magic bytes:
    - Must reject with HTTP 400 Bad Request
    - Must clearly explain DOCX / ZIP is not supported
    """
    zip_bytes = b"PK\x03\x04" + b"\x00" * 100
    files = {"file": ("my_resume.docx", zip_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}

    res = client.post("/api/resume/upload", files=files, headers=HEADERS_A)
    assert res.status_code == 400
    detail = res.json().get("detail", {})
    msg = detail.get("message", str(detail))
    assert "docx" in msg.lower() or "pdf" in msg.lower()


def test_journey_f_oversized_file_rejection():
    """
    POST /api/resume/upload with file exceeding 5MB:
    - Must reject with HTTP 413 Content Too Large
    """
    big_content = b"%PDF-1.4\n" + (b"0" * (5 * 1024 * 1024 + 1024))
    files = {"file": ("oversized.pdf", big_content, "application/pdf")}

    res = client.post("/api/resume/upload", files=files, headers=HEADERS_A)
    assert res.status_code == 413


def test_journey_f_empty_pdf_rejection():
    """
    POST /api/resume/upload with 0 bytes or empty stream:
    - Must reject with HTTP 400 Bad Request
    """
    files = {"file": ("empty.pdf", b"", "application/pdf")}
    res = client.post("/api/resume/upload", files=files, headers=HEADERS_A)
    assert res.status_code == 400


# =============================================================================
# 2. Resume Retrieval & Refresh State
# =============================================================================

def test_journey_f_resume_retrieval_and_refresh_state(sync_db):
    """
    GET /api/resume:
    - Returns stored resumeData and uploadedAt after refresh
    """
    # 1. Upload valid resume
    pdf_bytes = make_synthetic_pdf(title="Alex Candidate")
    res = client.post("/api/resume/upload", files={"file": ("alex.pdf", pdf_bytes, "application/pdf")}, headers=HEADERS_A)
    assert res.status_code == 200

    # 2. Fetch resume details
    get_res = client.get("/api/resume", headers=HEADERS_A)
    assert get_res.status_code == 200
    body = get_res.json()
    assert body["success"] is True
    assert body["data"]["resumeData"] is not None
    assert body["data"]["resumeData"]["name"] == "Alex Candidate"
    assert body["data"]["uploadedAt"] is not None


# =============================================================================
# 3. ATS Analysis & Job Description Comparison
# =============================================================================

def test_journey_f_ats_analyze_with_target_role(sync_db):
    """
    POST /api/resume/ats/analyze with explicit targetRole:
    - Performs text extraction, keyword analysis, and calibrated scoring
    - Persists record in MongoDB resumeanalyses collection
    - Updates user profile with latest ATS analysis
    """
    pdf_bytes = make_synthetic_pdf(skills="Python, FastAPI, Docker, SQL, Git, REST API")
    data = {"targetRole": "Software Engineer"}
    files = {"file": ("test_resume.pdf", pdf_bytes, "application/pdf")}

    res = client.post("/api/resume/ats/analyze", data=data, files=files, headers=HEADERS_A)
    assert res.status_code == 200, f"ATS analyze failed: {res.text}"
    body = res.json()
    assert body["success"] is True

    result_data = body["data"]
    assert result_data["targetRole"] == "Software Engineer"
    assert isinstance(result_data["overallScore"], (int, float))
    assert 0 <= result_data["overallScore"] <= 100

    analysis = result_data["analysis"]
    assert "category_scores" in analysis
    assert "detected_keywords" in analysis
    assert "Python" in analysis["detected_keywords"] or "Docker" in analysis["detected_keywords"]
    assert "issues" in analysis
    assert "strengths" in analysis
    assert "recommendations" in analysis

    # Verify MongoDB persistence in resumeanalyses
    doc = sync_db["resumeanalyses"].find_one({"userId": USER_A_ID})
    assert doc is not None
    assert doc["targetRole"] == "Software Engineer"
    assert doc["overallScore"] == result_data["overallScore"]


def test_journey_f_job_description_comparison(sync_db):
    """
    POST /api/resume/ats/analyze with custom jobDescription:
    - Extracts requirements from JD
    - Classifies skills into matched_skills, partially_represented_skills, and missing_skills
    - Computes JD match_score
    - Includes evidence-based recommendations
    """
    pdf_bytes = make_synthetic_pdf(skills="Python, FastAPI, MongoDB, React, Docker")
    jd_text = """
    We are seeking a Senior Software Engineer with strong proficiency in Python and Docker.
    Hands-on experience with Kubernetes, AWS, and Microservices is required.
    Familiarity with React and MongoDB is a plus.
    """
    data = {
        "targetRole": "Software Engineer",
        "jobDescription": jd_text
    }
    files = {"file": ("resume_jd.pdf", pdf_bytes, "application/pdf")}

    res = client.post("/api/resume/ats/analyze", data=data, files=files, headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()
    analysis = body["data"]["analysis"]

    jd_match = analysis.get("job_description_match")
    assert jd_match is not None, "job_description_match must be present in analysis"
    assert jd_match["has_job_description"] is True
    assert isinstance(jd_match["matched_skills"], list)
    assert isinstance(jd_match["missing_skills"], list)
    assert isinstance(jd_match["match_score"], (int, float))

    # Python and Docker are in the resume -> matched
    matched = [s.lower() for s in jd_match["matched_skills"]]
    assert "python" in matched or "docker" in matched

    # Kubernetes / AWS were in the JD but not in the resume -> missing
    missing = [s.lower() for s in jd_match["missing_skills"]]
    assert "kubernetes" in missing or "aws" in missing


def test_journey_f_ats_latest_and_history_retrieval(sync_db):
    """
    GET /api/resume/ats/latest and GET /api/resume/ats/history:
    - Retrieves the latest ATS analysis and historical list
    """
    # 1. Run two separate analyses
    pdf_bytes = make_synthetic_pdf(skills="Python, React")
    client.post("/api/resume/ats/analyze", data={"targetRole": "Frontend Developer"}, files={"file": ("r1.pdf", pdf_bytes, "application/pdf")}, headers=HEADERS_A)
    client.post("/api/resume/ats/analyze", data={"targetRole": "Backend Developer"}, files={"file": ("r2.pdf", pdf_bytes, "application/pdf")}, headers=HEADERS_A)

    # 2. Latest should be Backend Developer
    latest_res = client.get("/api/resume/ats/latest", headers=HEADERS_A)
    assert latest_res.status_code == 200
    latest_data = latest_res.json()["data"]
    assert latest_data["targetRole"] == "Backend Developer"

    # 3. History should have at least 2 entries
    hist_res = client.get("/api/resume/ats/history", headers=HEADERS_A)
    assert hist_res.status_code == 200
    hist_data = hist_res.json()["data"]
    assert len(hist_data) >= 2
    assert hist_data[0]["targetRole"] == "Backend Developer"
    assert hist_data[1]["targetRole"] == "Frontend Developer"


# =============================================================================
# 4. Multi-User Isolation Contracts (User A vs User B)
# =============================================================================

def test_journey_f_user_b_cannot_access_user_a_resume(sync_db):
    """
    User B calling GET /api/resume cannot see User A's uploaded resume data.
    """
    # User A uploads resume
    pdf_bytes = make_synthetic_pdf(title="User A Secret Resume")
    client.post("/api/resume/upload", files={"file": ("a.pdf", pdf_bytes, "application/pdf")}, headers=HEADERS_A)

    # User B queries resume
    res_b = client.get("/api/resume", headers=HEADERS_B)
    assert res_b.status_code == 200
    b_data = res_b.json()["data"]
    assert b_data["resumeData"] is None, "User B must not see User A's resumeData"


def test_journey_f_user_b_cannot_access_user_a_ats_analyses(sync_db):
    """
    User B calling GET /api/resume/ats/latest or /history cannot view User A's ATS analyses.
    """
    # User A runs ATS analysis
    pdf_bytes = make_synthetic_pdf(skills="Python, SQL")
    client.post("/api/resume/ats/analyze", data={"targetRole": "Data Analyst"}, files={"file": ("a_ats.pdf", pdf_bytes, "application/pdf")}, headers=HEADERS_A)

    # User B checks latest
    res_latest_b = client.get("/api/resume/ats/latest", headers=HEADERS_B)
    assert res_latest_b.status_code == 200
    assert res_latest_b.json()["data"] is None, "User B must not see User A's latest analysis"

    # User B checks history
    res_hist_b = client.get("/api/resume/ats/history", headers=HEADERS_B)
    assert res_hist_b.status_code == 200
    assert len(res_hist_b.json()["data"]) == 0, "User B must receive 0 historical analyses"


def test_journey_f_user_b_cannot_delete_user_a_resume(sync_db):
    """
    User B calling DELETE /api/resume does not affect User A's stored resume or file.
    """
    # User A uploads resume
    pdf_bytes = make_synthetic_pdf(title="User A Persistent Resume")
    client.post("/api/resume/upload", files={"file": ("a_persist.pdf", pdf_bytes, "application/pdf")}, headers=HEADERS_A)

    # User B calls delete
    res_b = client.delete("/api/resume", headers=HEADERS_B)
    assert res_b.status_code == 200
    assert res_b.json()["data"]["deleted"] is True

    # User A's resume must still be intact
    res_a = client.get("/api/resume", headers=HEADERS_A)
    assert res_a.json()["data"]["resumeData"] is not None
    assert res_a.json()["data"]["resumeData"]["name"] == "User A Persistent Resume"


# =============================================================================
# 5. Safe Deletion & Idempotency
# =============================================================================

def test_journey_f_safe_deletion_and_idempotency(sync_db):
    """
    DELETE /api/resume:
    - Removes physical file from uploads/resumes
    - Clears database references (resumeData, resumeUploadedAt, career.resumeUrl)
    - Second deletion call is idempotent and returns deleted: True
    """
    # 1. User A uploads resume
    pdf_bytes = make_synthetic_pdf(title="Delete Candidate")
    res_up = client.post("/api/resume/upload", files={"file": ("del.pdf", pdf_bytes, "application/pdf")}, headers=HEADERS_A)
    assert res_up.status_code == 200

    from core.storage import extract_media_ref, storage_provider

    user_doc = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    resume_url = user_doc["career"]["resumeUrl"]
    parsed_ref = extract_media_ref(resume_url)
    assert parsed_ref is not None and parsed_ref[0] == "resumes"
    saved_filename = parsed_ref[1]
    file_on_disk = storage_provider.resolve_safe_path("resumes", saved_filename)
    assert file_on_disk.exists(), "File must exist on disk after upload"

    # 2. User A deletes resume
    del_res = client.delete("/api/resume", headers=HEADERS_A)
    assert del_res.status_code == 200
    assert del_res.json()["data"]["deleted"] is True

    # 3. File must be removed from disk
    assert not file_on_disk.exists(), "Physical file must be unlinked after deletion"

    # 4. User profile references must be cleared
    refreshed_user = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert refreshed_user.get("resumeData") is None
    assert refreshed_user.get("career", {}).get("resumeUrl") is None

    # 5. Idempotent retry returns deleted: True with friendly message
    del_res_again = client.delete("/api/resume", headers=HEADERS_A)
    assert del_res_again.status_code == 200
    assert del_res_again.json()["data"]["deleted"] is True
    assert "no resume" in del_res_again.json()["data"]["message"].lower()
