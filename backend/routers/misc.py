import re
import time
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Dict, Any, Optional
from core.database import get_database, serialize_doc, to_object_id
from core.config import settings
from core.security import get_current_user, get_optional_user, require_admin_user
from services_py.email_service import email_service
from services_py.scheduler import get_scheduler_status

misc_router = APIRouter(tags=["Auxiliary & Health"])

# 1. Health Endpoint (Crucial: never expose keys or secrets)
@misc_router.get("/api/health")
@misc_router.get("/health")
async def get_health():
    db = get_database()
    db_status = "connected"
    try:
        await db.command("ping")
    except Exception:
        db_status = "disconnected"

    email_status = email_service.get_status()
    scheduler_status = get_scheduler_status()
    is_healthy = (db_status == "connected")

    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "timestamp": datetime.utcnow().isoformat(),
        "environment": settings.canonical_env,
        "database": db.name,
        "services": {
            "database": db_status,
            "databaseName": db.name,
            "aiProvider": "gemini_configured" if settings.GEMINI_API_KEY else "unconfigured",
            "geminiModel": settings.GEMINI_MODEL,
            "sandboxExecution": "judge0_configured" if settings.JUDGE0_URL else "unconfigured",
            "emailNotifications": "configured" if email_status["configured"] else "disabled_safe_mode",
            "scheduler": "active" if scheduler_status["active"] else "standby"
        }
    }

