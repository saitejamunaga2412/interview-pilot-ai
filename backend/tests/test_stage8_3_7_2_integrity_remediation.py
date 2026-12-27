# -*- coding: utf-8 -*-
"""
backend/tests/test_stage8_3_7_2_integrity_remediation.py

Stage 8.3.7.2 — Critical Resume Integrity & Company API Safety Remediation Test Suite.
Covers:
1. PDF-only resume upload contract and clean rejection of DOCX / ZIP.
2. Controlled PDF parser error handling (no unhandled ValueError, no raw UTF-8 fallback).
3. Durable, retryable resume deletion lifecycle with failure injection:
   - Intent-write failure safety (file preserved).
   - Physical deletion failure safety (intent preserved, metadata retained).
   - Recovery from pending deletion intent.
   - Concurrent replacement upload safety (newer resume preserved).
   - Path traversal and cross-user denial.
4. Company read-only GET endpoints:
   - Existing company lookup.
   - Missing company returns HTTP 404.
   - Zero writes on missing-company lookups and directory listings.
   - Frontend path alignment (/api/company/{name} and /api/company/mentor-chat).
"""

import io
import os
import re
import uuid
import pytest
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
from reportlab.pdfgen import canvas
from starlette.testclient import TestClient
from pymongo import MongoClient
from bson import ObjectId

from main import app
from core.config import settings
from core.security import create_access_token
from core.database import to_object_id
from services_py.resume_service import resume_service
from services_py.company_service import company_service

TEST_DB_NAME = "interview_ai_test"
TEST_MONGO_URI = "mongodb://127.0.0.1:27017/interview_ai_test"

USER_A_ID = "6a8372000000000000000001"
USER_B_ID = "6a8372000000000000000002"

def extract_error_msg(resp) -> str:
    data = resp.json()
    if "detail" in data:
        if isinstance(data["detail"], dict):
            return data["detail"].get("message", "")
        return str(data["detail"])
    return data.get("message", "")

def make_test_pdf(title: str = "Test Candidate Resume", text: str = "Proficient in Python, FastAPI, React, SQL, and Docker.") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(100, 750, title)
    c.drawString(100, 720, text)
    c.drawString(100, 700, "Education: Bachelor of Technology in Computer Science")
    c.drawString(100, 680, "Projects: Distributed Task Engine with FastAPI and Redis")
    c.save()
    return buf.getvalue()

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client

@pytest.fixture(scope="module")
def user_tokens():
    token_a = create_access_token({"id": USER_A_ID, "email": "candidate.a@interviewpilot.io", "name": "Candidate Alpha"})
    token_b = create_access_token({"id": USER_B_ID, "email": "candidate.b@interviewpilot.io", "name": "Candidate Beta"})
    return {"token_a": token_a, "token_b": token_b}

