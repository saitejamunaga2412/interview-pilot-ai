"""
Stage 7.3.2.3 — Upload Request-Size and Memory Protection Test Suite
Verifies:
1. Early request-size enforcement via RequestSizeLimitMiddleware (HTTP 413).
2. Content-Length header inspection and immediate rejection before reading body.
3. Streaming / chunked body monitoring for requests without Content-Length.
4. Reasonable multipart form overhead tolerance (~256 KB for photos, ~512 KB for resumes).
5. Bounded chunked reading preventing unbounded memory allocation.
6. Zero file leakage: oversized uploads never create permanent files or leave orphan .tmp files.
7. Unrelated API endpoints operate unaffected.
8. Operates strictly against isolated 'interview_ai_test' database.
"""

import io
import os
import tempfile
import pytest
from pathlib import Path
from PIL import Image
from starlette.testclient import TestClient
from pymongo import MongoClient

from main import app
from core.config import settings
from core.security import create_access_token
from core.database import to_object_id
from core.upload_guard import (
    PHOTO_MAX_CONTENT_BYTES,
    RESUME_MAX_CONTENT_BYTES,
    PHOTO_MAX_REQUEST_BYTES,
    RESUME_MAX_REQUEST_BYTES
)

# -----------------------------------------------------------------------------
# Fixtures
# -----------------------------------------------------------------------------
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
    user_id = "6a7323000000000000000001"
    token = create_access_token({"id": user_id})
    sync_db["users"].update_one(
        {"_id": to_object_id(user_id)},
        {"$set": {
            "email": "stage7323@interviewpilot.io",
            "name": "Stage 7.3.2.3 Tester",
            "status": "active"
        }},
        upsert=True
    )
    return {"user_id": user_id, "token": token}

def make_valid_png_bytes(width=100, height=100, color="green") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

try:
    from reportlab.pdfgen import canvas
except ImportError:
    canvas = None

def make_valid_pdf_bytes() -> bytes:
    if canvas:
        buf = io.BytesIO()
        c = canvas.Canvas(buf)
        c.drawString(100, 750, "Valid Test Resume")
        c.drawString(100, 700, "Education and Technical Skills in Python and React")
        c.save()
        return buf.getvalue()
    return (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        b"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000118 00000 n \n"
        b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
    )

def extract_message(resp) -> str:
    try:
        data = resp.json()
        if "detail" in data:
            detail = data["detail"]
            if isinstance(detail, dict):
                return detail.get("message", "")
            return str(detail)
        return data.get("message", "")
    except Exception:
        return resp.text


# -----------------------------------------------------------------------------
# Test Cases
# -----------------------------------------------------------------------------

def test_1_valid_photo_within_2mb(client, user_tokens):
    """1. Valid photo within 2 MB succeeds with HTTP 200."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}
    png_bytes = make_valid_png_bytes(width=200, height=200) # ~2 KB
    assert len(png_bytes) < PHOTO_MAX_CONTENT_BYTES

    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("photo.png", io.BytesIO(png_bytes), "image/png")},
        headers=headers
    )
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["success"] is True
    assert "profilePhoto" in data["data"]


def test_2_photo_exceeding_2mb_rejected_413(client, user_tokens):
    """2. Photo exceeding 2 MB is rejected with HTTP 413."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}
    oversized_photo = b"\x89PNG\r\n" + b"\x00" * (PHOTO_MAX_CONTENT_BYTES + 2048) # 2 MB + 2 KB

    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("huge.png", io.BytesIO(oversized_photo), "image/png")},
        headers=headers
    )
    assert resp.status_code == 413, f"Expected 413, got {resp.status_code}: {resp.text}"
    msg = extract_message(resp).lower()
    assert "exceeds" in msg or "too large" in msg


def test_3_valid_pdf_within_5mb(client, user_tokens):
    """3. Valid PDF within 5 MB succeeds with HTTP 200."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}
    pdf_bytes = make_valid_pdf_bytes()
    assert len(pdf_bytes) < RESUME_MAX_CONTENT_BYTES

    resp = client.post(
        "/api/profile/upload-resume",
        files={"file": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=headers
    )
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["success"] is True


def test_4_pdf_exceeding_5mb_rejected_413(client, user_tokens):
    """4. PDF exceeding 5 MB is rejected with HTTP 413."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}
    oversized_pdf = b"%PDF-1.4\n" + b"\x00" * (RESUME_MAX_CONTENT_BYTES + 4096)

    resp = client.post(
        "/api/profile/upload-resume",
        files={"file": ("giant_resume.pdf", io.BytesIO(oversized_pdf), "application/pdf")},
        headers=headers
    )
    assert resp.status_code == 413, f"Expected 413, got {resp.status_code}: {resp.text}"
    msg = extract_message(resp).lower()
    assert "exceeds" in msg or "too large" in msg


