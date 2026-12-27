from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Dict, Any, Optional
from core.security import get_current_user, get_optional_user
from services_py.aptitude_service import aptitude_service

def make_aptitude_router(prefix: str, default_domain: str):
    router = APIRouter(prefix=prefix, tags=[default_domain])

    @router.get("/topics")
    async def get_topics(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
        user_id = optional_user["id"] if optional_user else None
        topics = await aptitude_service.get_topics(default_domain, user_id)
        return {
            "success": True,
            "message": f"{default_domain} topics retrieved successfully",
            "data": topics
        }

    @router.get("/topics/{topic_id}")
    async def get_topic_details(topic_id: str, optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
        user_id = optional_user["id"] if optional_user else None
        details = await aptitude_service.get_topic_details(topic_id, user_id)
        prog = await aptitude_service.get_topic_progress(user_id, topic_id, default_domain)
        return {
            "success": True,
            "message": "Topic details retrieved successfully",
            "data": {
                "topic": details,
                "progress": prog
            }
        }

    @router.get("/practice/{topic_id}")
    @router.get("/topics/{topic_id}/practice")
    async def get_practice_questions(
        topic_id: str,
        difficulty: str = "Easy",
        limit: int = 10,
        mode: str = "practice",
        sourceType: Optional[str] = None,
        examName: Optional[str] = None,
        companyName: Optional[str] = None,
        allowAiFallback: Optional[bool] = False,
        questionId: Optional[str] = Query(None, alias="questionId"),
        question_id: Optional[str] = Query(None, alias="question_id"),
        optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)
    ):
        target_qid = questionId or question_id
        options = {
            "difficulty": difficulty,
            "limit": limit,
            "mode": mode,
            "sourceType": sourceType,
            "examName": examName,
            "companyName": companyName,
            "allowAiFallback": allowAiFallback,
            "domain": default_domain,
            "questionId": target_qid
        }
        try:
            questions = await aptitude_service.get_practice_questions(
                topic_id,
                options
            )
        except ValueError as e:
            raise HTTPException(status_code=404, detail=str(e))

        source_dist = {
            "previous_year": 0,
            "official_sample": 0,
            "company_style": 0,
            "exam_style": 0,
            "curated": 0,
            "ai_generated": 0
        }
        for q in questions:
            src = q.get("questionSource") or (q.get("provenance") or {}).get("sourceType") or "curated"
            if src in source_dist:
                source_dist[src] += 1
            else:
                source_dist["curated"] += 1

        is_insufficient = bool(sourceType == "previous_year" and len(questions) < limit)

        # Detect if questions returned have an adapted difficulty from service or distribution
        applied_diff = options.get("appliedDifficulty")
        if not applied_diff:
            applied_diff = difficulty
            if questions and difficulty and difficulty.lower() != "all":
                diff_counts = {}
                for q in questions:
                    d = q.get("difficulty")
                    if d:
                        diff_counts[d] = diff_counts.get(d, 0) + 1
                if diff_counts:
                    majority_diff = max(diff_counts.items(), key=lambda x: x[1])[0]
                    if (diff_counts.get(difficulty, 0) / len(questions) < 0.3) and majority_diff.lower() != difficulty.lower():
                        applied_diff = majority_diff

        return {
            "success": True,
            "message": "Practice questions retrieved successfully",
            "data": {
                "questions": questions,
                "availableCount": len(questions),
                "requestedCount": limit,
                "sourceDistribution": source_dist,
                "insufficientVerified": is_insufficient,
                "appliedDifficulty": applied_diff
            }
        }

    @router.post("/submit")
    @router.post("/practice/submit")
    async def submit_practice(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
        user_id = current_user["id"]
        res = await aptitude_service.submit_practice(user_id, {**payload, "domain": default_domain})
        return {
            "success": True,
            "message": f"{default_domain} practice submitted and evaluated",
            "data": res
        }

    @router.get("/progress")
    async def get_progress(current_user: Dict[str, Any] = Depends(get_current_user)):
        user_id = current_user["id"]
        summary = await aptitude_service.get_progress_summary(user_id, default_domain)
        return {
            "success": True,
            "message": f"{default_domain} progress summary loaded",
            "data": summary
        }

    @router.post("/complete-learn/{topic_id}")
    @router.post("/topics/{topic_id}/complete-learn")
    async def complete_learn(topic_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
        user_id = current_user["id"]
        res = await aptitude_service.complete_learn(user_id, topic_id, default_domain)
        return {
            "success": True,
            "message": "Learn section marked complete",
            "data": res
        }

    @router.get("/mistakes")
    async def get_aptitude_mistakes(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
        from core.database import get_database, to_object_id, serialize_doc
        if not optional_user or not optional_user.get("id"):
            return {"success": True, "data": []}
        user_id = str(optional_user["id"])
        u_oid = to_object_id(user_id)
        user_filter = {"$in": [user_id, u_oid]} if u_oid else user_id
        db = get_database()
        query = {
            "sourceType": {"$in": [default_domain.lower(), "aptitude", "reasoning"]},
            "userId": user_filter
        }
        mistakes = await db["mistakes"].find(query).limit(50).to_list(50)
        return {"success": True, "data": serialize_doc(mistakes)}

    @router.get("/mistakes/today")
    async def get_todays_mistakes(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
        from core.database import get_database, to_object_id, serialize_doc
        if not optional_user or not optional_user.get("id"):
            return {"success": True, "data": {"queue": [], "dueCount": 0}}
        user_id = str(optional_user["id"])
        u_oid = to_object_id(user_id)
        user_filter = {"$in": [user_id, u_oid]} if u_oid else user_id
        db = get_database()
        query = {
            "sourceType": {"$in": [default_domain.lower(), "aptitude", "reasoning"]},
            "userId": user_filter,
            "resolved": False
        }
        items = await db["mistakes"].find(query).limit(10).to_list(10)
        return {"success": True, "data": {"queue": serialize_doc(items), "dueCount": len(items)}}

    @router.post("/mistakes/{mistake_id}/review")
    async def review_mistake(mistake_id: str, payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
        from datetime import datetime
        from core.database import get_database, to_object_id
        db = get_database()
        user_id = str(current_user["id"])
        is_correct = payload.get("isCorrect", False)
        oid = to_object_id(mistake_id)
        if not oid:
            raise HTTPException(status_code=404, detail="Mistake not found")
        u_oid = to_object_id(user_id)
        user_filter = {"$in": [user_id, u_oid]} if u_oid else user_id
        res = await db["mistakes"].update_one(
            {"_id": oid, "userId": user_filter},
            {"$set": {"resolved": is_correct, "reviewedAt": datetime.utcnow()}}
        )
        if res.matched_count == 0:
            raise HTTPException(status_code=404, detail="Mistake not found or access denied")
        return {"success": True, "message": "Mistake updated"}

    @router.post("/simulation/start")
    async def aptitude_simulation_start(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
        from services_py.assessment_service import simulation_service
        user_id = current_user["id"]
        res = await simulation_service.start_exam_simulation(user_id, payload.get("patternId"))
        return {"success": True, "data": res}

    @router.post("/simulation/submit")
    async def aptitude_simulation_submit(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
        from services_py.assessment_service import simulation_service
        user_id = current_user["id"]
        res = await simulation_service.submit_exam_simulation(user_id, payload)
        return {"success": True, "data": res}

    @router.get("/roadmap")
    async def get_roadmap(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
        return {
            "success": True,
            "data": {
                "phases": [
                    {"phase": 1, "title": "Quantitative Foundations", "topics": ["Number System", "Percentages", "Ratio & Proportion"]},
                    {"phase": 2, "title": "Advanced Arithmetic", "topics": ["Time & Work", "Speed & Distance", "Profit & Loss"]},
                    {"phase": 3, "title": "Logical Reasoning & DI", "topics": ["Syllogisms", "Data Interpretation", "Blood Relations"]}
                ]
            }
        }

    return router

aptitude_router = make_aptitude_router("/api/aptitude", "Aptitude")
reasoning_router = make_aptitude_router("/api/reasoning", "Reasoning")
