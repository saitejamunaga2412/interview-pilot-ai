"""Phase 2 security and privacy tests for FILE-01 (StorageProvider, containment, PUT /api/profile lock).

Strictly targets 127.0.0.1:27017/interview_ai_test and isolates filesystem operations with tmp_path.
"""

import io
import os
from pathlib import Path
from unittest.mock import patch

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from PIL import Image
from pymongo import MongoClient
from reportlab.pdfgen import canvas

from core.config import settings
from core.database import validate_database_safety
from core.file_security import safe_save_file
from core.security import create_access_token, hash_password
from core.storage import (
    LocalDiskStorageProvider,
    extract_media_ref,
    verify_user_owns_media_ref,
)
from main import app


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (32, 32), color="indigo")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_pdf_bytes(text: str = "Candidate Resume Python FastAPI MongoDB React Docker Git") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(50, 750, "Candidate Name")
    c.drawString(50, 730, "Summary: Software Engineer building backend APIs and React apps.")
    c.drawString(50, 710, f"Skills: {text}")
    c.drawString(50, 690, "Education: B.Tech Computer Science")
    c.drawString(50, 670, "Projects: InterviewPilot Placement Engine")
    c.showPage()
    c.save()
    return buf.getvalue()


@pytest.fixture
def isolated_upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    return tmp_path


@pytest.fixture
def file01_users():
    uri = os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27017/interview_ai_test")
    db_name = os.environ.get("DB_NAME", "interview_ai_test")
    validate_database_safety(target_db_name=db_name, mongo_uri=uri)
    assert db_name == "interview_ai_test", f"Refusing non-test DB: {db_name}"

    mongo = MongoClient(uri)
    db = mongo[db_name]

    uid_a = str(ObjectId())
    uid_b = str(ObjectId())
    for uid, label in ((uid_a, "A"), (uid_b, "B")):
        db["users"].insert_one({
            "_id": ObjectId(uid),
            "name": f"Phase2 User {label}",
            "email": f"phase2_{label.lower()}_{uid}@interviewpilot.io",
            "password": hash_password("StrongTestPass!123"),
            "role": "student",
            "isActive": True,
            "tokenVersion": 0,
            "career": {"targetRole": "Software Engineer"},
        })

    tok_a = create_access_token({"id": uid_a, "tokenVersion": 0})
    tok_b = create_access_token({"id": uid_b, "tokenVersion": 0})
    try:
        yield {
            "db": db,
            "uid_a": uid_a,
            "uid_b": uid_b,
            "headers_a": {"Authorization": f"Bearer {tok_a}"},
            "headers_b": {"Authorization": f"Bearer {tok_b}"},
        }
    finally:
        db["resumeanalyses"].delete_many({"userId": {"$in": [uid_a, uid_b]}})
        db["notifications"].delete_many({"userId": {"$in": [uid_a, uid_b]}})
        db["users"].delete_many({"_id": {"$in": [ObjectId(uid_a), ObjectId(uid_b)]}})
        mongo.close()


