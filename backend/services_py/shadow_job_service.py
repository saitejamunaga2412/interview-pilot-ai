"""
InterviewPilot AI - Durable Shadow Evaluation Job Queue & Worker Service (Stage 8.5.3)

Architecture:
- MongoDB-backed durable job queue in collection `shadow_evaluation_jobs`.
- Concurrency-safe: Unique index on `simulationId` prevents duplicate jobs across concurrent requests.
- Atomic worker claiming: `find_one_and_update` with status transitions (`queued` -> `running`).
- Stale job recovery: Recovers jobs held by crashed workers after heartbeat timeout.
- Bounded retries: Limits attempts to `maxAttempts` (default 3) to prevent poison pill loops.
- Full Observability: Real-time aggregated metrics for queue depth, latencies, tokens, and score deltas.
- Privacy & Redaction: Strips API keys, auth tokens, and never stores full candidate answers in ordinary logs.
- Strict score invariance: Never mutates authoritative candidate scores.
"""
import os
import re
import time
import uuid
import hashlib
import asyncio
import logging
import pymongo
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple

from core.config import settings
from core.database import get_database, to_object_id, serialize_doc

logger = logging.getLogger("uvicorn.error")

RUBRIC_VERSION = "8.5.0"
PROMPT_VERSION = "2026.04.1"


def calculate_p95(values: List[float]) -> float:
    """Calculates 95th percentile with linear interpolation."""
    if not values:
        return 0.0
    s = sorted(values)
    k = (len(s) - 1) * 0.95
    f = int(k)
    c = min(f + 1, len(s) - 1)
    d = k - f
    return round(s[f] + d * (s[c] - s[f]), 2)


