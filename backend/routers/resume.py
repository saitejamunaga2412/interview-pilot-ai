import os
from pathlib import Path
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status, Query, Request
from fastapi.responses import Response
from typing import Dict, Any, Optional
from core.config import settings
from core.security import get_current_user
from core.file_security import (
    validate_resume_pdf,
    validate_resume_docx,
    generate_safe_upload_filename,
    read_bounded_upload_file
)
from core.storage import (
    storage_provider,
    extract_media_ref,
    verify_user_owns_media_ref,
    build_media_asset_record,
)
from services_py.resume_service import resume_service
from services_py.ats_service import ats_service
from services_py.resume_improvement_service import resume_improvement_service
from core.database import get_database, to_object_id

router = APIRouter(prefix="/api/resume", tags=["Resume ATS"])

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/octet-stream"
}

def validate_resume_file(filename: str, content_type: Optional[str], size: int, content: Optional[bytes] = None):
    ext = Path(filename).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Only PDF and DOCX resume formats are supported."}
        )

    if content_type and content_type.lower() not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Invalid document MIME type. Please upload a valid PDF or DOCX file."}
        )

    max_bytes = settings.RESUME_MAX_SIZE_MB * 1024 * 1024
    if size > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={"success": False, "message": f"File size exceeds the {settings.RESUME_MAX_SIZE_MB}MB limit."}
        )

    if content:
        if ext == ".pdf":
            if content[:4] == b"PK\x03\x04":
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"success": False, "message": "ZIP or DOCX archive cannot be uploaded with a .pdf extension."}
                )
            try:
                validate_resume_pdf(content, content_type, max_bytes)
            except ValueError as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"success": False, "message": str(e)}
                )
        elif ext == ".docx":
            try:
                validate_resume_docx(content, content_type, max_bytes)
            except ValueError as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"success": False, "message": str(e)}
                )

@router.post("/upload")
@router.post("/analyze")
async def upload_and_analyze(
    file: Optional[UploadFile] = File(None),
    resume: Optional[UploadFile] = File(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    upload_file = file or resume
    if not upload_file:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Please provide a resume file."}
        )

    max_bytes = settings.RESUME_MAX_SIZE_MB * 1024 * 1024
    content = await read_bounded_upload_file(upload_file, max_bytes)
    validate_resume_file(upload_file.filename or "resume.pdf", upload_file.content_type, len(content), content=content)

    ext = Path(upload_file.filename or "resume.pdf").suffix.lower() or ".pdf"
    try:
        filename = generate_safe_upload_filename(user_id, ext, prefix="resume_")
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(e)}
        )

    saved_path = storage_provider.save_bytes("resumes", filename, content)

    try:
        res = await resume_service.parse_and_analyze(user_id, content, filename)
    except ValueError as ve:
        try:
            saved_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(ve)}
        )
    except Exception as exc:
        try:
            saved_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"success": False, "message": f"Failed to parse resume: {str(exc)}"}
        )

    return {
        "success": True,
        "message": "Resume parsed successfully",
        "data": res
    }

@router.post("/ats/analyze")
async def ats_analyze(
    file: Optional[UploadFile] = File(None),
    resume: Optional[UploadFile] = File(None),
    targetRole: Optional[str] = Form(None),
    jobDescription: Optional[str] = Form(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    upload_file = file or resume

    content = None
    filename = "resume.pdf"

    if upload_file:
        max_bytes = settings.RESUME_MAX_SIZE_MB * 1024 * 1024
        content = await read_bounded_upload_file(upload_file, max_bytes)
        filename = upload_file.filename or "resume.pdf"
        validate_resume_file(filename, upload_file.content_type, len(content), content=content)

        # Save uploaded file safely
        ext = Path(filename).suffix.lower() or ".pdf"
        try:
            saved_filename = generate_safe_upload_filename(user_id, ext, prefix="ats_")
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": str(e)}
            )
        storage_provider.save_bytes("resumes", saved_filename, content)
        db = get_database()
        user_oid = to_object_id(user_id)
        if user_oid:
            ats_url = f"/api/profile/media/resumes/{saved_filename}"
            await db["users"].update_one(
                {"_id": user_oid},
                {
                    "$push": {
                        "mediaAssets": {
                            "$each": [build_media_asset_record("resumes", saved_filename, ats_url)],
                            "$slice": -20,
                        }
                    }
                },
            )
        filename = saved_filename
    else:
        # Check if user already has an uploaded resume file on disk (strictly owned & contained)
        db = get_database()
        user_oid = to_object_id(user_id)
        user = await db["users"].find_one({"_id": user_oid})
        resume_url = (user.get("career", {}) or {}).get("resumeUrl") if user else None
        if not resume_url and user:
            resume_url = user.get("resumeUrl")
        if resume_url:
            media_ref = extract_media_ref(resume_url)
            if not media_ref or media_ref[0] != "resumes" or not verify_user_owns_media_ref(user, "resumes", media_ref[1]):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={"success": False, "message": "Unauthorized or invalid stored resume reference."}
                )
            try:
                content = storage_provider.read_bytes("resumes", media_ref[1])
                filename = media_ref[1]
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"success": False, "message": "Invalid stored resume file path."}
                )
            except FileNotFoundError:
                content = None

        if not content:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "No resume file provided. Please upload a PDF resume to analyze."}
            )

    try:
        result = await ats_service.analyze_resume(
            user_id=user_id,
            file_bytes=content,
            filename=filename,
            target_role_input=targetRole,
            job_description=jobDescription
        )
        return {
            "success": True,
            "message": "ATS analysis complete",
            "data": result,
            "analysis": result.get("analysis", {})
        }
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(ve)}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"success": False, "message": f"Resume analysis is temporarily unavailable. Please try again. ({str(e)})"}
        )

