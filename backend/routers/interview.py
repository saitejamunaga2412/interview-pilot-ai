from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from typing import Dict, Any, Optional
from core.security import get_current_user
from services_py.interview_service import (
    interview_service,
    SJTValidationError,
    SJTAttemptConflictError,
    SessionNotFoundError,
    SJTIndexUnavailableError
)

interview_router = APIRouter(tags=["AI Interview Studio"])
result_router = APIRouter(prefix="/api/result", tags=["Interview Results"])

@interview_router.post("/generate")
async def generate_questions(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await interview_service.create_session(
        user_id=user_id,
        role=payload.get("role", "Software Engineer"),
        level=payload.get("level", "Junior"),
        is_timed=payload.get("isTimedInterview", False),
        duration=payload.get("duration", 30),
        interview_mode=payload.get("interviewMode", "technical"),
        use_resume=payload.get("useResume", False),
        company=payload.get("company") or payload.get("companyName")
    )
    return {
        "success": True,
        "message": "Interview questions generated successfully",
        "data": res
    }

@interview_router.get("/roles")
async def get_roles():
    from core.database import get_database, serialize_doc
    db = get_database()
    roles = await db["jobroles"].find({}).sort("title", 1).to_list(50)
    if not roles:
        roles = [
            {"title": "Software Engineer", "category": "Core"},
            {"title": "Frontend Developer", "category": "Web"},
            {"title": "Backend Architect", "category": "Backend"},
            {"title": "Full Stack Developer", "category": "Web"},
            {"title": "Machine Learning Engineer", "category": "AI/ML"}
        ]
    return {
        "success": True,
        "message": "Roles fetched successfully",
        "data": serialize_doc(roles)
    }

@result_router.post("/evaluate")
async def evaluate_answer(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        res = await interview_service.evaluate_answer(user_id, payload)
        return {
            "success": True,
            "message": "Answer evaluated successfully",
            "data": res
        }
    except SJTIndexUnavailableError as ie:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"success": False, "message": str(ie), "error": "ServiceUnavailable"}
        )
    except SJTAttemptConflictError as ce:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"success": False, "message": str(ce), "error": "AttemptAlreadyCompleted"}
        )
    except SJTValidationError as ve:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"success": False, "message": str(ve), "error": "UnprocessableEntity"}
        )
    except SessionNotFoundError as se:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": str(se), "error": "SessionNotFound"}
        )
    except PermissionError as pe:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "message": str(pe), "error": "Forbidden"}
        )
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"success": False, "message": str(ve), "error": "ValidationError"}
        )

@result_router.get("/history")
async def get_history(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    history = await interview_service.get_history(user_id)
    return {
        "success": True,
        "message": "History retrieved successfully",
        "data": history
    }

@result_router.get("/session/{session_id}")
async def get_session(session_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        details = await interview_service.get_session_details(user_id, session_id)
        return {
            "success": True,
            "message": "Session details retrieved successfully",
            "data": details
        }
    except ValueError:
        raise HTTPException(status_code=404, detail="Session not found")

@result_router.delete("/session/{session_id}")
@result_router.delete("/delete/{session_id}")
async def delete_session(session_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        res = await interview_service.delete_session(user_id, session_id)
        return {
            "success": True,
            "message": res["message"],
            "data": None
        }
    except ValueError:
        raise HTTPException(status_code=404, detail="Session not found")

@result_router.delete("/clear")
@result_router.delete("/clear-history")
async def clear_history(current_user: Dict[str, Any] = Depends(get_current_user)):
    from core.database import get_database
    db = get_database()
    user_id = current_user["id"]
    await db["interviewsessions"].delete_many({"userId": user_id})
    await db["results"].delete_many({"userId": user_id})
    return {
        "success": True,
        "message": "History cleared successfully",
        "data": None
    }

@result_router.get("/insights")
async def get_insights(current_user: Dict[str, Any] = Depends(get_current_user)):
    from services_py.dashboard_service import dashboard_service
    user_id = current_user["id"]
    insights = await dashboard_service.get_user_result_insights(user_id)
    return {
        "success": True,
        "message": "Insights retrieved successfully",
        "data": insights
    }

@result_router.get("/report/{session_id}")
@result_router.get("/download-report/{session_id}")
async def download_report(session_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Downloads a comprehensive, styled PDF evaluation report for the specified interview session.
    """
    user_id = current_user["id"]
    try:
        details = await interview_service.get_session_details(user_id, session_id)
        session = details.get("session", {})
        questions = details.get("questions", [])
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": "Interview session not found or unauthorized access."}
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": "Unable to locate interview session."}
        )


    try:
        from services_py.report_generator import generate_interview_pdf
        pdf_bytes = generate_interview_pdf(session, questions, current_user)
    except Exception as ex:
        from io import BytesIO
        from reportlab.pdfgen import canvas
        buffer = BytesIO()
        p = canvas.Canvas(buffer)
        p.drawString(100, 750, "InterviewPilot AI — Evaluation Report")
        p.drawString(100, 720, f"Session ID: {session_id}")
        p.drawString(100, 690, f"Candidate: {current_user.get('name', 'Candidate')}")
        p.drawString(100, 660, f"Role: {session.get('role', 'General')}")
        p.drawString(100, 630, f"Score: {session.get('overallScore', 0)}%")
        p.showPage()
        p.save()
        buffer.seek(0)
        pdf_bytes = buffer.getvalue()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=Interview_Report_{session_id}.pdf"
        }
    )