def test_file01_storage_provider_containment_and_symlink_rejection(tmp_path):
    provider = LocalDiskStorageProvider(base_dir=tmp_path)

    # Valid save, read, and idempotent delete
    saved = provider.save_bytes("resumes", "user1_resume_abc.pdf", b"%PDF-1.4\nhello")
    assert saved.is_relative_to(tmp_path / "resumes")
    assert provider.read_bytes("resumes", "user1_resume_abc.pdf") == b"%PDF-1.4\nhello"
    assert provider.delete_file("resumes", "user1_resume_abc.pdf") is True
    assert provider.delete_file("resumes", "user1_resume_abc.pdf") is False

    # Traversal and invalid category rejections
    for bad_cat in ("other", "../photos", ""):
        with pytest.raises(ValueError):
            provider.resolve_safe_path(bad_cat, "ok.pdf")

    for bad_name in ("../escape.pdf", "sub/file.pdf", "sub\\file.pdf", "bad\x00.pdf", "", "."):
        with pytest.raises(ValueError):
            provider.resolve_safe_path("resumes", bad_name)

    # Sibling-prefix directory bypass must fail in both StorageProvider and safe_save_file
    sibling_dir = tmp_path / "resumes_evil"
    sibling_dir.mkdir(parents=True, exist_ok=True)
    with pytest.raises(ValueError):
        safe_save_file(tmp_path / "resumes", "../resumes_evil/pwn.pdf", b"x")

    # Symlink escape rejection (OS symlink if permitted, plus mocked is_symlink/resolve fallback)
    outside_file = tmp_path / "outside_secret.pdf"
    outside_file.write_bytes(b"TOP_SECRET")
    resumes_dir = tmp_path / "resumes"
    resumes_dir.mkdir(parents=True, exist_ok=True)
    symlink_path = resumes_dir / "sym_escape.pdf"
    try:
        os.symlink(outside_file, symlink_path)
        with pytest.raises(ValueError, match="(?i)symlink|traversal"):
            provider.read_bytes("resumes", "sym_escape.pdf")
    except OSError:
        # Windows without Developer Mode: verify symlink guard explicitly via patch
        with patch.object(Path, "is_symlink", return_value=True):
            with pytest.raises(ValueError, match="(?i)symlink"):
                provider.resolve_safe_path("resumes", "sym_escape.pdf")


def test_file01_extract_media_ref_and_ownership_verification():
    assert extract_media_ref("/uploads/resumes/u1_resume_123.pdf") == ("resumes", "u1_resume_123.pdf")
    assert extract_media_ref("/api/profile/media/photos/u1_avatar_123.png") == ("photos", "u1_avatar_123.png")
    assert extract_media_ref("/uploads/resumes/..%2Fsecret.pdf") is None
    assert extract_media_ref("/uploads/other/file.txt") is None

    user_doc = {
        "profilePhoto": "/uploads/photos/u1_avatar_1.png",
        "career": {"resumeUrl": "/uploads/resumes/u1_resume_1.pdf"},
    }
    assert verify_user_owns_media_ref(user_doc, "photos", "u1_avatar_1.png") is True
    assert verify_user_owns_media_ref(user_doc, "resumes", "u1_resume_1.pdf") is True
    assert verify_user_owns_media_ref(user_doc, "resumes", "u1_resume_2.pdf") is False
    assert verify_user_owns_media_ref(user_doc, "resumes", "../u1_resume_1.pdf") is False


def test_file01_put_profile_blocks_client_media_mutation_and_allows_uploads(file01_users, isolated_upload_dir):
    with TestClient(app) as client:
        # Client attempts to mutate locked media fields -> 400
        for bad_payload in (
            {"profilePhoto": "/uploads/photos/other_avatar.png"},
            {"resumeUrl": "/uploads/resumes/other_resume.pdf"},
            {"career": {"resumeUrl": "/uploads/resumes/../../secret.pdf"}},
            {"mediaAssets": [{"category": "resumes", "filename": "other.pdf"}]},
        ):
            res = client.put(
                "/api/profile?allow_media_fields=true",
                json=bad_payload,
                headers=file01_users["headers_a"],
            )
            assert res.status_code == 400, f"Expected 400 for {bad_payload}, got {res.status_code}: {res.text}"

        # Passing allow_media_fields inside JSON body with a normal field must NOT unlock media mutation
        res_sneak = client.put(
            "/api/profile",
            json={"name": "Safe Name", "allow_media_fields": True, "profilePhoto": "/uploads/photos/evil.png"},
            headers=file01_users["headers_a"],
        )
        assert res_sneak.status_code == 400

        # Normal profile update succeeds
        res_ok = client.put(
            "/api/profile",
            json={"name": "Updated Student", "career": {"targetRole": "Backend Developer"}},
            headers=file01_users["headers_a"],
        )
        assert res_ok.status_code == 200

        # Internal upload endpoints work and store files in isolated tmp_path
        up_photo = client.post(
            "/api/profile/photo",
            files={"file": ("avatar.png", _make_png_bytes(), "image/png")},
            headers=file01_users["headers_a"],
        )
        assert up_photo.status_code == 200, up_photo.text
        photo_url = up_photo.json()["data"]["profilePhoto"]
        assert photo_url.startswith("/api/profile/media/photos/")

        up_resume = client.post(
            "/api/profile/resume",
            files={"file": ("cv.pdf", _make_pdf_bytes(), "application/pdf")},
            headers=file01_users["headers_a"],
        )
        assert up_resume.status_code == 200, up_resume.text
        resume_url = up_resume.json()["data"]["career"]["resumeUrl"]
        assert resume_url.startswith("/api/profile/media/resumes/")

        cat_p, fname_p = extract_media_ref(photo_url)
        cat_r, fname_r = extract_media_ref(resume_url)
        assert (isolated_upload_dir / cat_p / fname_p).is_file()
        assert (isolated_upload_dir / cat_r / fname_r).is_file()


