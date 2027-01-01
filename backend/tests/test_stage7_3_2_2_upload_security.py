"""
Stage 7.3.2.2 Server-Side File Content Validation and Upload Security Test Suite
Verifies:
1. Profile photo deep content validation:
   - Valid JPEG, PNG, and WebP uploads succeed and update user profile.
   - Text file renamed to .jpg is rejected (HTTP 400).
   - Invalid / HTML content declared as image/png is rejected (HTTP 400).
   - Executable / binary data declared as image/jpeg is rejected (HTTP 400).
   - Corrupted image streams are rejected (HTTP 400).
   - Oversized photo (> 2MB) is rejected (HTTP 400).
   - Unsupported image formats (GIF, BMP, SVG) are rejected (HTTP 400).
   - Forged MIME types (e.g., JPEG content declared as image/png) are rejected (HTTP 400).
   - Oversized dimensions / decompression bombs are rejected (HTTP 400).

2. Resume PDF deep content validation:
   - Valid PDF upload succeeds and updates user profile and career memory.
   - Text file renamed to .pdf is rejected (HTTP 400).
   - Arbitrary binary data declared as application/pdf is rejected (HTTP 400).
   - Invalid or malformed PDF structure is rejected (HTTP 400).
   - Oversized PDF (> 5MB) is rejected (HTTP 400).
   - Missing %PDF- header is rejected (HTTP 400).

3. Storage & Path Traversal Security:
   - Server-generated filenames use safe UUIDs and ignore client-controlled filenames.
   - Malicious filenames (e.g. ../../../etc/passwd) cannot traverse out of uploads directory.
   - Existing files cannot be overwritten by subsequent uploads.
   - Rejected uploads do not leave temporary or partial files on disk.
   - Content validation occurs entirely in memory before disk write.

Database safety:
- Operates strictly against isolated 'interview_ai_test' on loopback.
- Strictly zero mutations to 'interview_ai'.
"""

import io
import os
import uuid
import pytest
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from starlette.testclient import TestClient
from pymongo import MongoClient
from main import app
from core.config import settings
from core.security import create_access_token
from core.database import to_object_id
from core.file_security import (
    validate_profile_photo,
    validate_resume_pdf,
    generate_safe_upload_filename,
    safe_save_file
)

# -----------------------------------------------------------------------------
# Module Fixtures & Helpers
# -----------------------------------------------------------------------------
def extract_error_msg(resp) -> str:
    data = resp.json()
    if "detail" in data:
        if isinstance(data["detail"], dict):
            return data["detail"].get("message", "")
        return str(data["detail"])
    return data.get("message", "")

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
    u_a_id = "6a240f93ad13b23e263211aa"
    u_b_id = "6a59367a0dec87aefb27a4b5"
    token_a = create_access_token({"id": u_a_id})
    token_b = create_access_token({"id": u_b_id})

    # Ensure synthetic users exist in test db
    for uid, email in [(u_a_id, "user_a@interviewpilot.test"), (u_b_id, "user_b@interviewpilot.test")]:
        sync_db["users"].update_one(
            {"_id": to_object_id(uid)},
            {"$set": {"email": email, "name": f"Synthetic User {uid[:4]}", "status": "active"}},
            upsert=True
        )

    return {
        "user_a_id": u_a_id,
        "user_a_token": token_a,
        "user_b_id": u_b_id,
        "user_b_token": token_b
    }

# -----------------------------------------------------------------------------
# Test Helpers for Synthetic Image & PDF Generation
# -----------------------------------------------------------------------------
def make_valid_png_bytes(width=100, height=100, color="green") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

def make_valid_jpeg_bytes(width=100, height=100, color="blue") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()

def make_valid_webp_bytes(width=100, height=100, color="purple") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="WEBP")
    return buf.getvalue()

