from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from typing import Dict, Any, Optional
from core.security import get_current_user
from services_py.mistake_service import career_advisor_service

advisor_router = APIRouter(prefix="/api/career-advisor", tags=["Career Advisor"])
intel_router = APIRouter(prefix="/api/career-intelligence", tags=["Career Intelligence"])

@advisor_router.get("")
@advisor_router.get("/dashboard")
async def get_career_advisor(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await career_advisor_service.get_dashboard(user_id)
    return {
        "success": True,
        "data": res
    }

@advisor_router.post("/seed")
async def seed_career_advisor(current_user: Dict[str, Any] = Depends(get_current_user)):
    return JSONResponse(
        status_code=410,
        content={
            "success": False,
            "deprecated": True,
            "message": "POST /api/career-advisor/seed is deprecated. Use POST /api/career-intelligence/assessment/trigger instead.",
            "replacement": "/api/career-intelligence/assessment/trigger",
        },
    )

@advisor_router.post("/roadmap")
async def generate_career_roadmap(
    payload: Optional[Dict[str, Any]] = None,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    body = payload or {}
    target_role = body.get("targetRole") if "targetRole" in body else body.get("target_role")
    timeline_weeks = body["timelineWeeks"] if "timelineWeeks" in body else body.get("timeline_weeks", 4)
    try:
        res = await career_advisor_service.generate_roadmap(
            user_id=current_user["id"],
            target_role=target_role,
            timeline_weeks=timeline_weeks,
        )
        return {
            "success": True,
            "data": res,
        }
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail={"success": False, "message": str(e)},
        )
    except Exception:
        raise HTTPException(
            status_code=500,
            detail={"success": False, "message": "Failed to generate career roadmap."},
        )

@advisor_router.post("/target-role")
async def update_target_role(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    from services_py.profile_service import profile_service
    user_id = current_user["id"]
    target_role = payload.get("targetRole", "Software Engineer")
    await profile_service.update_profile(user_id, {"career": {"targetRole": target_role}})
    return {
        "success": True,
        "message": "Target role updated successfully"
    }

@intel_router.get("/memory")
async def get_career_memory(current_user: Dict[str, Any] = Depends(get_current_user)):
    from core.database import get_database, serialize_doc
    db = get_database()
    user_id = current_user["id"]
    mem = await db["careermemories"].find_one({"userId": user_id})
    return {
        "success": True,
        "data": serialize_doc(mem) or {
            "targetRole": current_user.get("career", {}).get("targetRole", "Software Engineer"),
            "strongTopics": ["Arrays", "Binary Search"],
            "weakTopics": []
        }
    }

@intel_router.post("/sync")
async def sync_career_memory(current_user: Dict[str, Any] = Depends(get_current_user)):
    return JSONResponse(
        status_code=410,
        content={
            "success": False,
            "deprecated": True,
            "message": "POST /api/career-intelligence/sync is deprecated. Use POST /api/career-intelligence/assessment/trigger instead.",
            "replacement": "/api/career-intelligence/assessment/trigger",
        },
    )

@intel_router.post("/assessment/trigger")
async def trigger_career_assessment(payload: Optional[Dict[str, Any]] = None, current_user: Dict[str, Any] = Depends(get_current_user)):
    from datetime import datetime
    from services_py.dashboard_service import intelligence_service
    from core.database import get_database, serialize_doc

    user_id = current_user["id"]
    db = get_database()

    # 1. Compute multi-dimensional placement readiness
    readiness = await intelligence_service.get_readiness_report(user_id)
    daily_plan = await intelligence_service.get_personalized_daily_plan(user_id)
    advisor = await career_advisor_service.get_dashboard(user_id)

    # 2. Persist updated memory in careermemories (profile career.targetRole takes priority)
    from services_py.mistake_service import MistakeService

    profile_role = str(((current_user.get("career") or {}).get("targetRole")) or "").strip()
    user_filter = MistakeService._user_query_filter(user_id)
    existing_mem = await db["careermemories"].find_one({"userId": user_filter})
    resolved_role = profile_role or str((existing_mem or {}).get("targetRole") or "").strip() or "Software Engineer"
    mem_doc = {
        "targetRole": resolved_role,
        "overallReadiness": readiness.get("overallReadiness", 0),
        "readinessStatus": readiness.get("readinessStatus", "NEEDS MORE PRACTICE"),
        "mainBlocker": readiness.get("mainBlocker"),
        "actionRecommendation": readiness.get("actionRecommendation"),
        "lastTriggeredAt": datetime.utcnow(),
    }
    if existing_mem:
        await db["careermemories"].update_one(
            {"_id": existing_mem["_id"]},
            {"$set": mem_doc},
        )
    else:
        await db["careermemories"].insert_one({"userId": str(user_id), **mem_doc})

    return {
        "success": True,
        "message": "Career assessment generated successfully",
        "data": {
            "readiness": readiness,
            "dailyPlan": daily_plan,
            "advisor": advisor
        }
    }