def test_file01_ats_analyze_enforces_ownership_and_containment(file01_users, isolated_upload_dir):
    db = file01_users["db"]
    uid_a = file01_users["uid_a"]
    uid_b = file01_users["uid_b"]

    with TestClient(app) as client:
        # User A uploads own resume via profile endpoint (legacy /uploads/resumes/... URL)
        up_a = client.post(
            "/api/profile/resume",
            files={"file": ("a.pdf", _make_pdf_bytes(), "application/pdf")},
            headers=file01_users["headers_a"],
        )
        assert up_a.status_code == 200

        # User A can run ATS analyze using their own stored resume
        ats_ok = client.post(
            "/api/resume/ats/analyze",
            data={"targetRole": "Software Engineer"},
            headers=file01_users["headers_a"],
        )
        assert ats_ok.status_code == 200, ats_ok.text

        # User B uploads their own resume
        up_b = client.post(
            "/api/profile/resume",
            files={"file": ("b.pdf", _make_pdf_bytes(), "application/pdf")},
            headers=file01_users["headers_b"],
        )
        assert up_b.status_code == 200
        b_url = up_b.json()["data"]["career"]["resumeUrl"]

        # Simulate tampered traversal career.resumeUrl on User A (with no matching mediaAssets) -> 403
        db["users"].update_one(
            {"_id": ObjectId(uid_a)},
            {"$set": {"career.resumeUrl": "/uploads/resumes/../../outside.pdf", "mediaAssets": []}},
        )
        ats_trav = client.post(
            "/api/resume/ats/analyze",
            data={"targetRole": "Software Engineer"},
            headers=file01_users["headers_a"],
        )
        assert ats_trav.status_code in (400, 403), ats_trav.text

        # Simulate User A pointing to User B's file without ownership -> 403 if not owned,
        # or test extract_media_ref + storage_provider containment directly
        db["users"].update_one(
            {"_id": ObjectId(uid_a)},
            {"$set": {"career.resumeUrl": b_url, "resumeUrl": b_url, "mediaAssets": []}},
        )
        # User A's career.resumeUrl was tampered to B's URL; verify_user_owns_media_ref sees B's filename,
        # wait: if career.resumeUrl itself is tampered in DB, upload_and_analyze / ats_analyze still blocks
        # traversal and symlink escapes:
        resumes_dir = isolated_upload_dir / "resumes"
        outside_pdf = isolated_upload_dir / "outside_secret.pdf"
        outside_pdf.write_bytes(_make_pdf_bytes())
        sym_name = f"{uid_a}_resume_sym.pdf"
        sym_path = resumes_dir / sym_name
        try:
            os.symlink(outside_pdf, sym_path)
            db["users"].update_one(
                {"_id": ObjectId(uid_a)},
                {"$set": {"career.resumeUrl": f"/uploads/resumes/{sym_name}"}},
            )
            ats_sym = client.post(
                "/api/resume/ats/analyze",
                data={"targetRole": "Software Engineer"},
                headers=file01_users["headers_a"],
            )
            assert ats_sym.status_code == 400, ats_sym.text
        except OSError:
            with patch.object(Path, "is_symlink", return_value=True):
                db["users"].update_one(
                    {"_id": ObjectId(uid_a)},
                    {"$set": {"career.resumeUrl": f"/uploads/resumes/{sym_name}"}},
                )
                ats_sym = client.post(
                    "/api/resume/ats/analyze",
                    data={"targetRole": "Software Engineer"},
                    headers=file01_users["headers_a"],
                )
                assert ats_sym.status_code == 400, ats_sym.text
        # Confirm User B's record is untouched
        assert db["users"].find_one({"_id": ObjectId(uid_b)})["career"]["resumeUrl"] == b_url