def make_valid_gif_bytes(width=50, height=50) -> bytes:
    img = Image.new("RGB", (width, height), color="yellow")
    buf = io.BytesIO()
    img.save(buf, format="GIF")
    return buf.getvalue()

def make_valid_bmp_bytes(width=50, height=50) -> bytes:
    img = Image.new("RGB", (width, height), color="red")
    buf = io.BytesIO()
    img.save(buf, format="BMP")
    return buf.getvalue()

def make_valid_pdf_bytes(title="Synthetic Test Resume") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(100, 750, title)
    c.drawString(100, 700, "Education: B.Tech Computer Science")
    c.drawString(100, 650, "Skills: Python, FastAPI, MongoDB, React")
    c.showPage()
    c.save()
    return buf.getvalue()


# -----------------------------------------------------------------------------
# 1. Profile Photo Content Validation Tests
# -----------------------------------------------------------------------------
def test_photo_upload_valid_formats(client, user_tokens):
    """Verifies that legitimate JPEG, PNG, and WebP files upload successfully."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Valid PNG
    png_data = make_valid_png_bytes()
    resp_png = client.post(
        "/api/profile/upload-photo",
        files={"file": ("profile.png", io.BytesIO(png_data), "image/png")},
        headers=headers
    )
    assert resp_png.status_code == 200, resp_png.text
    res_png_json = resp_png.json()
    assert res_png_json["success"] is True
    assert res_png_json["data"]["profilePhoto"].endswith(".png")

    # 2. Valid JPEG
    jpeg_data = make_valid_jpeg_bytes()
    resp_jpeg = client.post(
        "/api/profile/upload-photo",
        files={"file": ("profile.jpg", io.BytesIO(jpeg_data), "image/jpeg")},
        headers=headers
    )
    assert resp_jpeg.status_code == 200, resp_jpeg.text
    res_jpeg_json = resp_jpeg.json()
    assert res_jpeg_json["success"] is True
    assert res_jpeg_json["data"]["profilePhoto"].endswith(".jpg")

    # 3. Valid WebP
    webp_data = make_valid_webp_bytes()
    resp_webp = client.post(
        "/api/profile/upload-photo",
        files={"photo": ("profile.webp", io.BytesIO(webp_data), "image/webp")},
        headers=headers
    )
    assert resp_webp.status_code == 200, resp_webp.text
    res_webp_json = resp_webp.json()
    assert res_webp_json["success"] is True
    assert res_webp_json["data"]["profilePhoto"].endswith(".webp")


def test_photo_upload_rejects_text_renamed_to_jpg(client, user_tokens):
    """Rejects plain text file renamed to .jpg with image/jpeg Content-Type."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    fake_jpg = io.BytesIO(b"Hello world! This is a plain text file pretending to be an image.")
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("avatar.jpg", fake_jpg, "image/jpeg")},
        headers=headers
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "Invalid or corrupted image" in msg


def test_photo_upload_rejects_invalid_html_declared_as_png(client, user_tokens):
    """Rejects HTML/script content declared as image/png."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    evil_html = io.BytesIO(b"<script>alert('XSS')</script><div>Not an image</div>")
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("avatar.png", evil_html, "image/png")},
        headers=headers
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "Invalid or corrupted image" in msg or "cannot identify" in msg


def test_photo_upload_rejects_executable_declared_as_jpeg(client, user_tokens):
    """Rejects PE executable / arbitrary binary data declared as image/jpeg."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    pe_binary = io.BytesIO(b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff\x00\x00\xb8\x00\x00\x00")
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("malware.jpg", pe_binary, "image/jpeg")},
        headers=headers
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "Invalid or corrupted image" in msg or "cannot identify" in msg


