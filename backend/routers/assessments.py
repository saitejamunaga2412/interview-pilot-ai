import logging
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any, List, Optional
from core.security import get_current_user, get_optional_user, require_admin_user, require_reviewer_or_admin
from core.database import get_database, to_object_id
from services_py.assessment_service import assessment_service, simulation_service
from services_py.human_review_service import human_review_service
from services_py.shadow_job_service import shadow_job_service
from services_py.remediation_service import remediation_service

logger = logging.getLogger("uvicorn.error")

assessment_router = APIRouter(tags=["Assessments"])
simulation_router = APIRouter(prefix="/api/simulation", tags=["Placement Simulation"])
remediation_router = APIRouter(prefix="/api/remediation", tags=["Personalized Remediation"])

@assessment_router.get("/dashboard")
async def get_assessment_dashboard(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    data = await assessment_service.get_dashboard(user_id)
    return {
        "success": True,
        "data": data
    }

@assessment_router.get("/all")
async def get_all_assessments():
    data = await assessment_service.get_all()
    return {
        "success": True,
        "data": data
    }

@assessment_router.get("/history")
async def get_assessment_history(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    data = await assessment_service.get_history(user_id)
    return {
        "success": True,
        "data": data
    }

@assessment_router.get("/pattern/{pattern_id}")
async def get_assessment_pattern(pattern_id: str):
    data = await assessment_service.get_pattern(pattern_id)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Exam pattern '{pattern_id}' not found."
        )
    return {
        "success": True,
        "data": data
    }

@assessment_router.post("/start")
async def start_assessment(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await assessment_service.start_assessment(user_id, payload)
    return {
        "success": True,
        "data": res
    }

@assessment_router.get("/attempt/{attempt_id}")
async def get_assessment_attempt(attempt_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await assessment_service.get_attempt(user_id, attempt_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment attempt not found or unauthorized."
        )
    return {
        "success": True,
        "data": res
    }

@assessment_router.post("/attempt/{attempt_id}/autosave")
async def autosave_assessment_attempt(attempt_id: str, payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    answers = payload.get("answers", {})
    review_flags = payload.get("reviewFlags", {})
    success = await assessment_service.autosave_attempt(user_id, attempt_id, answers, review_flags)
    return {
        "success": success
    }

@assessment_router.post("/submit")
async def submit_assessment(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await assessment_service.submit_assessment(user_id, payload)
    return {
        "success": True,
        "data": res
    }

@assessment_router.get("/result/{result_id}")
async def get_result(result_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await assessment_service.get_result(user_id, result_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment result not found or unauthorized."
        )
    return {
        "success": True,
        "data": res
    }

@assessment_router.post("/{attempt_id}/autosave")
async def autosave_attempt_alias(attempt_id: str, payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    return await autosave_assessment_attempt(attempt_id, payload, current_user)

@assessment_router.post("/{attempt_id}/submit")
async def submit_assessment_alias(attempt_id: str, payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    payload_copy = dict(payload)
    if "attemptId" not in payload_copy:
        payload_copy["attemptId"] = attempt_id
    res = await assessment_service.submit_assessment(user_id, payload_copy)
    return {
        "success": True,
        "data": res
    }

@assessment_router.get("/{attempt_id}/result")
async def get_attempt_result_alias(attempt_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await assessment_service.get_result(user_id, attempt_id)
    if not res:
        db = get_database()
        attempt_doc = await db["assessmentattempts"].find_one({"_id": to_object_id(attempt_id), "userId": user_id})
        if attempt_doc and attempt_doc.get("resultId"):
            res = await assessment_service.get_result(user_id, attempt_doc["resultId"])
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment result not found or unauthorized."
        )
    return {
        "success": True,
        "data": res
    }

@assessment_router.get("/{assessment_id}")
async def get_assessment(assessment_id: str, current_user: Optional[Dict[str, Any]] = Depends(get_optional_user)):
    if current_user:
        user_id = current_user["id"]
        attempt = await assessment_service.get_attempt(user_id, assessment_id)
        if attempt:
            return {
                "success": True,
                "data": attempt
            }
    data = await assessment_service.get_assessment(assessment_id)
    return {
        "success": True,
        "data": data
    }

# Simulation routes
@simulation_router.post("/start")
async def start_simulation(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    if payload.get("patternId"):
        res = await simulation_service.start_exam_simulation(user_id, payload.get("patternId"))
    else:
        res = await simulation_service.start_simulation(user_id, payload.get("role", "Software Engineer"))
    return {
        "success": True,
        "data": res
    }

@simulation_router.post("/submit")
async def submit_exam_simulation(payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await simulation_service.submit_exam_simulation(user_id, payload)
    return {
        "success": True,
        "data": res
    }

@simulation_router.get("/history")
async def get_simulation_history(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await simulation_service.get_history(user_id)
    return {
        "success": True,
        "data": res
    }

# ─────────────────────────────────────────────────────────────────────────────
# ADMIN & REVIEWER ROUTES (Declared before parameterized /{sim_id} routes)
# ─────────────────────────────────────────────────────────────────────────────

@simulation_router.get("/admin/shadow-observability")
async def get_shadow_observability_metrics(
    hours: Optional[float] = None,
    evaluation_type: Optional[str] = None,
    admin_user: Dict[str, Any] = Depends(require_admin_user)
):
    """
    Returns aggregated real-time observability telemetry for shadow evaluation jobs.
    Strictly restricted to Administrator accounts.
    Guarantees zero disclosure of candidate answers, personal data or API keys.
    """
    metrics = await shadow_job_service.get_observability_metrics(
        hours=hours,
        evaluation_type=evaluation_type
    )
    return {
        "success": True,
        "data": metrics
    }

@simulation_router.get("/admin/calibration-metrics")
async def get_calibration_metrics(
    admin_user: Dict[str, Any] = Depends(require_admin_user)
):
    """
    Computes statistical calibration metrics comparing Human Ratings, Deterministic Heuristics,
    and LLM Judge evaluations (MAE, Pearson r, Spearman rho, Cohen's Kappa, and False-Positive/Negative rates).
    Strictly restricted to Administrator accounts.
    """
    metrics = await human_review_service.get_calibration_metrics()
    return {
        "success": True,
        "data": metrics
    }

@simulation_router.get("/admin/calibration-dashboard")
async def get_calibration_dashboard(
    admin_user: Dict[str, Any] = Depends(require_admin_user)
):
    """
    Returns full administrative calibration dashboard:
    - Provenance audit (verified production vs unverified staging fixtures)
    - Human review status (assigned, completed, paired, pending)
    - Full agreement statistics (MAE, ICC, Bland-Altman, Weighted Kappa, Confusion Matrix)
    - Phase C Governance Readiness Gates (with explicit INSUFFICIENT DATA badges)
    - Quota, queue backlog, latency, and cost telemetry
    Strictly restricted to Administrator accounts.
    """
    dashboard_data = await human_review_service.get_calibration_dashboard()
    return {
        "success": True,
        "data": dashboard_data
    }

@simulation_router.get("/reviewer/my-reviews")
async def get_my_reviews(
    limit: int = 100,
    reviewer_user: Dict[str, Any] = Depends(require_reviewer_or_admin)
):
    """
    Returns review history submitted by the authenticated reviewer.
    Strictly returns only this reviewer's ratings; never reveals other reviewers' scores or machine scores.
    Restricted to Reviewers and Administrators.
    """
    reviewer_id = reviewer_user["id"]
    reviews = await human_review_service.get_my_reviews(reviewer_id, limit=limit)
    return {
        "success": True,
        "data": reviews
    }

@simulation_router.get("/reviewer/queue")
async def get_reviewer_queue(
    limit: int = 20,
    reviewer_user: Dict[str, Any] = Depends(require_reviewer_or_admin)
):
    """
    Returns blinded candidate submissions awaiting human review.
    Double-Blind Protocol: Strictly redacts all machine scores, heuristic scores,
    shadow LLM scores, score deltas, and candidate personal identifiers.
    Restricted to Reviewers and Administrators.
    """
    reviewer_id = reviewer_user["id"]
    queue = await human_review_service.get_blinded_review_queue(reviewer_id, limit=limit)
    return {
        "success": True,
        "data": queue
    }

@simulation_router.get("/reviewer/{sim_id}")
async def get_reviewer_submission(
    sim_id: str,
    reviewer_user: Dict[str, Any] = Depends(require_reviewer_or_admin)
):
    """
    Returns a single candidate submission in blinded form for independent review.
    Restricted to Reviewers and Administrators.
    """
    reviewer_id = reviewer_user["id"]
    submission = await human_review_service.get_blinded_submission(sim_id, reviewer_id)
    if not submission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Simulation submission not found."
        )
    return {
        "success": True,
        "data": submission
    }

@simulation_router.post("/reviewer/{sim_id}/review")
async def submit_human_review(
    sim_id: str,
    payload: Dict[str, Any],
    reviewer_user: Dict[str, Any] = Depends(require_reviewer_or_admin)
):
    """
    Submits an independent human evaluation for a candidate simulation.
    Restricted to Reviewers and Administrators.
    Enforces multi-rater isolation and prevents duplicate reviews by the same reviewer.
    """
    reviewer_id = reviewer_user["id"]
    reviewer_role = reviewer_user.get("role", "reviewer")
    try:
        review_doc = await human_review_service.submit_human_review(
            reviewer_id=reviewer_id,
            reviewer_role=reviewer_role,
            simulation_id=sim_id,
            review_data=payload
        )
        return {
            "success": True,
            "data": review_doc
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@simulation_router.get("/remediation/my-plan")
async def get_my_remediation_summary(current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Returns candidate's overall remediation roadmap and progress summary.
    """
    user_id = current_user["id"]
    summary = await remediation_service.get_user_remediation_summary(user_id)
    return {
        "success": True,
        "data": summary
    }

# ─────────────────────────────────────────────────────────────────────────────
# CANDIDATE-FACING SIMULATION ROUTES (Parameterized /{sim_id})
# ─────────────────────────────────────────────────────────────────────────────

@simulation_router.get("/{sim_id}")
async def get_simulation(sim_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await simulation_service.get_simulation(user_id, sim_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Simulation not found or unauthorized."
        )
    return {
        "success": True,
        "data": res
    }

@simulation_router.post("/{sim_id}/submit")
async def submit_simulation_round(sim_id: str, payload: Dict[str, Any], current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await simulation_service.submit_round(
        user_id,
        sim_id,
        payload.get("roundType", ""),
        payload.get("data", {})
    )
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Simulation not found or unauthorized."
        )
    return {
        "success": True,
        "data": res
    }

@simulation_router.post("/{sim_id}/complete")
async def complete_simulation(sim_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    user_id = current_user["id"]
    res = await simulation_service.complete_simulation(user_id, sim_id)
    if not res:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Simulation not found or unauthorized."
        )
    return {
        "success": True,
        "data": res
    }

@simulation_router.get("/{sim_id}/shadow-status")
async def get_shadow_evaluation_status(sim_id: str, current_user: Dict[str, Any] = Depends(get_current_user)):
    """
    Returns candidate's own shadow evaluation status.
    Strict tenant isolation: candidate can ONLY query their own simulation.
    """
    user_id = current_user["id"]
    status_doc = await shadow_job_service.get_job_status(sim_id, user_id)
    if not status_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shadow evaluation job not found or unauthorized."
        )
    return {
        "success": True,
        "data": status_doc
    }


@simulation_router.get("/{sim_id}/remediation")
async def get_simulation_remediation_plan(
    sim_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Retrieves personalized, catalog-verified remediation action cards for the given simulation.
    Ensures strict candidate tenant isolation.
    """
    user_id = current_user["id"]
    try:
        plan = await remediation_service.get_remediation_plan(user_id, sim_id)
        return {
            "success": True,
            "data": plan
        }
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(ve)
        )
    except Exception as ex:
        logger.error(f"[RemediationAPI] Failed to get plan: {ex}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate remediation plan."
        )


@simulation_router.post("/{sim_id}/verify-remediation")
async def verify_simulation_remediation_task(
    sim_id: str,
    payload: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Validates candidate practice completion against actual problem/quiz results.
    Resolves linked mistake in mistake ledger and records real verified progress.
    """
    user_id = current_user["id"]
    task_id = payload.get("taskId")
    if not task_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="taskId is required."
        )
    attempt_data = payload.get("attemptData", {})
    try:
        result = await remediation_service.verify_practice_task(
            user_id=user_id,
            sim_id=sim_id,
            task_id=task_id,
            attempt_data=attempt_data
        )
        return {
            "success": True,
            "data": result
        }
    except PermissionError as pe:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(pe)
        )
    except ValueError as ve:
        err_msg = str(ve)
        status_code = status.HTTP_404_NOT_FOUND if "not found" in err_msg.lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(
            status_code=status_code,
            detail=err_msg
        )
    except Exception as ex:
        logger.error(f"[RemediationAPI] Failed to verify task: {ex}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify remediation task."
        )


# ── GLOBAL REMEDIATION ENDPOINTS (STAGE 8.5.7) ─────────────────────────────
@remediation_router.get("/platform-intelligence")
async def get_candidate_platform_intelligence(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Returns full cross-module performance intelligence:
    - Diagnostic findings across 7 pillars
    - Multi-factor ranked Action Cards
    - Single prioritized Next Best Action
    """
    user_id = current_user["id"]
    try:
        data = await remediation_service.get_personalized_recommendations(user_id)
        return {
            "success": True,
            "data": data
        }
    except Exception as ex:
        logger.error(f"[RemediationAPI] Failed to get platform intelligence: {ex}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate platform intelligence."
        )


@remediation_router.post("/verify-task")
async def verify_remediation_task_global(
    payload: Dict[str, Any],
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """
    Global server-side verification endpoint for remediation tasks across any module.
    Enforces authentic submission verification, tenant isolation, replay protection,
    and duplicate reuse prevention.
    """
    user_id = current_user["id"]
    task_id = payload.get("taskId")
    if not task_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="taskId is required."
        )
    attempt_data = payload.get("attemptData") or payload
    sim_id = payload.get("simulationId")
    try:
        result = await remediation_service.verify_practice_task(
            user_id=user_id,
            task_id=task_id,
            attempt_data=attempt_data,
            sim_id=sim_id
        )
        return {
            "success": True,
            "data": result
        }
    except PermissionError as pe:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(pe)
        )
    except ValueError as ve:
        err_msg = str(ve)
        status_code = status.HTTP_404_NOT_FOUND if "not found" in err_msg.lower() else status.HTTP_400_BAD_REQUEST
        raise HTTPException(
            status_code=status_code,
            detail=err_msg
        )
    except Exception as ex:
        logger.error(f"[RemediationAPI] Failed to verify task: {ex}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to verify remediation task."
        )


@remediation_router.get("/summary")
async def get_candidate_remediation_summary(
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Returns candidate remediation progress summary across all plans."""
    user_id = current_user["id"]
    try:
        summary = await remediation_service.get_user_remediation_summary(user_id)
        return {
            "success": True,
            "data": summary
        }
    except Exception as ex:
        logger.error(f"[RemediationAPI] Failed to get summary: {ex}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve remediation summary."
        )