@pytest.fixture(autouse=True)
def setup_and_teardown_user_fixtures():
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    # Setup User Alpha
    sync_db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {
            "$set": {
                "name": "Candidate Alpha",
                "email": "candidate.a@interviewpilot.io",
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

    # Setup User Beta
    sync_db["users"].update_one(
        {"_id": ObjectId(USER_B_ID)},
        {
            "$set": {
                "name": "Candidate Beta",
                "email": "candidate.b@interviewpilot.io",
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

    yield

    # Teardown
    for uid in [USER_A_ID, USER_B_ID]:
        sync_db["users"].delete_one({"_id": ObjectId(uid)})
        sync_db["notifications"].delete_many({"userId": uid})
        sync_db["companyprogresses"].delete_many({"userId": uid})

    # Cleanup physical files created for test users
    resumes_dir = Path(settings.UPLOAD_DIR) / "resumes"
    if resumes_dir.exists():
        for uid in [USER_A_ID, USER_B_ID]:
            for f in resumes_dir.glob(f"{uid}*"):
                try:
                    f.unlink()
                except OSError:
                    pass


# =============================================================================
# 1. RESUME UPLOAD CONTRACT & FORMAT REJECTION TESTS
# =============================================================================

def test_01_upload_valid_pdf_accepted(client, user_tokens):
    """1. Valid PDF upload is accepted, extracts technical skills, and links to profile."""
    pdf_bytes = make_test_pdf("Alice Valid Resume")
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
        files={"file": ("alice_resume.pdf", pdf_bytes, "application/pdf")}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "Python" in data["data"]["resumeData"]["skills"]


def test_02_upload_docx_rejected_cleanly(client, user_tokens):
    """2. Malformed DOCX archive upload is cleanly rejected with HTTP 400 and explicit message."""
    # Synthetic malformed DOCX zip content
    fake_docx_bytes = b"PK\x03\x04fake_docx_zip_archive_payload"
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
        files={"file": ("candidate_resume.docx", fake_docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "Invalid or corrupted DOCX archive." in msg


def test_03_upload_arbitrary_zip_archive_rejected(client, user_tokens):
    """3. Files starting with generic ZIP header PK\\x03\\x04 are rejected."""
    fake_zip = b"PK\x03\x04\x14\x00\x00\x00disguised_archive"
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
        files={"file": ("disguised_resume.pdf", fake_zip, "application/pdf")}
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "ZIP" in msg or "Invalid PDF" in msg or "DOCX format" in msg


def test_04_upload_invalid_pdf_signature_rejected(client, user_tokens):
    """4. Plain text disguised as application/pdf is rejected for missing %PDF- header."""
    plain_text = b"This is just a text file with no PDF binary signature."
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
        files={"file": ("fake_signature.pdf", plain_text, "application/pdf")}
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "Missing '%PDF-'" in msg or "Invalid PDF" in msg


def test_05_upload_oversized_file_rejected(client, user_tokens):
    """5. Payload exceeding 5MB is rejected with HTTP 413 or 400."""
    oversized = b"%PDF-1.4\n" + b"A" * (6 * 1024 * 1024)
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
        files={"file": ("huge_resume.pdf", oversized, "application/pdf")}
    )
    assert resp.status_code in (400, 413)
    msg = extract_error_msg(resp).lower()
    assert "too large" in msg or "exceeds" in msg or "maximum allowed" in msg


def test_06_upload_corrupted_pdf_stream_rejected(client, user_tokens):
    """6. Malformed PDF stream produces controlled HTTP 400 rather than raw UTF-8 string fallback."""
    corrupted_pdf = b"%PDF-1.4\n<< /Type /Catalog /Pages 2 0 R >>\ncorrupted_garbage_stream\n%%EOF"
    resp = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
        files={"file": ("corrupt.pdf", corrupted_pdf, "application/pdf")}
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "PDF" in msg or "unreadable" in msg or "malformed" in msg or "Corrupted" in msg


def test_07_upload_disallowed_extension_rejected(client, user_tokens):
    """7. Disallowed extensions (.exe, .sh, .py) return HTTP 400 without unhandled ValueError."""
    for bad_name in ["script.exe", "deploy.sh", "server.py", "notes.txt"]:
        resp = client.post(
            "/api/resume/upload",
            headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
            files={"file": (bad_name, b"some script", "application/octet-stream")}
        )
        assert resp.status_code == 400
        msg = extract_error_msg(resp)
        assert "Only PDF" in msg or "DOCX format" in msg or "Invalid document MIME type" in msg


# =============================================================================
# 2. RESUME DELETION RELIABILITY & FAILURE INJECTION TESTS
# =============================================================================

def test_08_resume_deletion_successful(client, user_tokens):
    """8. Normal deletion workflow: unlinks physical file and unsets database references."""
    token = user_tokens["token_a"]
    pdf_bytes = make_test_pdf("User A Normal Delete")

    # Upload resume
    upload_res = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("resume_a.pdf", pdf_bytes, "application/pdf")}
    )
    assert upload_res.status_code == 200

    # Verify resume exists in profile
    prof_res = client.get("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert prof_res.json()["data"]["resumeData"] is not None

    # Call DELETE
    del_res = client.delete("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Verify metadata is unset
    prof_res_after = client.get("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert prof_res_after.json()["data"]["resumeData"] is None


def test_09_resume_deletion_missing_file_idempotent(client, user_tokens):
    """9. When physical file is already missing from disk, deletion cleans metadata cleanly and idempotently."""
    token = user_tokens["token_a"]
    pdf_bytes = make_test_pdf("User A Missing File Test")

    upload_res = client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("resume_a.pdf", pdf_bytes, "application/pdf")}
    )
    assert upload_res.status_code == 200

    # Manually delete physical file beforehand to simulate out-of-band disk cleanup
    mongo = MongoClient(TEST_MONGO_URI)
    user_doc = mongo[TEST_DB_NAME]["users"].find_one({"_id": ObjectId(USER_A_ID)})
    resume_url = user_doc["career"]["resumeUrl"]
    saved_name = resume_url.split("/uploads/resumes/")[-1]
    disk_file = Path(settings.UPLOAD_DIR) / "resumes" / saved_name
    if disk_file.exists():
        disk_file.unlink()

    # Calling delete must succeed idempotently
    del_res = client.delete("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Metadata must be cleared
    prof_res = client.get("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert prof_res.json()["data"]["resumeData"] is None


def test_10_resume_deletion_no_resume_idempotent(client, user_tokens):
    """10. Calling delete when user has no resume on file returns idempotent success."""
    token = user_tokens["token_b"]
    del_res = client.delete("/api/resume", headers={"Authorization": f"Bearer {token}"})
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True
    assert "No resume" in del_res.json()["message"]


@pytest.mark.asyncio
async def test_11_resume_deletion_intent_write_failure_preserves_file():
    """11. If persisting deletion intent to Mongo fails, physical file is NOT touched and remains on disk."""
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    # Seed physical file and user resume
    token = uuid.uuid4().hex
    filename = f"{USER_A_ID}_test_intent_fail_{token}.pdf"
    file_path = Path(settings.UPLOAD_DIR) / "resumes" / filename
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(make_test_pdf("Intent Write Failure Test"))

    sync_db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {
            "$set": {
                "resumeData": {"name": "Candidate Alpha"},
                "career.resumeUrl": f"/uploads/resumes/{filename}"
            }
        }
    )

    # Mock update_one to simulate database write failure when setting pendingResumeDeletion
    original_update_one = sync_db["users"].update_one

    class MockCollection:
        def __init__(self, real_coll):
            self.real_coll = real_coll
        async def find_one(self, *args, **kwargs):
            return self.real_coll.find_one(*args, **kwargs)
        async def update_one(self, filter_query, update_query, *args, **kwargs):
            if "$set" in update_query and "pendingResumeDeletion" in update_query["$set"]:
                class MockResult:
                    matched_count = 0
                return MockResult()
            return self.real_coll.update_one(filter_query, update_query, *args, **kwargs)

    with patch("services_py.resume_service.get_database") as mock_get_db:
        mock_db = {"users": MockCollection(sync_db["users"])}
        mock_get_db.return_value = mock_db

        res = await resume_service.delete_resume(USER_A_ID)
        assert res["deleted"] is False
        assert "intent" in res["message"].lower()

    # Crucial check: physical file must still exist on disk!
    assert file_path.exists()
    # User document must still retain original resumeData
    reloaded_user = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert reloaded_user.get("resumeData") is not None

    # Cleanup
    if file_path.exists():
        file_path.unlink()


@pytest.mark.asyncio
async def test_12_resume_deletion_physical_error_preserves_intent_and_metadata():
    """12. If physical unlinking raises PermissionError, intent is preserved with lastError and metadata is NOT wiped."""
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    token = uuid.uuid4().hex
    filename = f"{USER_A_ID}_test_perm_fail_{token}.pdf"
    file_path = Path(settings.UPLOAD_DIR) / "resumes" / filename
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(make_test_pdf("Permission Failure Test"))

    sync_db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {
            "$set": {
                "resumeData": {"name": "Candidate Alpha"},
                "career.resumeUrl": f"/uploads/resumes/{filename}"
            }
        }
    )

    # Mock Path.unlink to simulate PermissionError
    with patch.object(Path, "unlink", side_effect=PermissionError("File locked by background process")):
        res = await resume_service.delete_resume(USER_A_ID)
        assert res["deleted"] is False
        assert res.get("status_code") == 500
        assert "PermissionError" in res["message"] or "File locked" in res["message"]

    # Verify physical file still exists
    assert file_path.exists()

    # Verify deletion intent was recorded in MongoDB with error message
    user_after = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert user_after.get("resumeData") is not None
    pending = user_after.get("pendingResumeDeletion")
    assert pending is not None
    assert pending["filename"] == filename
    assert "File locked" in pending.get("lastError", "")

    # Cleanup
    if file_path.exists():
        file_path.unlink()


@pytest.mark.asyncio
async def test_12b_resume_deletion_finalization_failure_recovers_on_retry():
    """
    Gate A: Failure injection specifically during metadata-finalization update (Step 4),
    after physical file unlinking (Step 3) has succeeded:
    1. Create synthetic user and resume file on disk.
    2. Save resume metadata in database.
    3. Allow Step 2 (intent persistence) and Step 3 (physical unlink) to succeed.
    4. Inject MongoDB failure specifically when Step 4 ($unset metadata finalization) runs.
    5. Verify physical file is absent.
    6. Verify pending deletion intent remains recoverable in database.
    7. Verify old resume metadata has not been silently treated as successfully deleted.
    8. Retry deletion operation (simulating user retry).
    9. Verify retry safely handles the already-missing physical file.
    10. Verify stale resume metadata is cleared.
    11. Verify deletion intent is cleared only after successful finalization.
    """
    from core.database import get_database
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    token = uuid.uuid4().hex
    filename = f"{USER_A_ID}_finalization_fail_{token}.pdf"
    file_path = Path(settings.UPLOAD_DIR) / "resumes" / filename
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(make_test_pdf("Finalization Failure Test Resume"))

    # Step 1 & 2: Save resume metadata
    sync_db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {
            "$set": {
                "resumeData": {"name": "Candidate Alpha", "skills": ["Python", "FastAPI"]},
                "career.resumeUrl": f"/uploads/resumes/{filename}"
            },
            "$unset": {
                "pendingResumeDeletion": ""
            }
        }
    )

    class MockFinalizationFailCollection:
        def __init__(self, real_coll):
            self.real_coll = real_coll
        async def find_one(self, *args, **kwargs):
            return self.real_coll.find_one(*args, **kwargs)
        async def update_one(self, filter_query, update_query, *args, **kwargs):
            if "$unset" in update_query:
                raise Exception("Simulated MongoDB network partition during finalization update")
            return self.real_coll.update_one(filter_query, update_query, *args, **kwargs)

    with patch("services_py.resume_service.get_database") as mock_get_db:
        mock_get_db.return_value = {"users": MockFinalizationFailCollection(sync_db["users"])}
        res = await resume_service.delete_resume(USER_A_ID)
        # Verify operation returned failure
        assert res["deleted"] is False
        assert res.get("status_code") == 500
        assert "finalization" in res["message"].lower() or "network partition" in res["message"].lower()

    # Step 6: Verify physical file was unlinked and is absent
    assert not file_path.exists(), "Physical file must be deleted before finalization step"

    # Step 7 & 8: Verify pending intent is recoverable and metadata is NOT silently wiped
    user_mid = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert user_mid.get("resumeData") is not None, "Resume metadata must not be wiped when finalization fails"
    pending = user_mid.get("pendingResumeDeletion")
    assert pending is not None, "Pending deletion intent must remain persisted"
    assert pending["filename"] == filename
    assert pending["resumeUrl"] == f"/uploads/resumes/{filename}"

    # Step 9: Retry deletion operation without injection (simulating user retry)
    retry_res = await resume_service.delete_resume(USER_A_ID)

    # Step 10: Verify retry safely handles already-missing physical file
    assert retry_res["deleted"] is True
    assert "deleted successfully" in retry_res["message"].lower()

    # Step 11 & 12: Verify stale metadata and pending intent are cleared
    user_after = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert user_after.get("resumeData") is None, "Stale resumeData must be cleared"
    assert user_after.get("career", {}).get("resumeUrl") is None, "Stale career.resumeUrl must be cleared"
    assert user_after.get("pendingResumeDeletion") is None, "Pending intent must be cleared upon successful finalization"


@pytest.mark.asyncio
async def test_13_resume_deletion_recovery_from_pending_intent():
    """13. If process crashed with a pending deletion intent, subsequent delete_resume recovers and completes."""
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    token = uuid.uuid4().hex
    filename = f"{USER_A_ID}_recovery_{token}.pdf"
    file_path = Path(settings.UPLOAD_DIR) / "resumes" / filename
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_bytes(make_test_pdf("Recovery Test"))

    # Seed user document with an existing pending deletion intent
    sync_db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {
            "$set": {
                "resumeData": {"name": "Candidate Alpha"},
                "career.resumeUrl": f"/uploads/resumes/{filename}",
                "pendingResumeDeletion": {
                    "filename": filename,
                    "resumeUrl": f"/uploads/resumes/{filename}",
                    "requestedAt": datetime.utcnow()
                }
            }
        }
    )

    # Call delete_resume to simulate retry/recovery
    res = await resume_service.delete_resume(USER_A_ID)
    assert res["deleted"] is True

    # Physical file must now be deleted
    assert not file_path.exists()

    # Metadata and pending intent must be cleared
    user_after = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert user_after.get("resumeData") is None
    assert user_after.get("pendingResumeDeletion") is None


@pytest.mark.asyncio
async def test_14_resume_deletion_replacement_upload_preserved():
    """14. If a replacement resume was uploaded while deletion was pending, older cleanup NEVER deletes the newer resume."""
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    old_token = uuid.uuid4().hex
    old_filename = f"{USER_A_ID}_old_{old_token}.pdf"
    old_file_path = Path(settings.UPLOAD_DIR) / "resumes" / old_filename
    old_file_path.parent.mkdir(parents=True, exist_ok=True)
    old_file_path.write_bytes(make_test_pdf("Old Resume"))

    new_token = uuid.uuid4().hex
    new_filename = f"{USER_A_ID}_new_{new_token}.pdf"
    new_file_path = Path(settings.UPLOAD_DIR) / "resumes" / new_filename
    new_file_path.parent.mkdir(parents=True, exist_ok=True)
    new_file_path.write_bytes(make_test_pdf("New Resume Replacement"))

    # User document currently has:
    # - pendingResumeDeletion pointing to old_filename
    # - active career.resumeUrl and resumeData pointing to NEW resume
    sync_db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {
            "$set": {
                "resumeData": {"name": "New Active Resume Data"},
                "career": {"resumeUrl": f"/uploads/resumes/{new_filename}"},
                "pendingResumeDeletion": {
                    "filename": old_filename,
                    "resumeUrl": f"/uploads/resumes/{old_filename}",
                    "requestedAt": datetime.utcnow()
                }
            }
        }
    )

    # Run deletion workflow for the pending intent
    res = await resume_service.delete_resume(USER_A_ID)
    assert res["deleted"] is True

    # Old file must be unlinked
    assert not old_file_path.exists()

    # NEW file must STILL exist on disk!
    assert new_file_path.exists()

    # NEW resumeData must NOT be wiped!
    user_after = sync_db["users"].find_one({"_id": ObjectId(USER_A_ID)})
    assert user_after.get("resumeData") is not None
    assert user_after["resumeData"]["name"] == "New Active Resume Data"
    assert user_after["career"]["resumeUrl"] == f"/uploads/resumes/{new_filename}"
    # Pending intent must be cleared
    assert user_after.get("pendingResumeDeletion") is None

    # Cleanup new file
    if new_file_path.exists():
        new_file_path.unlink()


def test_15_resume_deletion_cross_user_isolation(client, user_tokens):
    """15. User B cannot trigger deletion of User A's resume."""
    token_a = user_tokens["token_a"]
    token_b = user_tokens["token_b"]

    # Upload for User A
    pdf_bytes = make_test_pdf("User A Private Resume")
    client.post(
        "/api/resume/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("user_a_priv.pdf", pdf_bytes, "application/pdf")}
    )

    # User B calls delete
    del_res = client.delete("/api/resume", headers={"Authorization": f"Bearer {token_b}"})
    assert del_res.status_code == 200

    # User A's resume must still be intact
    res_a = client.get("/api/resume", headers={"Authorization": f"Bearer {token_a}"})
    assert res_a.json()["data"]["resumeData"] is not None


@pytest.mark.asyncio
async def test_16_resume_deletion_path_traversal_denied():
    """16. Malicious filename containing directory traversal characters is rejected safely."""
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    # Plant a traversal intent in MongoDB
    sync_db["users"].update_one(
        {"_id": ObjectId(USER_A_ID)},
        {
            "$set": {
                "pendingResumeDeletion": {
                    "filename": f"../../etc/passwd",
                    "resumeUrl": "/uploads/resumes/../../etc/passwd"
                }
            }
        }
    )

    res = await resume_service.delete_resume(USER_A_ID)
    assert res["deleted"] is False
    assert res.get("status_code") == 400
    assert "Invalid or unauthorized" in res["message"]


# =============================================================================
# 3. COMPANY READ-ONLY GET & API SAFETY TESTS
# =============================================================================

def test_17_company_get_existing_company(client, user_tokens):
    """17. GET /api/company/{name} returns stored details for an existing company."""
    # Seed Google in test DB if not present
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]
    sync_db["companyprofiles"].update_one(
        {"name": "Google"},
        {
            "$set": {
                "name": "Google",
                "tier": "Tier 1 (FAANG/MANG)",
                "difficultyLevel": 10,
                "requiredSkills": ["Graphs", "Dynamic Programming", "Trees"],
                "hiringProcess": ["OA", "Tech 1", "Tech 2", "Googlyness"]
            }
        },
        upsert=True
    )

    resp = client.get(
        "/api/company/Google",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"}
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["data"]["company"]["name"] == "Google"
    assert data["data"]["company"]["difficultyLevel"] == 10


def test_18_company_get_missing_company_returns_404(client, user_tokens):
    """18. GET /api/company/{name} for a non-existent company returns HTTP 404."""
    resp = client.get(
        "/api/company/NonExistentSyntheticCompany123",
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"}
    )
    assert resp.status_code == 404
    msg = extract_error_msg(resp).lower()
    assert "not found" in msg


def test_19_company_get_missing_company_zero_writes(client, user_tokens):
    """19. Repeated GET requests for missing companies execute ZERO database writes (no stub insertion)."""
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    profiles_count_before = sync_db["companyprofiles"].count_documents({})
    progress_count_before = sync_db["companyprogresses"].count_documents({})

    # Call 5 times with a synthetic missing company name
    for i in range(5):
        resp = client.get(
            f"/api/company/FakeCompany_Attempt_{i}",
            headers={"Authorization": f"Bearer {user_tokens['token_a']}"}
        )
        assert resp.status_code == 404

    profiles_count_after = sync_db["companyprofiles"].count_documents({})
    progress_count_after = sync_db["companyprogresses"].count_documents({})

    assert profiles_count_after == profiles_count_before, "companyprofiles must not receive any insertions on GET"
    assert progress_count_after == progress_count_before, "companyprogresses must not receive any insertions on GET"


def test_20_company_get_all_zero_writes(client):
    """20. GET /api/company/all executes zero database writes and omits the historical artifact record."""
    mongo = MongoClient(TEST_MONGO_URI)
    sync_db = mongo[TEST_DB_NAME]

    count_before = sync_db["companyprofiles"].count_documents({})
    resp = client.get("/api/company/all")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True

    count_after = sync_db["companyprofiles"].count_documents({})
    assert count_after == count_before

    # Verify 'list' artifact is filtered from returned companies
    company_names = [c["name"] for c in data["data"]["companies"]]
    assert "list" not in company_names


def test_21_company_mentor_chat_contract(client, user_tokens):
    """21. POST /api/company/mentor-chat succeeds authenticated and returns mentor reply."""
    payload = {
        "companyName": "Google",
        "userLevel": "Intermediate",
        "history": [],
        "currentMessage": "What coding topics should I focus on for Google?"
    }
    resp = client.post(
        "/api/company/mentor-chat",
        json=payload,
        headers={"Authorization": f"Bearer {user_tokens['token_a']}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "reply" in data["data"]


def test_22_company_mentor_chat_requires_auth(client):
    """22. Unauthenticated POST /api/company/mentor-chat must return HTTP 401 (SEC-03 / D-05)."""
    payload = {
        "companyName": "Google",
        "userLevel": "Intermediate",
        "history": [],
        "currentMessage": "What coding topics should I focus on for Google?"
    }
    resp = client.post("/api/company/mentor-chat", json=payload)
    assert resp.status_code == 401