# 1b. Test Email Dispatch
@misc_router.post("/api/misc/send-test-email")
async def send_test_email(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_email = current_user.get("email")
    if not user_email:
        return {"success": False, "message": "Authenticated user does not have an email address."}

    import importlib
    import services_py.email_service
    importlib.reload(services_py.email_service)
    from services_py.notification_service import notification_service
    test_key = f"email_test_{current_user.get('id')}_{int(datetime.utcnow().timestamp())}"

    from services_py.email_templates import build_test_verification_email
    frontend_base = settings.get_frontend_url()
    settings_link = f"{frontend_base}/settings"
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

    subject, html_content, text_content = build_test_verification_email(
        user_name=current_user.get("name", "Candidate"),
        recipient_email=user_email,
        timestamp_str=now_str,
        settings_link=settings_link
    )

    await notification_service.record_delivery_attempt(
        dedupe_key=test_key,
        user_id=str(current_user.get("id")),
        recipient=user_email,
        notification_type="test_email",
        subject=subject
    )

    result = services_py.email_service.email_service.send_email(
        to_email=user_email,
        subject=subject,
        html_content=html_content,
        text_content=text_content,
        unsubscribe_url=settings_link,
        is_security=False,
        recipient_name=current_user.get("name")
    )

    await notification_service.record_delivery_result(
        dedupe_key=test_key,
        success=bool(result.get("success")),
        error=result.get("error"),
        mode=result.get("mode"),
        delivery_status=result.get("status")
    )
    return {"success": result.get("success", False), "result": result}

# 2. Exam Patterns
@misc_router.get("/api/exam-patterns")
@misc_router.get("/api/exam-patterns/patterns")
async def get_exam_patterns():
    db = get_database()
    patterns = await db["exampatterns"].find({}).to_list(50)
    return {"success": True, "data": serialize_doc(patterns)}

@misc_router.get("/api/exam-patterns/targets/active")
async def get_active_exam_target(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    from core.database import get_database, serialize_doc, to_object_id
    user_id = optional_user["id"] if optional_user else None
    db = get_database()
    target = None
    if user_id:
        user_oid = to_object_id(user_id)
        user_query = {"$or": [{"user": user_oid}, {"user": str(user_id)}, {"userId": str(user_id)}]} if user_oid else {"$or": [{"user": str(user_id)}, {"userId": str(user_id)}]}
        target = await db["usertargets"].find_one({"$and": [user_query, {"isActive": True}]})

    if target:
        if not target.get("company") and target.get("patternId"):
            pat = await db["exampatterns"].find_one({"patternId": target["patternId"]})
            if pat:
                target["company"] = pat.get("company")
                target["companyName"] = pat.get("company")
                target["exam"] = pat.get("exam")
                target["examName"] = pat.get("exam")
        if not target.get("company") and "tcs" in (target.get("targetName") or "").lower():
            target["company"] = "TCS"
            target["companyName"] = "TCS"
        return {"success": True, "data": serialize_doc(target)}

    return {
        "success": True,
        "data": {
            "targetName": "TCS NQT 2026",
            "patternId": "tcs-nqt-fresher-v1",
            "targetType": "company",
            "company": "TCS",
            "companyName": "TCS",
            "examName": "TCS NQT",
            "targetReadinessScore": 75,
            "examDate": "2026-10-15"
        }
    }

@misc_router.post("/api/exam-patterns/targets")
async def save_exam_target(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    from core.database import get_database, serialize_doc
    from datetime import datetime
    db = get_database()
    user_id = current_user["id"]
    await db["usertargets"].update_many({"userId": user_id}, {"$set": {"isActive": False}})
    doc = {**payload, "userId": user_id, "isActive": True, "createdAt": datetime.utcnow()}
    res = await db["usertargets"].insert_one(doc)
    doc["_id"] = str(res.inserted_id)
    return {"success": True, "data": serialize_doc(doc)}

@misc_router.post("/api/exam-patterns/targets/custom")
async def save_custom_exam_target(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    from core.database import get_database, serialize_doc
    from datetime import datetime
    db = get_database()
    user_id = current_user["id"]
    await db["usertargets"].update_many({"userId": user_id}, {"$set": {"isActive": False}})
    doc = {**payload, "userId": user_id, "isActive": True, "isCustom": True, "createdAt": datetime.utcnow()}
    res = await db["usertargets"].insert_one(doc)
    doc["_id"] = str(res.inserted_id)
    return {"success": True, "data": serialize_doc(doc)}

@misc_router.get("/api/exam-patterns/similar-question/{topic_id}")
async def get_similar_question(topic_id: str, questionId: Optional[str] = None):
    if len(topic_id) > 100:
        raise HTTPException(
            status_code=400,
            detail={"success": False, "message": "Topic query exceeds maximum length of 100 characters."},
        )
    from core.database import get_database, serialize_doc, to_object_id
    db = get_database()
    clean_tid = topic_id.replace("-", " ")
    escaped_tid = re.escape(topic_id)
    escaped_clean_tid = re.escape(clean_tid)
    query: Dict[str, Any] = {
        "$or": [
            {"topic": {"$regex": f"^{escaped_tid}$", "$options": "i"}},
            {"topic": {"$regex": f"^{escaped_clean_tid}$", "$options": "i"}},
            {"topic": {"$regex": escaped_tid, "$options": "i"}},
            {"topicId": topic_id}
        ]
    }
    if questionId:
        q_oid = to_object_id(questionId)
        if q_oid:
            query["_id"] = {"$ne": q_oid}

    q = await db["questions"].find_one(query)
    if not q:
        # Honest fallback: do NOT return the current question or unrelated category questions
        return {"success": True, "data": None, "message": "No additional similar questions available for this topic."}
    return {"success": True, "data": serialize_doc(q)}

# 3. User Actions (Notes & Bookmarks)
@misc_router.get("/api/user-actions/notes")
async def get_user_notes(current_user: Dict[str, Any] = Depends(get_current_user)):
    db = get_database()
    notes = await db["usernotes"].find({"userId": current_user["id"]}).to_list(50)
    return {"success": True, "data": serialize_doc(notes)}

@misc_router.post("/api/user-actions/notes")
async def save_user_note(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    db = get_database()
    note_doc = {
        "userId": current_user["id"],
        "topic": payload.get("topic", "General"),
        "content": payload.get("content", ""),
        "createdAt": datetime.utcnow()
    }
    res = await db["usernotes"].insert_one(note_doc)
    return {"success": True, "data": {"id": str(res.inserted_id)}}

@misc_router.get("/api/user-actions/bookmarks/check")
async def check_bookmark(
    entityId: Optional[str] = Query(None),
    itemId: Optional[str] = Query(None),
    entityType: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    target_id = entityId or itemId
    if not target_id:
        return {"success": True, "bookmarked": False, "data": {"bookmarked": False}}
    db = get_database()
    user_id = current_user["id"]
    existing = await db["bookmarks"].find_one({
        "userId": user_id,
        "$or": [{"itemId": target_id}, {"entityId": target_id}]
    })
    is_bk = bool(existing)
    return {
        "success": True,
        "bookmarked": is_bk,
        "data": {
            "bookmarked": is_bk,
            "entityId": target_id,
            "bookmark": serialize_doc(existing) if existing else None
        }
    }

@misc_router.get("/api/user-actions/bookmarks")
async def get_bookmarks(current_user: Dict[str, Any] = Depends(get_current_user)):
    db = get_database()
    bms = await db["bookmarks"].find({"userId": current_user["id"]}).sort("createdAt", -1).to_list(100)
    return {"success": True, "data": serialize_doc(bms)}

@misc_router.post("/api/user-actions/bookmarks/toggle")
@misc_router.post("/api/user-actions/bookmarks")
async def toggle_bookmark(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    db = get_database()
    user_id = current_user["id"]
    target_id = payload.get("entityId") or payload.get("itemId")
    if not target_id:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail="entityId or itemId is required.")

    entity_type = payload.get("entityType", "General")
    title = payload.get("title", "")
    url = payload.get("url", "")

    existing = await db["bookmarks"].find_one({
        "userId": user_id,
        "$or": [{"itemId": target_id}, {"entityId": target_id}]
    })
    if existing:
        await db["bookmarks"].delete_one({"_id": existing["_id"]})
        return {
            "success": True,
            "bookmarked": False,
            "data": {"bookmarked": False, "entityId": target_id, "action": "removed"}
        }
    else:
        new_doc = {
            "userId": user_id,
            "itemId": target_id,
            "entityId": target_id,
            "entityType": entity_type,
            "title": title,
            "url": url,
            "createdAt": datetime.utcnow()
        }
        res = await db["bookmarks"].insert_one(new_doc)
        new_doc["_id"] = str(res.inserted_id)
        return {
            "success": True,
            "bookmarked": True,
            "data": {"bookmarked": True, "entityId": target_id, "action": "added", "bookmark": serialize_doc(new_doc)}
        }

# 4. Recommendations
@misc_router.get("/api/recommendations")
async def get_recommendations(
    context: Optional[str] = Query(None),
    topic: Optional[str] = Query(None),
    limit: int = Query(6, ge=1, le=20),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    from services_py.recommendation_engine import RecommendationEngine
    user_id = current_user["id"]
    recs = await RecommendationEngine.get_recommendations(
        user_id=user_id,
        context=context,
        topic=topic,
        limit=limit,
    )
    # Backward-compatible summary fields alongside explainable schema
    formatted = [
        {
            **r,
            "reason": r.get("why"),
            "path": r.get("route"),
            "cta": r.get("actionLabel"),
        }
        for r in recs
    ]
    return {
        "success": True,
        "data": formatted
    }

# 5. Knowledge Search
@misc_router.get("/api/knowledge/search")
async def search_knowledge(q: str = Query("DSA")):
    if len(q) > 100:
        raise HTTPException(
            status_code=400,
            detail={"success": False, "message": "Search query exceeds maximum length of 100 characters."},
        )
    db = get_database()
    topics = await db["knowledgetopics"].find({"title": {"$regex": re.escape(q), "$options": "i"}}).limit(10).to_list(10)
    return {"success": True, "data": serialize_doc(topics)}

@misc_router.get("/api/knowledge/topics")
async def get_knowledge_topics():
    db = get_database()
    topics = await db["knowledgetopics"].find({}).limit(50).to_list(50)
    return {"success": True, "data": serialize_doc(topics)}

# 6. Admin
@misc_router.get("/api/admin/health")
async def admin_health(admin_user: Dict[str, Any] = Depends(require_admin_user)):
    return {"success": True, "status": "optimal", "admin": admin_user.get("email")}