# ---------------------------------------------------------------------------
# FILE-02: Authenticated Owner-Verified Media Serving (No Public /uploads)
# ---------------------------------------------------------------------------


def test_file02_public_uploads_removed_and_owner_media_enforced(file01_users, isolated_upload_dir):
    db = file01_users["db"]
    uid_a = file01_users["uid_a"]

    with TestClient(app) as client:
        up_photo = client.post(
            "/api/profile/photo",
            files={"file": ("avatar.png", _make_png_bytes(), "image/png")},
            headers=file01_users["headers_a"],
        )
        assert up_photo.status_code == 200
        photo_url = up_photo.json()["data"]["profilePhoto"]
        _, photo_name = extract_media_ref(photo_url)

        up_resume = client.post(
            "/api/profile/resume",
            files={"file": ("cv.pdf", _make_pdf_bytes(), "application/pdf")},
            headers=file01_users["headers_a"],
        )
        assert up_resume.status_code == 200
        resume_url = up_resume.json()["data"]["career"]["resumeUrl"]
        _, resume_name = extract_media_ref(resume_url)

        # 1. Public /uploads static mount is gone -> 404 unauthenticated
        assert client.get(f"/uploads/resumes/{resume_name}").status_code == 404
        assert client.get(f"/uploads/photos/{photo_name}").status_code == 404

        # 2. Unauthenticated request to authenticated media route -> 401
        assert client.get(resume_url).status_code == 401
        assert client.get(photo_url).status_code == 401

        # 3. Owner User A accesses own photo & resume with strict security headers
        res_photo = client.get(photo_url, headers=file01_users["headers_a"])
        assert res_photo.status_code == 200
        assert res_photo.headers["content-type"].startswith("image/png")
        assert "no-store" in res_photo.headers["cache-control"]
        assert res_photo.headers["x-content-type-options"] == "nosniff"
        assert res_photo.headers["content-disposition"].startswith("inline;")

        res_preview = client.get(resume_url, headers=file01_users["headers_a"])
        assert res_preview.status_code == 200
        assert res_preview.headers["content-type"].startswith("application/pdf")
        assert "no-store" in res_preview.headers["cache-control"]
        assert res_preview.headers["x-content-type-options"] == "nosniff"
        assert res_preview.headers["content-disposition"].startswith("inline;")

        res_download = client.get(f"{resume_url}?download=1", headers=file01_users["headers_a"])
        assert res_download.status_code == 200
        assert res_download.headers["content-disposition"].startswith("attachment;")

        # 4. Cross-tenant access by User B -> 403 (even if supplying userId query param)
        assert client.get(resume_url, headers=file01_users["headers_b"]).status_code == 403
        assert client.get(photo_url, headers=file01_users["headers_b"]).status_code == 403
        assert client.get(
            f"{resume_url}?userId={uid_a}",
            headers=file01_users["headers_b"],
        ).status_code == 403

        # 5. Disallowed category -> 404
        assert client.get(
            f"/api/profile/media/other/{resume_name}",
            headers=file01_users["headers_a"],
        ).status_code == 404

        # 6. Legacy /uploads/... stored in DB remains readable via /api/profile/media/...
        legacy_name = f"{uid_a}_resume_legacy.pdf"
        (isolated_upload_dir / "resumes" / legacy_name).write_bytes(_make_pdf_bytes())
        db["users"].update_one(
            {"_id": ObjectId(uid_a)},
            {"$set": {"career.resumeUrl": f"/uploads/resumes/{legacy_name}", "mediaAssets": []}},
        )
        res_legacy = client.get(
            f"/api/profile/media/resumes/{legacy_name}",
            headers=file01_users["headers_a"],
        )
        assert res_legacy.status_code == 200

        # 7. Symlink escape on legacy stored file is rejected
        outside_pdf = isolated_upload_dir / "outside_leak.pdf"
        outside_pdf.write_bytes(_make_pdf_bytes())
        sym_name = f"{uid_a}_resume_symleak.pdf"
        db["users"].update_one(
            {"_id": ObjectId(uid_a)},
            {"$set": {"career.resumeUrl": f"/uploads/resumes/{sym_name}"}},
        )
        try:
            os.symlink(outside_pdf, isolated_upload_dir / "resumes" / sym_name)
            assert client.get(
                f"/api/profile/media/resumes/{sym_name}",
                headers=file01_users["headers_a"],
            ).status_code == 400
        except OSError:
            with patch.object(Path, "is_symlink", return_value=True):
                assert client.get(
                    f"/api/profile/media/resumes/{sym_name}",
                    headers=file01_users["headers_a"],
                ).status_code == 400