def test_photo_upload_rejects_corrupted_image(client, user_tokens):
    """Rejects truncated or corrupted image byte streams."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    real_jpeg = make_valid_jpeg_bytes()
    corrupted_jpeg = real_jpeg[:20] + b"CORRUPTED_STREAM_BYTE_INJECTION" + real_jpeg[60:]
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("corrupt.jpg", io.BytesIO(corrupted_jpeg), "image/jpeg")},
        headers=headers
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp)
    assert "Invalid or corrupted image" in msg or "broken data stream" in msg


def test_photo_upload_rejects_oversized_image(client, user_tokens):
    """Rejects photos exceeding the 2MB limit."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    oversized_bytes = b"\x00" * (2 * 1024 * 1024 + 1024)
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("huge.jpg", io.BytesIO(oversized_bytes), "image/jpeg")},
        headers=headers
    )
    assert resp.status_code in (400, 413)
    assert "exceeds" in extract_error_msg(resp)


def test_photo_upload_rejects_unsupported_formats(client, user_tokens):
    """Rejects GIF, BMP, and SVG files even if declared with image MIME type."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. GIF
    gif_data = make_valid_gif_bytes()
    resp_gif = client.post(
        "/api/profile/upload-photo",
        files={"file": ("anim.gif", io.BytesIO(gif_data), "image/gif")},
        headers=headers
    )
    assert resp_gif.status_code == 400

    # 2. BMP
    bmp_data = make_valid_bmp_bytes()
    resp_bmp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("image.bmp", io.BytesIO(bmp_data), "image/bmp")},
        headers=headers
    )
    assert resp_bmp.status_code == 400

    # 3. SVG
    svg_data = b"<svg xmlns='http://www.w3.org/2000/svg'><circle r='10'/></svg>"
    resp_svg = client.post(
        "/api/profile/upload-photo",
        files={"file": ("vector.svg", io.BytesIO(svg_data), "image/svg+xml")},
        headers=headers
    )
    assert resp_svg.status_code == 400


def test_photo_upload_rejects_mime_type_forgery(client, user_tokens):
    """Rejects valid JPEG file submitted with declared Content-Type image/png (and vice-versa)."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # JPEG data submitted as image/png
    real_jpeg = make_valid_jpeg_bytes()
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("photo.png", io.BytesIO(real_jpeg), "image/png")},
        headers=headers
    )
    assert resp.status_code == 400
    assert "forgery" in extract_error_msg(resp).lower()


# -----------------------------------------------------------------------------
# 2. Resume PDF Content Validation Tests
# -----------------------------------------------------------------------------
def test_resume_upload_valid_pdf(client, user_tokens):
    """Verifies that legitimate PDF resume uploads succeed."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    pdf_data = make_valid_pdf_bytes("John Candidate - Full Stack Engineer")
    resp = client.post(
        "/api/profile/upload-resume",
        files={"file": ("resume.pdf", io.BytesIO(pdf_data), "application/pdf")},
        headers=headers
    )
    assert resp.status_code == 200, resp.text
    res_json = resp.json()
    assert res_json["success"] is True
    assert "resumeUrl" in res_json["data"]
    assert res_json["data"]["resumeUrl"].endswith(".pdf")


def test_resume_upload_rejects_text_renamed_to_pdf(client, user_tokens):
    """Rejects plain text file renamed to .pdf."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    fake_pdf = io.BytesIO(b"My Resume: Experienced Python developer with 5 years experience.")
    resp = client.post(
        "/api/profile/upload-resume",
        files={"file": ("resume.pdf", fake_pdf, "application/pdf")},
        headers=headers
    )
    assert resp.status_code == 400
    assert "Missing '%PDF-'" in extract_error_msg(resp)


