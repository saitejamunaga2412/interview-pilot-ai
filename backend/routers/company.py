from fastapi import APIRouter, Depends, HTTPException, status, Query
from typing import Dict, Any, Optional
from core.security import get_current_user, get_optional_user
from services_py.company_service import company_service

router = APIRouter(prefix="/api/company", tags=["Company Hub"])

@router.get("")
@router.get("/all")
async def get_all_companies(
    search: Optional[str] = Query(None, description="Search by company name"),
    tier: Optional[str] = Query(None, description="Filter by company tier"),
    difficulty: Optional[int] = Query(None, ge=1, le=10, description="Filter by difficulty level")
):
    companies = await company_service.get_all_companies(search=search, tier=tier, difficulty=difficulty)
    return {
        "success": True,
        "message": "Companies fetched successfully",
        "data": {"companies": companies}
    }

@router.get("/{name}/resources")
async def get_company_resources(name: str):
    res = await company_service.get_company_resources(name)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": f"Company '{name}' not found"}
        )
    return {
        "success": True,
        "message": "Company preparation resources fetched successfully",
        "data": res
    }

@router.get("/{name}/roadmap")
async def get_company_roadmap(name: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await company_service.get_company_roadmap(user_id=user_id, company_name=name)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": f"Company '{name}' not found"}
        )
    return {
        "success": True,
        "message": "Company roadmap retrieved successfully",
        "data": res
    }

@router.post("/{name}/roadmap")
async def generate_company_roadmap_by_name(
    name: str,
    payload: Optional[Dict[str, Any]] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    payload = payload or {}
    roadmap = await company_service.generate_company_roadmap(
        user_id=user_id,
        company_name=name,
        timeframe_days=int(payload.get("timeframeDays", 30)),
        student_level=payload.get("studentLevel", "Intermediate"),
        regenerate=bool(payload.get("regenerate", False))
    )
    if roadmap is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": f"Company '{name}' not found"}
        )
    return {
        "success": True,
        "message": "Roadmap generated",
        "data": {"roadmap": roadmap}
    }

@router.get("/{name}")
async def get_company_details(name: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await company_service.get_company_details(name, user_id)
    if not res or not res.get("company"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": f"Company '{name}' not found"}
        )
    return {
        "success": True,
        "message": "Company fetched successfully",
        "data": res
    }

@router.post("/roadmap")
async def generate_roadmap(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    roadmap = await company_service.generate_roadmap(
        user_id=user_id,
        company_id=payload.get("companyId", ""),
        timeframe_days=int(payload.get("timeframeDays", 30)),
        student_level=payload.get("studentLevel", "Junior")
    )
    return {
        "success": True,
        "message": "Roadmap generated",
        "data": {"roadmap": roadmap}
    }

@router.post("/mentor-chat")
async def mentor_chat(payload: Dict[str, Any], current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    reply = await company_service.mentor_chat(
        company_name=payload.get("companyName", "Tech Company"),
        user_level=payload.get("userLevel", "Junior"),
        history=payload.get("history", []),
        current_message=payload.get("currentMessage", "")
    )
    return {
        "success": True,
        "message": "Mentor replied",
        "data": {"reply": reply}
    }