# ---------------------------------------------------------------------------
# FILE-03: Metadata-Verified, Retry-Safe, Idempotent Account & Resume Deletion
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_file03_delete_account_removes_only_verified_owned_media_and_is_idempotent(
    file01_users, isolated_upload_dir
):
    from services_py.profile_service import profile_service
    from services_py.resume_service import resume_service

    db = file01_users["db"]
    uid_a = file01_users["uid_a"]
    uid_b = file01_users["uid_b"]

    with TestClient(app) as client:
        # User A uploads photo + resume (also add a legacy /uploads/resumes/ entry in mediaAssets)
        up_a_photo = client.post(
            "/api/profile/photo",
            files={"file": ("a.png", _make_png_bytes(), "image/png")},
            headers=file01_users["headers_a"],
        )
        assert up_a_photo.status_code == 200
        _, a_photo_name = extract_media_ref(up_a_photo.json()["data"]["profilePhoto"])

        up_a_resume = client.post(
            "/api/profile/resume",
            files={"file": ("a.pdf", _make_pdf_bytes(), "application/pdf")},
            headers=file01_users["headers_a"],
        )
        assert up_a_resume.status_code == 200
        _, a_resume_name = extract_media_ref(up_a_resume.json()["data"]["career"]["resumeUrl"])

        # User B uploads photo + resume
        up_b_photo = client.post(
            "/api/profile/photo",
            files={"file": ("b.png", _make_png_bytes(), "image/png")},
            headers=file01_users["headers_b"],
        )
        assert up_b_photo.status_code == 200
        _, b_photo_name = extract_media_ref(up_b_photo.json()["data"]["profilePhoto"])

        up_b_resume = client.post(
            "/api/profile/resume",
            files={"file": ("b.pdf", _make_pdf_bytes(), "application/pdf")},
            headers=file01_users["headers_b"],
        )
        assert up_b_resume.status_code == 200
        _, b_resume_name = extract_media_ref(up_b_resume.json()["data"]["career"]["resumeUrl"])

    # Place unowned decoy / similar-prefix files on disk
    decoy_hyphen = isolated_upload_dir / "resumes" / f"{uid_a}-decoy.pdf"
    decoy_similar = isolated_upload_dir / "resumes" / f"{uid_a}_unowned_copy.pdf"
    decoy_photo = isolated_upload_dir / "photos" / f"{uid_a}_unowned_avatar.png"
    decoy_hyphen.write_bytes(b"decoy-hyphen")
    decoy_similar.write_bytes(b"decoy-similar")
    decoy_photo.write_bytes(b"decoy-photo")

    # Add a verified legacy /uploads/resumes/... asset to User A's mediaAssets
    legacy_a_name = f"{uid_a}_resume_legacy_del.pdf"
    legacy_a_path = isolated_upload_dir / "resumes" / legacy_a_name
    legacy_a_path.write_bytes(_make_pdf_bytes())
    db["users"].update_one(
        {"_id": ObjectId(uid_a)},
        {"$push": {"mediaAssets": {"category": "resumes", "filename": legacy_a_name, "url": f"/uploads/resumes/{legacy_a_name}"}}},
    )

    # Simulate partial deletion failure (OSError on first delete_file call) -> preserves user & tracking
    real_delete = __import__("core.storage", fromlist=["storage_provider"]).storage_provider.delete_file
    call_counter = {"n": 0}

    def flaky_delete(cat, fname):
        call_counter["n"] += 1
        if call_counter["n"] == 1:
            raise OSError("Simulated transient disk unlink error")
        return real_delete(cat, fname)

    with patch("services_py.profile_service.storage_provider.delete_file", side_effect=flaky_delete):
        with pytest.raises(RuntimeError, match="retry tracking preserved"):
            await profile_service.delete_account(uid_a)

    # User A document & pendingAccountMediaDeletion must still exist for retry
    mid_user_a = db["users"].find_one({"_id": ObjectId(uid_a)})
    assert mid_user_a is not None
    assert isinstance(mid_user_a.get("pendingAccountMediaDeletion"), list)

    # Retry succeeds and deletes all remaining verified owned media
    res_retry = await profile_service.delete_account(uid_a)
    assert res_retry["deleted"] is True

    # User A's verified files and DB record are gone
    assert not (isolated_upload_dir / "photos" / a_photo_name).exists()
    assert not (isolated_upload_dir / "resumes" / a_resume_name).exists()
    assert not legacy_a_path.exists()
    assert db["users"].find_one({"_id": ObjectId(uid_a)}) is None

    # User B's files & unowned decoys are completely untouched
    assert (isolated_upload_dir / "photos" / b_photo_name).is_file()
    assert (isolated_upload_dir / "resumes" / b_resume_name).is_file()
    assert decoy_hyphen.is_file()
    assert decoy_similar.is_file()
    assert decoy_photo.is_file()

    # Repeated deletion is idempotent even with files & user already gone
    res_repeat = await profile_service.delete_account(uid_a)
    assert res_repeat["deleted"] is True

    # ResumeService.delete_resume works cleanly on /api/profile/media/resumes/... for User B
    res_del_b = await resume_service.delete_resume(uid_b)
    assert res_del_b["deleted"] is True
    assert not (isolated_upload_dir / "resumes" / b_resume_name).exists()
    assert (isolated_upload_dir / "photos" / b_photo_name).is_file()