class ShadowJobService:
    def __init__(self):
        self._worker_task: Optional[asyncio.Task] = None
        self._stop_event = asyncio.Event()

    async def ensure_indexes(self) -> None:
        """Ensures uniqueness and performance indexes exist on shadow_evaluation_jobs."""
        db = get_database()
        db_name = getattr(db, "name", "unknown")
        if db_name == "interview_ai":
            return
        try:
            await db["shadow_evaluation_jobs"].create_index(
                "simulationId",
                unique=True,
                name="uniq_shadow_jobs_sim_id"
            )
            await db["shadow_evaluation_jobs"].create_index(
                [("status", 1), ("createdAt", 1)],
                name="idx_shadow_jobs_status_created"
            )
            await db["shadow_evaluation_jobs"].create_index(
                [("status", 1), ("lockedAt", 1)],
                name="idx_shadow_jobs_status_locked"
            )
            await db["shadow_evaluation_jobs"].create_index(
                [("userId", 1), ("createdAt", -1)],
                name="idx_shadow_jobs_user_created"
            )
            await db["shadow_evaluation_jobs"].create_index(
                "leaseToken",
                name="idx_shadow_jobs_lease_token"
            )
        except Exception as ex:
            logger.debug(f"[ShadowJobService] Index creation notice: {ex}")

    async def enqueue_job(
        self,
        simulation_id: str,
        user_id: str,
        payload: Dict[str, Any],
        model_id: Optional[str] = None,
        evaluation_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Durable atomic enqueue: Creates a new shadow evaluation job or reuses existing one.
        Concurrency safe: Uses unique index on `simulationId` to prevent race conditions.
        Distinguishes evaluation types: 'genuine_pilot_candidate', 'synthetic_benchmark', 'automated_test'.
        """
        db = get_database()
        existing = await db["shadow_evaluation_jobs"].find_one({"simulationId": simulation_id})
        if existing:
            return serialize_doc(existing)

        now = datetime.utcnow()
        max_retries = getattr(settings, "LLM_JUDGE_MAX_RETRIES", 3)
        target_model = model_id or getattr(settings, "GEMINI_JUDGE_MODEL", "gemini-flash-lite-latest")

        # Determine evaluation category explicitly to maintain audit integrity
        if evaluation_type:
            cat = evaluation_type
        elif user_id.startswith(("test_", "load_user_", "mock_", "temp_")) or payload.get("is_test"):
            cat = "automated_test"
        elif user_id.startswith("benchmark_") or payload.get("is_benchmark"):
            cat = "synthetic_benchmark"
        else:
            cat = "genuine_pilot_candidate"

        job_doc = {
            "jobId": f"job_{simulation_id}",
            "simulationId": simulation_id,
            "userId": user_id,
            "status": "queued",
            "modelId": target_model,
            "rubricVersion": RUBRIC_VERSION,
            "promptVersion": PROMPT_VERSION,
            "evaluationType": cat,
            "attempts": 0,
            "maxAttempts": max_retries,
            "payload": payload,
            "result": None,
            "pilotRecord": None,
            "lastError": None,
            "workerId": None,
            "leaseToken": None,
            "lockedAt": None,
            "createdAt": now,
            "startedAt": None,
            "completedAt": None,
            "queueWaitMs": None,
            "executionDurationMs": None
        }

        try:
            await db["shadow_evaluation_jobs"].insert_one(job_doc)
            return serialize_doc(job_doc)
        except pymongo.errors.DuplicateKeyError:
            # Atomic deduplication: Another concurrent request inserted first
            existing = await db["shadow_evaluation_jobs"].find_one({"simulationId": simulation_id})
            return serialize_doc(existing)

    async def claim_job(
        self,
        worker_id: str,
        stale_timeout_sec: Optional[float] = None,
        simulation_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Atomically claims next eligible job from `shadow_evaluation_jobs`.
        Uses find_one_and_update with unique leaseToken to guarantee strict single-worker ownership.
        Also re-claims recoverable stale running jobs whose lock expired.
        Optionally scopes to a specific simulationId for target worker tests.
        """
        db = get_database()
        timeout = stale_timeout_sec if stale_timeout_sec is not None else getattr(settings, "LLM_JUDGE_STALE_TIMEOUT_SEC", 60.0)
        stale_threshold = datetime.utcnow() - timedelta(seconds=timeout)
        max_retries = getattr(settings, "LLM_JUDGE_MAX_RETRIES", 3)

        base_query: Dict[str, Any] = {
            "$or": [
                {"status": "queued"},
                {
                    "status": "running",
                    "lockedAt": {"$lt": stale_threshold},
                    "attempts": {"$lt": max_retries}
                }
            ]
        }
        if simulation_id:
            query = {
                "$and": [
                    {"simulationId": simulation_id},
                    base_query
                ]
            }
        else:
            query = base_query

        now = datetime.utcnow()
        # Unique lease token to prevent delayed worker from overwriting newer evaluation
        lease_token = f"lease_{worker_id}_{int(time.time() * 1000)}_{os.urandom(4).hex()}"
        update = {
            "$set": {
                "status": "running",
                "workerId": worker_id,
                "leaseToken": lease_token,
                "lockedAt": now,
                "startedAt": now
            },
            "$inc": {"attempts": 1}
        }

        job = await db["shadow_evaluation_jobs"].find_one_and_update(
            query,
            update,
            sort=[("createdAt", 1)],
            return_document=pymongo.ReturnDocument.AFTER
        )
        if job:
            return serialize_doc(job)
        return None

    async def renew_lease(self, job_id: Any, lease_token: str) -> bool:
        """
        Extends the lock duration for an actively executing worker.
        Guarantees that a long-running, active evaluation does not get reclaimed prematurely.
        """
        db = get_database()
        oid = to_object_id(job_id)
        res = await db["shadow_evaluation_jobs"].update_one(
            {
                "_id": oid if oid else job_id,
                "status": "running",
                "leaseToken": lease_token
            },
            {
                "$set": {
                    "lockedAt": datetime.utcnow()
                }
            }
        )
        return res.matched_count > 0

    async def recover_stale_jobs(self, stale_timeout_sec: Optional[float] = None) -> int:
        """
        Recovers jobs stuck in 'running' state past stale_timeout_sec due to worker crash.
        Jobs with attempts >= maxAttempts are permanently failed to prevent poison-job loops.
        Jobs with attempts < maxAttempts are safely re-queued and their lease is cleared.
        """
        db = get_database()
        timeout = stale_timeout_sec if stale_timeout_sec is not None else getattr(settings, "LLM_JUDGE_STALE_TIMEOUT_SEC", 60.0)
        stale_cutoff = datetime.utcnow() - timedelta(seconds=timeout)
        max_retries = getattr(settings, "LLM_JUDGE_MAX_RETRIES", 3)

        # 1. Permanently fail jobs exceeding maxAttempts
        fail_res = await db["shadow_evaluation_jobs"].update_many(
            {
                "status": "running",
                "lockedAt": {"$lt": stale_cutoff},
                "attempts": {"$gte": max_retries}
            },
            {
                "$set": {
                    "status": "failed",
                    "leaseToken": None,
                    "completedAt": datetime.utcnow(),
                    "lastError": "Job failed: Exceeded maximum retry attempts after worker stall/crash."
                }
            }
        )

        # 2. Reset recoverable running jobs back to 'queued' and clear lease token
        reset_res = await db["shadow_evaluation_jobs"].update_many(
            {
                "status": "running",
                "lockedAt": {"$lt": stale_cutoff},
                "attempts": {"$lt": max_retries}
            },
            {
                "$set": {
                    "status": "queued",
                    "workerId": None,
                    "leaseToken": None,
                    "lockedAt": None
                }
            }
        )

        recovered = fail_res.modified_count + reset_res.modified_count
        if recovered > 0:
            logger.info(f"[ShadowJobService] Recovered {recovered} stale jobs ({reset_res.modified_count} re-queued, {fail_res.modified_count} failed).")
        return recovered

    async def process_job(self, job: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Executes evaluation for a claimed job and persists result to both
        `shadow_evaluation_jobs` and `placementsimulations`.
        Enforces lease-token verification: a delayed/stale worker whose lease was superseded
        is strictly prevented from overwriting a newer worker's result.
        Authoritative candidate scores are NEVER mutated.
        """
        db = get_database()
        job_id = job.get("jobId") or str(job.get("_id"))
        simulation_id = job.get("simulationId")
        user_id = job.get("userId")
        lease_token = job.get("leaseToken")
        payload = job.get("payload", {})
        eval_type = job.get("evaluationType", "genuine_pilot_candidate")

        started_at = datetime.utcnow()
        created_at = job.get("createdAt")
        if isinstance(created_at, str):
            try:
                created_at = datetime.fromisoformat(created_at)
            except Exception:
                created_at = started_at
        queue_wait_ms = round((started_at - (created_at or started_at)).total_seconds() * 1000, 2)

        from services_py.assessment_service import SimulationService, sanitize_error_message

        try:
            shadow_payload = await SimulationService._execute_shadow_evaluation(
                tech_ans=payload.get("tech_ans", ""),
                tech_followup=payload.get("tech_followup", ""),
                behav_ans=payload.get("behav_ans", ""),
                resume_ans=payload.get("resume_ans", ""),
                aptitude_score=payload.get("aptitude_score", 0),
                coding_score=payload.get("coding_score"),
                coding_is_unavailable=payload.get("coding_is_unavailable", False),
                authoritative_overall_score=payload.get("authoritative_overall_score", 0),
                active_guarded=payload.get("active_guarded", False)
            )
            final_status = shadow_payload.get("evaluation_status", "success")
            if final_status not in ("success", "fallback", "prefilter", "failed"):
                final_status = "success"
        except Exception as ex:
            err_msg = sanitize_error_message(str(ex))
            logger.error(f"[ShadowJobService] Job {job_id} unhandled exception: {err_msg}")
            shadow_payload = {
                "modelId": job.get("modelId", "gemini-flash-lite-latest"),
                "rubricVersion": job.get("rubricVersion", RUBRIC_VERSION),
                "promptVersion": job.get("promptVersion", PROMPT_VERSION),
                "evaluation_status": "failed",
                "latency_ms": 0.0,
                "token_usage": {"promptTokens": 0, "completionTokens": 0, "totalTokens": 0},
                "totalTokens": 0,
                "totalCostUsd": 0.0,
                "compositeShadowScore": payload.get("authoritative_overall_score", 0),
                "authoritativeScorePreserved": payload.get("authoritative_overall_score", 0),
                "scoreDelta": 0.0,
                "needsHumanReview": True,
                "activeModeGuarded": payload.get("active_guarded", False),
                "error": err_msg,
                "rounds": {},
                "technical": None,
                "behavioral": None,
                "resume": None
            }
            final_status = "failed"

        completed_at = datetime.utcnow()
        exec_duration_ms = round((completed_at - started_at).total_seconds() * 1000, 2)

        # Build structured pseudonymous pilot record for auditable calibration
        cand_hash = hashlib.sha256(str(user_id).encode()).hexdigest()[:12]
        pilot_record = {
            "candidateRef": f"cand_{cand_hash}",
            "simulationRef": simulation_id,
            "modelId": shadow_payload.get("modelId") or job.get("modelId", "gemini-flash-lite-latest"),
            "rubricVersion": shadow_payload.get("rubricVersion") or job.get("rubricVersion", RUBRIC_VERSION),
            "promptVersion": shadow_payload.get("promptVersion") or job.get("promptVersion", PROMPT_VERSION),
            "authoritativeHeuristicScore": payload.get("authoritative_overall_score", 0),
            "shadowLLMScore": shadow_payload.get("compositeShadowScore", payload.get("authoritative_overall_score", 0)),
            "scoreDelta": shadow_payload.get("scoreDelta", 0.0),
            "roundComparisons": shadow_payload.get("rounds", {}),
            "evaluationConfidence": shadow_payload.get("technical", {}).get("evaluation_confidence") if isinstance(shadow_payload.get("technical"), dict) else 0.9,
            "needsHumanReview": shadow_payload.get("needsHumanReview", False),
            "technicalCorrectness": shadow_payload.get("technical", {}).get("technical_correctness") if isinstance(shadow_payload.get("technical"), dict) else "unverified",
            "tokenUsage": shadow_payload.get("token_usage", {"promptTokens": 0, "completionTokens": 0, "totalTokens": 0}),
            "estimatedCostUsd": shadow_payload.get("totalCostUsd", 0.0),
            "queueWaitMs": queue_wait_ms,
            "evaluationLatencyMs": exec_duration_ms,
            "evaluationStatus": final_status,
            "attempts": job.get("attempts", 1),
            "evaluationType": eval_type
        }

        # 1. Update shadow_evaluation_jobs atomically validating leaseToken
        oid = to_object_id(job.get("_id"))
        clean_error = sanitize_error_message(shadow_payload.get("error", "")) or None
        
        # Ownership check: If leaseToken exists, enforce it and status='running'
        match_query: Dict[str, Any] = {"_id": oid} if oid else {"simulationId": simulation_id}
        if lease_token:
            match_query["leaseToken"] = lease_token
            match_query["status"] = "running"

        update_res = await db["shadow_evaluation_jobs"].update_one(
            match_query,
            {
                "$set": {
                    "status": final_status,
                    "result": shadow_payload,
                    "pilotRecord": pilot_record,
                    "completedAt": completed_at,
                    "queueWaitMs": queue_wait_ms,
                    "executionDurationMs": exec_duration_ms,
                    "lastError": clean_error
                }
            }
        )

        # Stale/Delayed Worker Rejection: If the lease token was superseded, abort without corrupting DB
        if lease_token and update_res.matched_count == 0:
            logger.warning(
                f"[ShadowJobService] Job {job_id} lease {lease_token} is no longer valid (expired, reclaimed or superseded). "
                f"Aborting persistence to protect valid worker results."
            )
            return None

        # 2. Update placementsimulations document without touching authoritative fields
        sim_oid = to_object_id(simulation_id)
        if sim_oid:
            await db["placementsimulations"].update_one(
                {"_id": sim_oid, "userId": user_id},
                {
                    "$set": {
                        "shadowLLMJudge": shadow_payload,
                        "report.shadowLLMJudge": shadow_payload
                    }
                }
            )

        updated_job = await db["shadow_evaluation_jobs"].find_one({"_id": oid} if oid else {"simulationId": simulation_id})
        return serialize_doc(updated_job)


    async def process_next_job(self, worker_id: str = "default_worker") -> Optional[Dict[str, Any]]:
        """Claims and processes a single job. Useful for tests and worker loops."""
        job = await self.claim_job(worker_id)
        if not job:
            return None
        return await self.process_job(job)

    def is_worker_running(self) -> bool:
        """Returns True if the background worker asyncio task is actively running."""
        return self._worker_task is not None and not self._worker_task.done()

    async def start_worker(self, worker_id: Optional[str] = None) -> None:
        """Starts background worker loop in an asyncio task."""
        if self._worker_task and not self._worker_task.done():
            return
        self._stop_event.clear()
        wid = worker_id or f"worker_{os.getpid()}_{int(time.time())}"
        self._worker_task = asyncio.create_task(self._worker_loop(wid))
        logger.info(f"[ShadowJobService] Background worker {wid} started.")

    async def stop_worker(self) -> None:
        """Stops background worker loop gracefully."""
        self._stop_event.set()
        if self._worker_task:
            try:
                await asyncio.wait_for(self._worker_task, timeout=5.0)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._worker_task.cancel()
            self._worker_task = None
        logger.info("[ShadowJobService] Background worker stopped.")

    async def _worker_loop(self, worker_id: str) -> None:
        """Continuous polling and execution loop."""
        poll_interval = getattr(settings, "LLM_JUDGE_WORKER_POLL_INTERVAL_SEC", 2.0)
        while not self._stop_event.is_set():
            try:
                # 1. Recover any stale jobs
                await self.recover_stale_jobs()

                # 2. Process available jobs
                processed = False
                while not self._stop_event.is_set():
                    job = await self.claim_job(worker_id)
                    if not job:
                        break
                    processed = True
                    await self.process_job(job)

                if not processed:
                    try:
                        await asyncio.wait_for(self._stop_event.wait(), timeout=poll_interval)
                    except asyncio.TimeoutError:
                        pass
            except Exception as ex:
                logger.warning(f"[ShadowJobService] Worker loop notice: {ex}")
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=poll_interval)
                except asyncio.TimeoutError:
                    pass

    async def get_job_status(self, simulation_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves job status with strict user ownership verification (tenant isolation).
        Returns None if job does not exist or userId does not match.
        """
        db = get_database()
        job = await db["shadow_evaluation_jobs"].find_one({"simulationId": simulation_id, "userId": user_id})
        if not job:
            return None
        serialized = serialize_doc(job)
        # Omit raw prompt payload from status query to maintain privacy
        if "payload" in serialized:
            del serialized["payload"]
        return serialized

    async def get_observability_metrics(
        self,
        hours: Optional[float] = None,
        evaluation_type: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Computes real-time aggregated operational metrics across shadow evaluation jobs.
        Guarantees zero leakage of candidate answers or credentials.
        Maintains distinct counters for genuine candidate pilot evaluations, synthetic benchmarks, and automated tests.
        """
        db = get_database()
        query: Dict[str, Any] = {}
        if hours is not None and hours > 0:
            cutoff = datetime.utcnow() - timedelta(hours=hours)
            query["createdAt"] = {"$gte": cutoff}
        if evaluation_type:
            query["evaluationType"] = evaluation_type

        cursor = db["shadow_evaluation_jobs"].find(query)
        jobs = await cursor.to_list(10000)

        total_jobs = len(jobs)
        status_counts = {
            "queued": 0,
            "running": 0,
            "success": 0,
            "fallback": 0,
            "prefilter": 0,
            "failed": 0
        }
        eval_type_counts = {
            "genuine_pilot_candidate": 0,
            "synthetic_benchmark": 0,
            "automated_test": 0
        }
        total_retries = 0
        latencies_ms: List[float] = []
        queue_waits_ms: List[float] = []
        total_tokens = 0
        prompt_tokens = 0
        completion_tokens = 0
        total_cost_usd = 0.0

        score_deltas: List[float] = []
        positive_deltas = 0
        negative_deltas = 0
        zero_deltas = 0

        distinct_models = set()
        rubric_versions = set()
        prompt_versions = set()

        for j in jobs:
            st = j.get("status", "queued")
            status_counts[st] = status_counts.get(st, 0) + 1

            # Separate evaluation category accounting
            etype = j.get("evaluationType", "genuine_pilot_candidate")
            if etype not in eval_type_counts:
                eval_type_counts[etype] = 0
            eval_type_counts[etype] += 1

            attempts = j.get("attempts", 0)
            if attempts > 1:
                total_retries += (attempts - 1)

            exec_ms = j.get("executionDurationMs")
            if exec_ms is not None:
                latencies_ms.append(float(exec_ms))

            q_wait = j.get("queueWaitMs")
            if q_wait is not None:
                queue_waits_ms.append(float(q_wait))

            if j.get("modelId"):
                distinct_models.add(j["modelId"])
            if j.get("rubricVersion"):
                rubric_versions.add(j["rubricVersion"])
            if j.get("promptVersion"):
                prompt_versions.add(j["promptVersion"])

            res = j.get("result")
            if isinstance(res, dict):
                total_tokens += res.get("totalTokens", 0) or 0
                tok_use = res.get("token_usage", {}) or {}
                prompt_tokens += tok_use.get("promptTokens", 0) or 0
                completion_tokens += tok_use.get("completionTokens", 0) or 0
                total_cost_usd += (res.get("totalCostUsd", 0.0) or 0.0)

                delta = res.get("scoreDelta")
                if delta is not None:
                    d_float = float(delta)
                    score_deltas.append(d_float)
                    if d_float > 0.01:
                        positive_deltas += 1
                    elif d_float < -0.01:
                        negative_deltas += 1
                    else:
                        zero_deltas += 1

        avg_latency = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0
        p95_latency = calculate_p95(latencies_ms)
        avg_queue_wait = round(sum(queue_waits_ms) / len(queue_waits_ms), 2) if queue_waits_ms else 0.0
        p95_queue_wait = calculate_p95(queue_waits_ms)
        avg_delta = round(sum(score_deltas) / len(score_deltas), 2) if score_deltas else 0.0

        from services_py.quota_manager import quota_manager
        quota_metrics = quota_manager.get_metrics()

        return {
            "total_jobs": total_jobs,
            "status_breakdown": status_counts,
            "evaluation_type_counts": eval_type_counts,
            "queued_jobs": status_counts.get("queued", 0),
            "running_jobs": status_counts.get("running", 0),
            "successful_evaluations": status_counts.get("success", 0),
            "fallback_evaluations": status_counts.get("fallback", 0),
            "prefiltered_submissions": status_counts.get("prefilter", 0),
            "failed_evaluations": status_counts.get("failed", 0),
            "total_retries": total_retries,
            "quota_management": quota_metrics,
            "latency": {
                "avg_ms": avg_latency,
                "p95_ms": p95_latency,
                "samples_count": len(latencies_ms)
            },
            "queue_waiting": {
                "avg_ms": avg_queue_wait,
                "p95_ms": p95_queue_wait,
                "samples_count": len(queue_waits_ms)
            },
            "token_consumption": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens
            },
            "estimated_cost_usd": round(total_cost_usd, 6),
            "score_alignment": {
                "avg_score_delta": avg_delta,
                "positive_deltas_count": positive_deltas,
                "negative_deltas_count": negative_deltas,
                "zero_deltas_count": zero_deltas,
                "evaluated_samples": len(score_deltas)
            },
            "versions": {
                "models": sorted(list(distinct_models)),
                "rubric_versions": sorted(list(rubric_versions)),
                "prompt_versions": sorted(list(prompt_versions))
            }
        }

    async def get_pilot_records(
        self,
        evaluation_type: Optional[str] = "genuine_pilot_candidate",
        limit: int = 500
    ) -> List[Dict[str, Any]]:
        """
        Retrieves pseudonymous pilot evaluation records for offline research and calibration.
        Guarantees zero leakage of candidate answers or personal identifying information.
        """
        db = get_database()
        query: Dict[str, Any] = {"status": {"$in": ["success", "fallback"]}}
        if evaluation_type:
            query["evaluationType"] = evaluation_type
        cursor = db["shadow_evaluation_jobs"].find(query, {"pilotRecord": 1, "_id": 0}).sort("completedAt", -1)
        records = await cursor.to_list(limit)
        return [r["pilotRecord"] for r in records if r.get("pilotRecord")]



shadow_job_service = ShadowJobService()