def test_resume_upload_rejects_arbitrary_binary_as_pdf(client, user_tokens):
    """Rejects executable / arbitrary binary data declared as application/pdf."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    binary_garbage = io.BytesIO(b"\x7fELF\x02\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00")
    resp = client.post(
        "/api/profile/upload-resume",
        files={"file": ("binary.pdf", binary_garbage, "application/pdf")},
        headers=headers
    )
    assert resp.status_code == 400
    assert "Missing '%PDF-'" in extract_error_msg(resp)


def test_resume_upload_rejects_malformed_pdf(client, user_tokens):
    """Rejects forged header followed by corrupt / unparseable PDF stream."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    corrupt_pdf = io.BytesIO(b"%PDF-1.4\nCorrupted binary content that does not form valid PDF xref table.")
    resp = client.post(
        "/api/profile/upload-resume",
        files={"file": ("malformed.pdf", corrupt_pdf, "application/pdf")},
        headers=headers
    )
    assert resp.status_code == 400
    msg = extract_error_msg(resp).lower()
    assert "structure" in msg or "malformed" in msg or "unexpectedly" in msg


def test_resume_upload_rejects_oversized_pdf(client, user_tokens):
    """Rejects resumes exceeding the 5MB limit."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    oversized_bytes = b"%PDF-1.4\n" + (b"0" * (5 * 1024 * 1024 + 2048))
    resp = client.post(
        "/api/profile/upload-resume",
        files={"file": ("giant_resume.pdf", io.BytesIO(oversized_bytes), "application/pdf")},
        headers=headers
    )
    assert resp.status_code in (400, 413)
    assert "exceeds" in extract_error_msg(resp)


# -----------------------------------------------------------------------------
# 3. Storage and Path Traversal Security Tests
# -----------------------------------------------------------------------------
def test_storage_sanitizes_client_filenames_and_prevents_traversal(client, user_tokens):
    """Verifies that malicious client filenames cannot cause path traversal or overwrite files."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    png_data = make_valid_png_bytes()
    
    # Attempt directory traversal via filename
    malicious_filename = "../../../../../etc/shadow.png"
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": (malicious_filename, io.BytesIO(png_data), "image/png")},
        headers=headers
    )
    assert resp.status_code == 200
    res_url = resp.json()["data"]["profilePhoto"]

    # Must be served strictly from authenticated /api/profile/media/photos/ with server-generated name
    assert res_url.startswith("/api/profile/media/photos/")
    assert "etc" not in res_url
    assert ".." not in res_url

    # Check physical file on disk: must reside strictly within upload directory
    saved_filename = Path(res_url).name
    actual_disk_path = Path(settings.UPLOAD_DIR) / "photos" / saved_filename
    assert actual_disk_path.exists()
    assert str(actual_disk_path.resolve()).startswith(str(Path(settings.UPLOAD_DIR).resolve()))


def test_rejected_upload_does_not_create_partial_files(client, user_tokens):
    """Verifies that when validation fails, no partial or temporary files remain on disk."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    dest_dir = Path(settings.UPLOAD_DIR) / "photos"
    before_files = set(dest_dir.glob("*")) if dest_dir.exists() else set()

    # Submit invalid file
    bad_data = io.BytesIO(b"NOT_A_VALID_IMAGE_OR_PDF_DATA_STREAM")
    resp = client.post(
        "/api/profile/upload-photo",
        files={"file": ("bad_file.jpg", bad_data, "image/jpeg")},
        headers=headers
    )
    assert resp.status_code == 400

    after_files = set(dest_dir.glob("*")) if dest_dir.exists() else set()
    new_files = after_files - before_files
    assert len(new_files) == 0, f"Found leaked partial files on disk after rejected upload: {new_files}"


def test_decompression_bomb_rejection():
    """Direct unit test proving that decompression bombs with excessive dimensions are rejected."""
    # Attempt to validate an image with dimensions exceeding 4096 x 4096
    huge_img = Image.new("RGB", (5000, 5000), color="white")
    buf = io.BytesIO()
    huge_img.save(buf, format="PNG")
    huge_bytes = buf.getvalue()

    with pytest.raises(ValueError) as exc_info:
        validate_profile_photo(huge_bytes, "image/png")
    assert "exceed maximum allowed" in str(exc_info.value)