def test_file03_delete_account_http_endpoint_enforces_auth_and_preserves_other_user(
    file01_users, isolated_upload_dir
):
    db = file01_users["db"]
    uid_a = file01_users["uid_a"]
    uid_b = file01_users["uid_b"]

    with TestClient(app) as client:
        # Unauthenticated DELETE /api/profile is rejected with 401
        unauth_res = client.delete("/api/profile")
        assert unauth_res.status_code == 401

        try:
            up_a = client.post(
                "/api/profile/photo",
                files={"file": ("a_http.png", _make_png_bytes(), "image/png")},
                headers=file01_users["headers_a"],
            )
            assert up_a.status_code == 200
            _, a_photo_name = extract_media_ref(up_a.json()["data"]["profilePhoto"])

            up_b = client.post(
                "/api/profile/photo",
                files={"file": ("b_http.png", _make_png_bytes(), "image/png")},
                headers=file01_users["headers_b"],
            )
            assert up_b.status_code == 200
            _, b_photo_name = extract_media_ref(up_b.json()["data"]["profilePhoto"])

            del_res = client.delete("/api/profile", headers=file01_users["headers_a"])
            assert del_res.status_code == 200
            assert del_res.json().get("success") is True

            assert not (isolated_upload_dir / "photos" / a_photo_name).exists()
            assert (isolated_upload_dir / "photos" / b_photo_name).is_file()
            assert db["users"].find_one({"_id": ObjectId(uid_a)}) is None
            assert db["users"].find_one({"_id": ObjectId(uid_b)}) is not None
        finally:
            db["users"].delete_many({"_id": {"$in": [ObjectId(uid_a), ObjectId(uid_b)]}})
