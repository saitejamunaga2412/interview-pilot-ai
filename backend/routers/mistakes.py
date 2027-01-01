from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Dict, Any, Optional
from core.security import get_current_user
from services_py.mistake_service import mistake_service

router = APIRouter(prefix="/api/mistakes", tags=["Mistake Notebook"])

@router.get("")
async def get_mistakes(
    domain: Optional[str] = None,
    sourceType: Optional[str] = None,
    status: Optional[str] = None,
    difficulty: Optional[str] = None,
    search: Optional[str] = None,
    sort: Optional[str] = "recent",
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    resolved: Optional[bool] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    target_domain = domain or sourceType
    result = await mistake_service.get_mistakes(
        user_id=user_id,
        resolved=resolved,
        domain=target_domain,
        status=status,
        difficulty=difficulty,
        search=search,
        sort=sort or "recent",
        page=page,
        limit=limit
    )
    return {
        "success": True,
        "data": {
            "mistakes": result["mistakes"],
            "pagination": result["pagination"]
        },
        "pagination": result["pagination"]
    }

@router.get("/stats")
async def get_stats(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    stats = await mistake_service.get_stats(user_id)
    return {
        "success": True,
        "data": stats
    }

@router.get("/{mistake_id}")
async def get_mistake_detail(mistake_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    detail = await mistake_service.get_mistake_by_id(user_id, mistake_id)
    if not detail:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mistake record not found or access denied."
        )
    return {
        "success": True,
        "data": detail
    }

@router.patch("/{mistake_id}/resolve")
@router.put("/{mistake_id}/resolve")
async def resolve_mistake(
    mistake_id: str,
    payload: Optional[Dict[str, Any]] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    resolved_val = payload.get("resolved", True) if payload else True
    res = await mistake_service.resolve_mistake(user_id, mistake_id, resolved=resolved_val)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mistake record not found or access denied."
        )
    return {
        "success": True,
        "message": "Mistake marked as resolved" if resolved_val else "Mistake marked as unresolved"
    }

@router.get("/{mistake_id}/remediation")
async def get_remediation(mistake_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    remediation = await mistake_service.get_remediation(user_id, mistake_id)
    if not remediation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mistake record not found or access denied."
        )
    return {
        "success": True,
        "data": remediation
    }
