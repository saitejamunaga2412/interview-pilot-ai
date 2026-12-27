from fastapi import APIRouter, Depends, Query, HTTPException, Request
from typing import Dict, Any, Optional, List
from core.security import get_current_user, get_optional_user
from services_py.coding_service import coding_service

router = APIRouter(prefix="/api/coding", tags=["Coding Arena"])

@router.get("/patterns")
async def get_patterns():
    patterns = await coding_service.get_patterns()
    return {
        "success": True,
        "data": patterns
    }

@router.get("/patterns/{pattern_id}")
async def get_pattern_details(pattern_id: str, optional_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    user_id = optional_user["id"] if optional_user else None
    try:
        details = await coding_service.get_pattern_details(pattern_id, user_id)
        return {
            "success": True,
            "data": details
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/problems")
async def get_problems(company: Optional[str] = None, difficulty: Optional[str] = None, pattern: Optional[str] = None):
    problems = await coding_service.get_problems(company, difficulty, pattern)
    return {
        "success": True,
        "data": problems
    }

@router.get("/problems/{problem_id}")
async def get_problem_details(problem_id: str):
    try:
        problem = await coding_service.get_problem_details(problem_id)
        return {
            "success": True,
            "data": problem
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/execute")
async def execute_code(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    try:
        res = await coding_service.execute_code(user_id, payload)
        return {
            "success": True,
            "data": res
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/submissions")
async def get_user_submissions(problemId: Optional[str] = None, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    from core.database import get_database, serialize_doc
    db = get_database()
    query: Dict[str, Any] = {"userId": user_id}
    if problemId:
        query["problemId"] = problemId
    subs = await db["submissions"].find(query).sort("createdAt", -1).limit(50).to_list(50)
    return {
        "success": True,
        "data": {
            "submissions": serialize_doc(subs)
        }
    }

@router.post("/hint")
async def get_hint(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    hint_level = payload["hintLevel"] if "hintLevel" in payload else payload.get("hint_level", 1)
    try:
        res = await coding_service.generate_hint(
            user_id=user_id,
            problem_id=payload.get("problemId"),
            slug=payload.get("slug"),
            hint_level=hint_level,
            code=payload.get("code", ""),
            language=payload.get("language", "python"),
        )
        return {
            "success": True,
            "data": res,
        }
    except ValueError as e:
        msg = str(e)
        status_code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(
            status_code=status_code,
            detail={"success": False, "message": msg},
        )

@router.post("/submit")
@router.post("/submissions")
async def submit_code(
    payload: Dict[str, Any],
    request: Request,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    user_id = current_user["id"]
    payload_copy = dict(payload)

    if "status" in payload_copy:
        raise HTTPException(
            status_code=400,
            detail="Client-supplied 'status' is forbidden; submissions are evaluated authoritatively on the server.",
        )

    header_idempotency = request.headers.get("x-idempotency-key")
    if header_idempotency and "idempotencyKey" not in payload_copy:
        payload_copy["idempotencyKey"] = header_idempotency.strip()

    try:
        res = await coding_service.submit_code(user_id, payload_copy)
        return {
            "success": True,
            "data": res
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