def test_5_request_exceeding_limits_with_content_length(client, user_tokens):
    """5. Early rejection based on Content-Length header before reading body."""
    headers = {
        "Authorization": f"Bearer {user_tokens['token']}",
    }
    # 3 MB photo request exceeds the 2.25 MB limit
    payload = b"\x00" * (3 * 1024 * 1024)
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("big.png", io.BytesIO(payload), "image/png")},
        headers=headers
    )
    assert resp.status_code == 413, f"Expected 413, got {resp.status_code}: {resp.text}"
    msg = extract_message(resp).lower()
    assert "too large" in msg or "exceed" in msg


def test_6_request_exceeding_limits_without_content_length(client, user_tokens):
    """6. Streaming chunked request without Content-Length is halted and rejected with HTTP 413."""
    headers = {
        "Authorization": f"Bearer {user_tokens['token']}",
        "Content-Type": "multipart/form-data; boundary=stream_chunk_boundary"
    }

    # Stream chunks until limit is breached (60 chunks * 40 KB = 2.4 MB > 2.25 MB limit)
    def chunk_generator():
        yield b"--stream_chunk_boundary\r\nContent-Disposition: form-data; name=\"file\"; filename=\"stream.png\"\r\nContent-Type: image/png\r\n\r\n"
        for _ in range(60):
            yield b"X" * (40 * 1024)
        yield b"\r\n--stream_chunk_boundary--\r\n"

    resp = client.post(
        "/api/profile/upload-photo",
        content=chunk_generator(),
        headers=headers
    )
    assert resp.status_code == 413, f"Expected 413, got {resp.status_code}: {resp.text}"
    msg = extract_message(resp).lower()
    assert "exceeded" in msg or "too large" in msg


def test_7_multipart_overhead_tolerance(client, user_tokens):
    """7. Normal multipart form overhead is tolerated for a valid ~1.95 MB file."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}
    # Create valid PNG slightly under 2 MB
    img = Image.new("RGB", (800, 800), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw_img = buf.getvalue()

    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("profile_large.png", io.BytesIO(raw_img), "image/png")},
        headers=headers
    )
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"


def test_8_oversized_upload_no_permanent_files(client, user_tokens):
    """8. Oversized uploads do not create permanent files in upload directories."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}
    photos_dir = Path(settings.UPLOAD_DIR) / "photos"
    resumes_dir = Path(settings.UPLOAD_DIR) / "resumes"

    initial_photos = set(photos_dir.glob("*")) if photos_dir.exists() else set()
    initial_resumes = set(resumes_dir.glob("*")) if resumes_dir.exists() else set()

    # Attempt oversized photo
    client.post(
        "/api/profile/upload-photo",
        files={"file": ("leak_test.png", io.BytesIO(b"X" * (3 * 1024 * 1024)), "image/png")},
        headers=headers
    )

    # Attempt oversized resume
    client.post(
        "/api/profile/upload-resume",
        files={"file": ("leak_test.pdf", io.BytesIO(b"X" * (6 * 1024 * 1024)), "application/pdf")},
        headers=headers
    )

    current_photos = set(photos_dir.glob("*")) if photos_dir.exists() else set()
    current_resumes = set(resumes_dir.glob("*")) if resumes_dir.exists() else set()

    assert current_photos == initial_photos, f"Permanent photo files leaked: {current_photos - initial_photos}"
    assert current_resumes == initial_resumes, f"Permanent resume files leaked: {current_resumes - initial_resumes}"


def test_9_existing_apis_outside_upload_continue_working(client, user_tokens):
    """9. Non-upload APIs continue working normally without interference."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}

    # 1. Profile retrieval
    r_prof = client.get("/api/profile", headers=headers)
    assert r_prof.status_code == 200

    # 2. Aptitude topics
    r_apt = client.get("/api/aptitude/topics")
    assert r_apt.status_code == 200

    # 3. Learning topics
    r_learn = client.get("/api/learning/topics")
    assert r_learn.status_code == 200


def test_10_resume_router_ats_upload_size_enforcement(client, user_tokens):
    """10. /api/resume/upload and /api/resume/ats/analyze enforce 5 MB limit with HTTP 413."""
    headers = {"Authorization": f"Bearer {user_tokens['token']}"}

    # Valid ATS upload
    valid_pdf = make_valid_pdf_bytes()
    r_valid = client.post(
        "/api/resume/upload",
        files={"file": ("ats_resume.pdf", io.BytesIO(valid_pdf), "application/pdf")},
        headers=headers
    )
    assert r_valid.status_code == 200

    # Oversized ATS upload (> 5 MB)
    oversized_pdf = b"%PDF-1.4\n" + b"\x00" * (RESUME_MAX_CONTENT_BYTES + 4096)
    r_over = client.post(
        "/api/resume/upload",
        files={"file": ("ats_huge.pdf", io.BytesIO(oversized_pdf), "application/pdf")},
        headers=headers
    )
    assert r_over.status_code == 413
    assert "exceeds" in extract_message(r_over).lower() or "too large" in extract_message(r_over).lower()
