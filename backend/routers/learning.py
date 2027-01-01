from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import Dict, Any, Optional, List
from core.security import get_current_user, get_optional_user
from services_py.learning_service import learning_service
from services_py.ai_teacher import AITeacherService

router = APIRouter(prefix="/api/learning", tags=["Learning"])

@router.get("/dashboard")
async def get_dashboard(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    data = await learning_service.get_dashboard_data(user_id)
    return {
        "success": True,
        "message": "Learning dashboard loaded successfully",
        "data": data
    }

@router.get("/topics")
async def get_all_topics(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    user_id = optional_user["id"] if optional_user else None
    data = await learning_service.get_dashboard_data(user_id)
    return {
        "success": True,
        "message": "Topics loaded successfully",
        "data": data.get("topics", []) or data.get("modules", [])
    }

@router.get("/domains")
async def get_learning_domains(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    user_id = optional_user["id"] if optional_user else None
    data = await learning_service.get_domains_overview(user_id)
    return {
        "success": True,
        "message": "Full learning domains retrieved successfully",
        "data": data
    }

@router.post("/enroll")
async def enroll_in_course(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    course_id = payload.get("courseId") if isinstance(payload, dict) else None
    if not isinstance(course_id, str) or not course_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "courseId is required."}
        )
    try:
        res = await learning_service.enroll_course(current_user["id"], course_id.strip())
        return {
            "success": True,
            "message": f"Enrolled in {res['title']}",
            "data": res
        }
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(ve)}
        )

@router.post("/sql/execute")
async def execute_sql_playground(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    query = payload.get("query") if isinstance(payload, dict) else None
    mode = payload.get("mode", "readonly") if isinstance(payload, dict) else "readonly"
    topic_id = payload.get("topicId") if isinstance(payload, dict) else None
    if not isinstance(query, str) or not query.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "SQL query must be a non-empty string."}
        )
    if mode not in ("readonly", "dml"):
        mode = "readonly"
    if topic_id is not None and not isinstance(topic_id, str):
        topic_id = None
    try:
        res = await learning_service.run_sql_playground(query, mode=mode, topic_id=topic_id)
        return {
            "success": True,
            "message": "SQL executed in isolated in-memory SQLite sandbox",
            "data": res
        }
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": str(ve)}
        )