@router.get("/ats/latest")
async def get_latest_ats(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    latest = await ats_service.get_latest_analysis(user_id)
    return {
        "success": True,
        "data": latest,
        "analysis": latest.get("analysis") if latest else None
    }

@router.get("/ats/history")
async def get_ats_history(
    limit: int = Query(15, ge=1, le=50),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    history = await ats_service.get_history(user_id, limit)
    return {
        "success": True,
        "data": history
    }

@router.put("/verify")
async def verify_extracted_resume(
    payload: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    try:
        updated = await resume_service.verify_and_update_fields(user_id, payload)
        return {
            "success": True,
            "message": "Resume extracted fields updated and verified",
            "data": {"resumeData": updated}
        }
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(ve)}
        )


@router.post("/improve/suggest")
async def suggest_resume_improvements(
    payload: Optional[Dict[str, Any]] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    payload = payload if isinstance(payload, dict) else {}
    user_id = current_user["id"]
    target_role = payload.get("targetRole")
    additional_context = payload.get("additionalContext")
    section = payload.get("section")
    if target_role is not None and not isinstance(target_role, str):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"success": False, "message": "targetRole must be a string."})
    if additional_context is not None and not isinstance(additional_context, str):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"success": False, "message": "additionalContext must be a string."})
    if section is not None and not isinstance(section, str):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"success": False, "message": "section must be a string."})
    try:
        res = await resume_improvement_service.generate_suggestions(
            user_id=user_id,
            target_role=target_role,
            additional_context=additional_context,
            section=section
        )
        return {"success": True, "message": "Guided resume improvement suggestions generated", "data": res}
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"success": False, "message": str(ve)})


@router.post("/improve/apply")
async def apply_resume_improvements(
    payload: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    if not isinstance(payload, dict) or not isinstance(payload.get("approvedSuggestions"), list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "approvedSuggestions list is required."}
        )
    user_id = current_user["id"]
    try:
        version_doc = await resume_improvement_service.apply_approved_updates(
            user_id=user_id,
            approved_items=payload.get("approvedSuggestions", []),
            version_label=payload.get("label") if isinstance(payload.get("label"), str) else None
        )
        return {"success": True, "message": "New resume version saved without altering original", "data": version_doc}
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"success": False, "message": str(ve)})


@router.get("/versions")
async def list_resume_versions(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    versions = await resume_improvement_service.list_versions(user_id)
    return {"success": True, "data": versions}


@router.post("/versions/{version_id}/restore")
async def restore_resume_version(version_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        res = await resume_improvement_service.restore_version(user_id, version_id)
        return {"success": True, "message": "Resume version restored", "data": res}
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"success": False, "message": str(ve)})


@router.get("/export")
async def export_resume_document(
    format: str = Query("pdf", pattern="^(pdf|docx)$"),
    versionId: Optional[str] = None,
    template: str = Query("classic", pattern="^(classic|modern)$"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    try:
        file_bytes, media_type, out_name = await resume_improvement_service.export_resume_bytes(
            user_id=user_id,
            fmt=format,
            version_id=versionId,
            template=template
        )
        return Response(
            content=file_bytes,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{out_name}"'}
        )
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail={"success": False, "message": str(ve)})


@router.get("")
async def get_resume(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await resume_service.get_resume_details(user_id)
    return {
        "success": True,
        "message": "Resume fetched successfully",
        "data": res
    }

@router.delete("")
async def delete_resume(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await resume_service.delete_resume(user_id)
    if not res.get("deleted"):
        status_code = res.get("status_code", status.HTTP_400_BAD_REQUEST)
        raise HTTPException(
            status_code=status_code,
            detail={"success": False, "message": res.get("message", "Resume deletion failed")}
        )
    return {
        "success": True,
        "message": res.get("message", "Resume deleted successfully"),
        "data": res
    }
