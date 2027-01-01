import os
import re
from pathlib import Path
from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File, Query
from fastapi.responses import Response
from typing import Dict, Any, Optional
from core.config import settings
from core.security import get_current_user
from core.file_security import (
    validate_profile_photo,
    validate_resume_pdf,
    generate_safe_upload_filename,
    read_bounded_upload_file
)
from core.storage import (
    storage_provider,
    build_media_asset_record,
    verify_user_owns_media_ref,
)
from services_py.profile_service import profile_service

router = APIRouter(prefix="/api/profile", tags=["Profile"])

_MEDIA_CONTENT_TYPES = {
    "photos": {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    },
    "resumes": {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    },
}

@router.get("")
async def get_profile(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        profile = await profile_service.get_profile(user_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "User session invalid or user not found"}
        )
    completion = {"percentage": profile.get("completionPercentage", 0)}
    return {
        "success": True,
        "message": "Profile retrieved successfully",
        "data": {
            **profile,
            "user": profile,
            "completion": completion
        }
    }

@router.put("")
async def update_profile(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        updated = await profile_service.update_profile(user_id, payload)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(e)}
        )
    completion = {"percentage": updated.get("completionPercentage", 0)}
    return {
        "success": True,
        "message": "Profile updated successfully",
        "data": {
            **updated,
            "user": updated,
            "completion": completion
        }
    }

@router.post("/photo")
@router.post("/upload-photo")
async def upload_photo(
    file: Optional[UploadFile] = File(None),
    photo: Optional[UploadFile] = File(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    upload_file = file or photo
    if not upload_file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Please provide an image file."}
        )

    user_id = current_user["id"]
    max_photo_bytes = settings.PHOTO_MAX_SIZE_MB * 1024 * 1024
    content = await read_bounded_upload_file(upload_file, max_photo_bytes)
    if len(content) == 0:
        alt_file = photo if upload_file is file else file
        if alt_file:
            alt_content = await read_bounded_upload_file(alt_file, max_photo_bytes)
            if len(alt_content) > 0:
                upload_file = alt_file
                content = alt_content

    # Deep server-side content validation (JPEG, PNG, WebP)
    try:
        actual_format, safe_ext = validate_profile_photo(
            content=content,
            declared_content_type=upload_file.content_type,
            max_size_bytes=settings.PHOTO_MAX_SIZE_MB * 1024 * 1024
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(e)}
        )

    # Safe filename and atomic storage (immune to path traversal and partial files)
    filename = generate_safe_upload_filename(user_id, safe_ext, prefix="avatar_")
    try:
        storage_provider.save_bytes("photos", filename, content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"success": False, "message": f"Failed to save profile photo: {e}"}
        )

    photo_url = f"/api/profile/media/photos/{filename}"
    asset_rec = build_media_asset_record("photos", filename, photo_url)
    await profile_service.update_profile(
        user_id,
        {"profilePhoto": photo_url, "_mediaAssetRecord": asset_rec},
        allow_media_fields=True,
    )
    profile = await profile_service.get_profile(user_id)
    completion = {"percentage": profile.get("completionPercentage", 0)}
    return {
        "success": True,
        "message": "Profile photo uploaded successfully",
        "data": {
            **profile,
            "user": profile,
            "completion": completion
        }
    }

@router.post("/resume")
@router.post("/upload-resume")
async def upload_resume(
    file: Optional[UploadFile] = File(None),
    resume: Optional[UploadFile] = File(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    upload_file = file or resume
    if not upload_file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Please provide a resume PDF file."}
        )

    user_id = current_user["id"]
    max_resume_bytes = settings.RESUME_MAX_SIZE_MB * 1024 * 1024
    content = await read_bounded_upload_file(upload_file, max_resume_bytes)
    if len(content) == 0:
        alt_file = resume if upload_file is file else file
        if alt_file:
            alt_content = await read_bounded_upload_file(alt_file, max_resume_bytes)
            if len(alt_content) > 0:
                upload_file = alt_file
                content = alt_content

    # Deep server-side content validation (PDF Only)
    try:
        validate_resume_pdf(
            content=content,
            declared_content_type=upload_file.content_type,
            max_size_bytes=settings.RESUME_MAX_SIZE_MB * 1024 * 1024
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(e)}
        )

    # Safe filename and atomic storage (immune to path traversal and partial files)
    filename = generate_safe_upload_filename(user_id, ".pdf", prefix="resume_")
    try:
        storage_provider.save_bytes("resumes", filename, content)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"success": False, "message": f"Failed to save resume: {e}"}
        )

    resume_url = f"/api/profile/media/resumes/{filename}"
    asset_rec = build_media_asset_record("resumes", filename, resume_url)
    await profile_service.update_profile(
        user_id,
        {"career": {"resumeUrl": resume_url}, "resumeUrl": resume_url, "_mediaAssetRecord": asset_rec},
        allow_media_fields=True,
    )
    profile = await profile_service.get_profile(user_id)
    completion = {"percentage": profile.get("completionPercentage", 0)}
    return {
        "success": True,
        "message": "Resume uploaded successfully",
        "data": {
            **profile,
            "user": profile,
            "completion": completion
        }
    }

@router.get("/media/{category}/{filename}")
async def get_authenticated_media(
    category: str,
    filename: str,
    download: int = Query(0, ge=0, le=1),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    cat_norm = (category or "").strip().lower()
    if cat_norm not in _MEDIA_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": "Media category not found."},
        )

    if not verify_user_owns_media_ref(current_user, cat_norm, filename):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "message": "Access denied: media file is not owned by the authenticated user."},
        )

    ext = Path(filename).suffix.lower()
    media_type = _MEDIA_CONTENT_TYPES[cat_norm].get(ext)
    if not media_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Unsupported media file type."},
        )

    try:
        content = storage_provider.read_bytes(cat_norm, filename)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Invalid media file path."},
        )
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": "Media file not found."},
        )

    safe_ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name) or f"file{ext}"
    if cat_norm == "resumes" and (download == 1 or ext == ".docx"):
        disposition = f'attachment; filename="{safe_ascii_name}"'
    else:
        disposition = f'inline; filename="{safe_ascii_name}"'

    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": disposition,
        },
    )


@router.delete("")
async def delete_account(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await profile_service.delete_account(user_id)
    return {
        "success": True,
        "message": res["message"],
        "data": None
    }