@router.get("/paths")
async def get_learning_paths(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    user_id = optional_user["id"] if optional_user else None
    data = await learning_service.get_paths_overview(user_id)
    return {
        "success": True,
        "message": "Learning paths retrieved successfully",
        "data": data
    }

@router.get("/paths/{path_id}")
async def get_learning_path_detail(path_id: str, optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    user_id = optional_user["id"] if optional_user else None
    data = await learning_service.get_path_details(user_id, path_id)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": "Learning path not found"}
        )
    return {
        "success": True,
        "message": "Learning path retrieved successfully",
        "data": data
    }

@router.get("/topic/{topic_id}")
async def get_topic_details(topic_id: str, forceRegenerate: Optional[str] = None, optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    user_id = optional_user["id"] if optional_user else None
    data = await learning_service.get_topic_details(user_id, topic_id, forceRegenerate == "true")
    return {
        "success": True,
        "message": "Topic details retrieved successfully",
        "data": data
    }

@router.post("/ai-teacher/ask")
@router.post("/teacher/chat")
async def chat_with_teacher(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Request body must be a valid JSON object."}
        )

    # 1. Validate currentMessage (Required, string, trimmed 1..4000 chars)
    if "currentMessage" not in payload or payload.get("currentMessage") is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "currentMessage is required."}
        )
    raw_message = payload.get("currentMessage")
    if not isinstance(raw_message, str):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "currentMessage must be a string."}
        )
    current_message = raw_message.strip()
    if not current_message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "currentMessage cannot be empty."}
        )
    if len(current_message) > 4000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "currentMessage exceeds maximum allowed length of 4000 characters."}
        )

    # 2. Assistant type resolution & safe authorization boundary
    raw_assistant_type = payload.get("assistantType")
    assistant_type = None
    if raw_assistant_type and isinstance(raw_assistant_type, str):
        normalized_type = raw_assistant_type.strip().lower()
        if normalized_type in ["placement_assistant", "learning_tutor"]:
            assistant_type = normalized_type

    # 3. Validate topicId (Optional, string, max 120 chars, traversal safe)
    raw_topic_id = payload.get("topicId")
    topic_id = None
    if raw_topic_id is not None:
        if not isinstance(raw_topic_id, str):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "topicId must be a string."}
            )
        clean_topic_id = raw_topic_id.strip()
        if len(clean_topic_id) > 120:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "topicId exceeds maximum allowed length of 120 characters."}
            )
        if any(seq in clean_topic_id for seq in ["../", "..\\", "\0"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Invalid topicId format."}
            )
        if clean_topic_id:
            topic_id = clean_topic_id

    if not assistant_type:
        # Backward compatibility default:
        # If topicId is present, default to learning_tutor; otherwise placement_assistant
        assistant_type = "learning_tutor" if (topic_id and str(topic_id).strip()) else "placement_assistant"

    # 4. Validate step (Optional, string, max 50 chars)
    raw_step = payload.get("step", "general")
    if raw_step is not None and not isinstance(raw_step, str):
        step = "general"
    else:
        step = (raw_step or "general").strip().lower()
        if len(step) > 50:
            step = "general"

    # 5. Validate history (Optional list, max 100 items, bounded for safety)
    raw_history = payload.get("history", [])
    if raw_history is None:
        history = []
    elif not isinstance(raw_history, list):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "history must be a list."}
        )
    elif len(raw_history) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "history array exceeds maximum allowed size of 100 items."}
        )
    else:
        history = raw_history[-50:]

    # 6. Validate contextMeta (Optional dict)
    raw_context_meta = payload.get("contextMeta", {})
    if raw_context_meta is None:
        context_meta = {}
    elif not isinstance(raw_context_meta, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "contextMeta must be an object."}
        )
    else:
        context_meta = raw_context_meta

    # 7. Authorized user context ONLY (never trust client-supplied userId or metrics)
    clean_meta: Dict[str, Any] = {
        "assistantType": assistant_type,
        "userId": current_user["id"],
    }
    user_name = "Student"
    if current_user.get("name"):
        user_name = current_user["name"].split()[0]
    clean_meta["userName"] = user_name

    # Safe navigational hints from frontend
    if isinstance(context_meta, dict):
        if context_meta.get("activePage"):
            clean_meta["activePage"] = str(context_meta.get("activePage"))[:120]
        if context_meta.get("mode"):
            clean_meta["mode"] = str(context_meta.get("mode"))[:50]
        if isinstance(context_meta.get("mistakeContext"), dict):
            raw_mc = context_meta["mistakeContext"]
            clean_meta["mistakeContext"] = {
                "topic": str(raw_mc.get("topic", ""))[:100],
                "question": str(raw_mc.get("question", ""))[:500],
                "explanation": str(raw_mc.get("explanation", ""))[:500],
                "userAnswer": str(raw_mc.get("userAnswer", ""))[:200],
                "correctAnswer": str(raw_mc.get("correctAnswer", ""))[:200]
            }
        if isinstance(context_meta.get("courseContext"), dict):
            raw_cc = context_meta["courseContext"]
            clean_meta["courseContext"] = {
                "domainTitle": str(raw_cc.get("domainTitle", ""))[:100],
                "courseTitle": str(raw_cc.get("courseTitle", ""))[:120],
                "moduleTitle": str(raw_cc.get("moduleTitle", ""))[:120],
                "topicTitle": str(raw_cc.get("topicTitle", ""))[:150],
                "explanationLevel": str(raw_cc.get("explanationLevel", "beginner"))[:30],
                "lessonContentSummary": str(raw_cc.get("lessonContentSummary", ""))[:1500],
                "currentMistake": str(raw_cc.get("currentMistake", ""))[:400],
                "currentExercise": str(raw_cc.get("currentExercise", ""))[:400],
            }

    reply = await AITeacherService.chat(
        topic_id=topic_id,
        history=history,
        current_message=current_message,
        step=step,
        context_meta=clean_meta,
        assistant_type=assistant_type
    )
    return {
        "success": True,
        "message": "AI Teacher generating",
        "data": reply
    }

@router.get("/ai-teacher/ask/{chat_id}")
@router.get("/teacher/chat/{chat_id}")
@router.get("/teacher/status/{chat_id}")
async def get_chat_status(chat_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    status_data = AITeacherService.get_chat_status(chat_id, user_id=current_user["id"])
    if not status_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"success": False, "message": "Chat not found"}
        )
    return {
        "success": True,
        "message": "Chat status retrieved",
        "data": status_data
    }

@router.post("/quiz")
async def evaluate_quiz(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await learning_service.evaluate_quiz(user_id, payload)
    return {
        "success": True,
        "message": "Quiz evaluated successfully",
        "data": res
    }

@router.post("/progress")
async def update_progress(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await learning_service.update_section_progress(user_id, payload)
    return {
        "success": True,
        "message": "Progress updated successfully",
        "data": {"progress": res}
    }

@router.post("/flashcards/review")
async def review_flashcard(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    flashcard_id = payload.get("flashcardId")
    quality = payload.get("quality", "good")
    res = await learning_service.review_flashcard(user_id, flashcard_id, quality)
    return {
        "success": True,
        "message": "Flashcard updated",
        "data": res
    }

@router.post("/review")
async def submit_review(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    return {
        "success": True,
        "message": "Review submitted successfully",
        "data": {"item": payload}
    }

@router.post("/seed")
async def seed_graph(optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    return {
        "success": True,
        "message": "Graph seeded successfully",
        "data": {"nodes": []}
    }
