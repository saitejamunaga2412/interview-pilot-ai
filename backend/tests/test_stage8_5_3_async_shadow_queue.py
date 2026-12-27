"""
Stage 8.5.3 Test Suite: Durable Async Shadow Evaluation & Observability

Validates:
1. Candidate completion returns immediately without waiting for slow Gemini responses.
2. Official heuristic scores are preserved verbatim.
3. Shadow jobs persist in MongoDB and survive process restarts.
4. Concurrent completion requests for the same simulation create zero duplicate jobs.
5. Concurrent workers atomically claim jobs without duplicate processing.
6. Failed provider calls do not break candidate submissions or corrupt official results.
7. Stale running jobs from crashed workers are recovered safely with bounded retries.
8. Completed shadow evaluations are reused idempotently.
9. Tenant isolation: User A cannot inspect User B's shadow evaluation job.
10. Observability metrics accurately aggregate queue counts, latencies, tokens, and score deltas.
11. 'off', 'shadow', and guarded 'active' modes behave correctly.
"""
import pytest
import asyncio
import time
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from bson import ObjectId

from core.config import settings
from core.database import get_database, to_object_id
from schemas_py.llm_judge_schemas import LLMJudgeEvaluation, DimensionScore
from services_py.assessment_service import SimulationService
from services_py.shadow_job_service import ShadowJobService, calculate_p95


# Representative test simulation fixture
def make_sim_fixture(sim_id: str, user_id: str = "user_cand_async"):
    return {
        "_id": to_object_id(sim_id),
        "userId": user_id,
        "status": "In Progress",
        "rounds": {
            "aptitude": {
                "questions": [
                    {"questionId": "q1", "correctAnswer": "A"},
                    {"questionId": "q2", "correctAnswer": "B"}
                ],
                "answers": {"q1": "A", "q2": "C"}  # 50%
            },
            "coding": {
                "score": 85,
                "status": "Accepted"
            },
            "technical": {
                "answer": "We use Kafka for async messaging and Redis for sub-millisecond caching.",
                "followUpAnswer": "Dead letter queues handle poisons."
            },
            "behavioral": {
                "answer": "During a server outage, I diagnosed the issue and resolved it in 30 minutes."
            },
            "resume": {
                "answer": "Engineered FastAPI services handling 5000 requests per second."
            }
        }
    }


# ═══════════════════════════════════════════════════════════════
# TEST 1: NON-BLOCKING CANDIDATE COMPLETION
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_non_blocking_candidate_completion():
    """In async shadow mode, candidate receives authoritative report immediately (<100ms) without waiting for slow LLM."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_test_perf"
    sim_doc = make_sim_fixture(sim_id, user_id)
    await db["placementsimulations"].insert_one(sim_doc)

    async def slow_mock_eval(*args, **kwargs):
        await asyncio.sleep(1.5)  # Simulate 1.5s external API latency
        return LLMJudgeEvaluation(
            evaluation_status="success",
            round_type="technical",
            overall_score=90,
            performance_level="Level 4",
            technical_correctness="sound",
            dimension_scores=[],
            positive_evidence=["Good async design"],
            missing_evidence=[],
            factual_concerns=[],
            reasoning_summary="Solid",
            evaluation_confidence=0.95,
            needs_human_review=False
        )

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", side_effect=slow_mock_eval):
            t0 = time.time()
            # Request async background execution
            report = await SimulationService.complete_simulation(user_id, sim_id, background_shadow=True)
            elapsed_ms = (time.time() - t0) * 1000

            # Candidate completion must return in under 250ms despite 1.5s LLM latency
            assert elapsed_ms < 250, f"Candidate completion blocked! Took {elapsed_ms}ms"
            assert report is not None
            assert report["overallScore"] > 0
            assert report["shadowLLMJudge"]["status"] == "queued"

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 2: OFFICIAL SCORES ARE PRESERVED VERBATIM
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_official_scores_preserved_verbatim():
    """Authoritative scores remain 100% heuristic after background worker evaluates."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_test_score_preservation"
    sim_doc = make_sim_fixture(sim_id, user_id)
    await db["placementsimulations"].insert_one(sim_doc)

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    mock_llm_eval = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=100,  # Extreme LLM score
        performance_level="Level 4",
        technical_correctness="sound",
        dimension_scores=[],
        positive_evidence=[],
        missing_evidence=[],
        factual_concerns=[],
        reasoning_summary="Perfect",
        evaluation_confidence=0.99,
        needs_human_review=False
    )

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=mock_llm_eval)):
            # 1. Complete with queued shadow job
            report = await SimulationService.complete_simulation(user_id, sim_id, background_shadow=True)
            original_score = report["overallScore"]
            original_scores = dict(report["scores"])
            original_verdict = report["hiringVerdict"]

            # 2. Worker claims and processes job
            job = await shadow_service.claim_job("test_worker_1")
            assert job is not None
            assert job["simulationId"] == sim_id
            await shadow_service.process_job(job)

            # 3. Read back simulation from DB
            updated_sim = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id)})
            assert updated_sim["overallScore"] == original_score
            assert updated_sim["report"]["overallScore"] == original_score
            assert updated_sim["report"]["scores"] == original_scores
            assert updated_sim["report"]["hiringVerdict"] == original_verdict
            assert updated_sim["shadowLLMJudge"]["evaluation_status"] == "success"

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 3: SHADOW JOB SURVIVES PROCESS RESTART
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_shadow_job_survives_process_restart():
    """Queued jobs in MongoDB persist across restarts and are processed by a fresh service instance."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_test_restart"
    sim_doc = make_sim_fixture(sim_id, user_id)
    await db["placementsimulations"].insert_one(sim_doc)

    # 1. First service instance enqueues job
    service_instance_1 = ShadowJobService()
    await service_instance_1.ensure_indexes()

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        await SimulationService.complete_simulation(user_id, sim_id, background_shadow=True)

    # Verify job is persisted in MongoDB
    saved_job = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
    assert saved_job is not None
    assert saved_job["status"] == "queued"

    # 2. Simulate complete process restart (destroy old instance, instantiate brand new service)
    del service_instance_1
    service_instance_2 = ShadowJobService()

    # 3. Fresh instance claims job from MongoDB and processes it
    claimed = await service_instance_2.claim_job("worker_post_restart")
    assert claimed is not None
    assert claimed["simulationId"] == sim_id
    assert claimed["status"] == "running"

    mock_llm_eval = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=85,
        performance_level="Level 3",
        technical_correctness="sound",
        dimension_scores=[],
        positive_evidence=[],
        missing_evidence=[],
        factual_concerns=[],
        reasoning_summary="OK",
        evaluation_confidence=0.90,
        needs_human_review=False
    )
    with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=mock_llm_eval)):
        processed = await service_instance_2.process_job(claimed)
        assert processed["status"] == "success"

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 4: CONCURRENT COMPLETION REQUESTS CREATE ZERO DUPLICATE JOBS
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_concurrent_completions_create_zero_duplicates():
    """10 simultaneous completion requests for the same simulation result in exactly ONE job."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_concurrent_test"
    sim_doc = make_sim_fixture(sim_id, user_id)
    await db["placementsimulations"].insert_one(sim_doc)

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        # Fire 10 concurrent requests
        tasks = [
            SimulationService.complete_simulation(user_id, sim_id, background_shadow=True)
            for _ in range(10)
        ]
        results = await asyncio.gather(*tasks)

        # All 10 returned successfully
        assert len(results) == 10
        for r in results:
            assert r is not None

        # Verify MongoDB has strictly 1 document for this simulationId
        job_count = await db["shadow_evaluation_jobs"].count_documents({"simulationId": sim_id})
        assert job_count == 1, f"Duplicate jobs created! Count: {job_count}"

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 5: CONCURRENT WORKERS ATOMIC CLAIMING
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_concurrent_workers_atomic_claiming():
    """When 5 workers concurrently attempt to claim 1 queued job, exactly ONE succeeds."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_worker_race"

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    # Enqueue a single job
    await shadow_service.enqueue_job(
        simulation_id=sim_id,
        user_id=user_id,
        payload={"authoritative_overall_score": 80}
    )

    # 5 workers race to claim
    worker_tasks = [
        shadow_service.claim_job(f"worker_{i}")
        for i in range(5)
    ]
    claims = await asyncio.gather(*worker_tasks)

    # Filter non-None claims
    successful_claims = [c for c in claims if c is not None]
    assert len(successful_claims) == 1, f"Expected 1 winner, got {len(successful_claims)}"
    assert successful_claims[0]["simulationId"] == sim_id
    assert successful_claims[0]["status"] == "running"

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 6: FAILED PROVIDER CALLS DO NOT AFFECT CANDIDATE RESULT
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_failed_provider_calls_shielded():
    """When LLM provider raises an exception, the job records failure and candidate score is unharmed."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_provider_fail"
    sim_doc = make_sim_fixture(sim_id, user_id)
    await db["placementsimulations"].insert_one(sim_doc)

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        # Enqueue job
        report = await SimulationService.complete_simulation(user_id, sim_id, background_shadow=True)
        assert report["overallScore"] > 0

        # Claim job
        claimed = await shadow_service.claim_job("worker_fail_test")
        assert claimed is not None

        # Provider raises rate limit error with sensitive key URL
        leaky_err = RuntimeError("HTTP 429 ResourceExhausted: https://generativelanguage.googleapis.com?key=AIzaSySuperSecretKey123")
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", side_effect=leaky_err):
            processed = await shadow_service.process_job(claimed)

            assert processed["status"] in ("failed", "fallback")
            # Sensitive key must be sanitized!
            if processed.get("lastError"):
                assert "AIzaSySuperSecretKey" not in processed["lastError"]
                assert "[REDACTED" in processed["lastError"] or "apiKey=[REDACTED]" in processed["lastError"]

            # Candidate simulation remains completed with original heuristic score
            sim_final = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id)})
            assert sim_final["status"] == "Completed"
            assert sim_final["overallScore"] == report["overallScore"]

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 7: STALE JOB RECOVERY AND BOUNDED RETRIES
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_stale_job_recovery_and_bounded_retries():
    """Stale running jobs are recovered after timeout; jobs exceeding maxAttempts are failed."""
    db = get_database()
    sim_id_recoverable = str(ObjectId())
    sim_id_exhausted = str(ObjectId())

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    stale_time = datetime.utcnow() - timedelta(seconds=120)

    # 1. Insert recoverable job (attempts=1, maxAttempts=3, locked 120s ago)
    await db["shadow_evaluation_jobs"].insert_one({
        "simulationId": sim_id_recoverable,
        "userId": "user_stale_1",
        "status": "running",
        "attempts": 1,
        "maxAttempts": 3,
        "lockedAt": stale_time,
        "createdAt": stale_time,
        "payload": {"authoritative_overall_score": 75}
    })

    # 2. Insert exhausted job (attempts=3, maxAttempts=3, locked 120s ago)
    await db["shadow_evaluation_jobs"].insert_one({
        "simulationId": sim_id_exhausted,
        "userId": "user_stale_2",
        "status": "running",
        "attempts": 3,
        "maxAttempts": 3,
        "lockedAt": stale_time,
        "createdAt": stale_time,
        "payload": {"authoritative_overall_score": 70}
    })

    # Trigger recovery with 60s timeout
    recovered_count = await shadow_service.recover_stale_jobs(stale_timeout_sec=60.0)
    assert recovered_count == 2

    # Check recoverable job: reset to queued
    job_rec = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id_recoverable})
    assert job_rec["status"] == "queued"
    assert job_rec["workerId"] is None

    # Check exhausted job: transitioned to failed
    job_exh = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id_exhausted})
    assert job_exh["status"] == "failed"
    assert "Exceeded maximum retry" in job_exh["lastError"]

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_many({"simulationId": {"$in": [sim_id_recoverable, sim_id_exhausted]}})


# ═══════════════════════════════════════════════════════════════
# TEST 8: COMPLETED SHADOW EVALUATIONS ARE REUSED
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_completed_shadow_evaluations_reused():
    """Repeated completion calls for an already-completed simulation reuse the existing evaluation."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_reuse_test"
    sim_doc = make_sim_fixture(sim_id, user_id)
    await db["placementsimulations"].insert_one(sim_doc)

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    mock_llm_eval = LLMJudgeEvaluation(
        evaluation_status="success",
        round_type="technical",
        overall_score=88,
        performance_level="Level 4",
        technical_correctness="sound",
        dimension_scores=[],
        positive_evidence=[],
        missing_evidence=[],
        factual_concerns=[],
        reasoning_summary="Reused eval",
        evaluation_confidence=0.95,
        needs_human_review=False
    )

    with patch("core.config.settings.LLM_JUDGE_MODE", "shadow"):
        with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", AsyncMock(return_value=mock_llm_eval)) as mock_call:
            # 1. Complete simulation inline (processes job to success)
            rep1 = await SimulationService.complete_simulation(user_id, sim_id, background_shadow=False)
            assert rep1["shadowLLMJudge"]["evaluation_status"] == "success"
            first_call_count = mock_call.call_count
            assert first_call_count == 3  # Tech, Behav, Resume

            # 2. Complete simulation a second time
            rep2 = await SimulationService.complete_simulation(user_id, sim_id, background_shadow=False)
            assert rep2["shadowLLMJudge"]["evaluation_status"] == "success"
            # Zero additional API calls!
            assert mock_call.call_count == first_call_count

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 9: TENANT ISOLATION
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_tenant_isolation_on_shadow_job():
    """User B cannot fetch User A's shadow evaluation job status."""
    db = get_database()
    sim_id = str(ObjectId())
    user_a = "user_owner_A"
    user_b = "user_intruder_B"

    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    await shadow_service.enqueue_job(
        simulation_id=sim_id,
        user_id=user_a,
        payload={"authoritative_overall_score": 85}
    )

    # User A accesses: permitted
    a_status = await shadow_service.get_job_status(sim_id, user_a)
    assert a_status is not None
    assert a_status["simulationId"] == sim_id

    # User B accesses: rejected with None
    b_status = await shadow_service.get_job_status(sim_id, user_b)
    assert b_status is None

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 10: OBSERVABILITY METRICS ACCURACY
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_observability_metrics_accuracy():
    """Metrics calculation aggregates queue states, latencies, tokens, and score deltas accurately."""
    db = get_database()
    shadow_service = ShadowJobService()
    await shadow_service.ensure_indexes()

    prefix = f"obs_test_{int(time.time())}"
    sim_1 = f"{prefix}_1"
    sim_2 = f"{prefix}_2"
    sim_3 = f"{prefix}_3"

    now = datetime.utcnow()
    # Insert 1 success job with metrics
    await db["shadow_evaluation_jobs"].insert_one({
        "simulationId": sim_1,
        "userId": "user_obs",
        "status": "success",
        "attempts": 1,
        "modelId": "gemini-flash-lite-latest",
        "rubricVersion": "8.5.0",
        "promptVersion": "2026.04.1",
        "executionDurationMs": 200.0,
        "queueWaitMs": 50.0,
        "result": {
            "totalTokens": 1000,
            "token_usage": {"promptTokens": 800, "completionTokens": 200},
            "totalCostUsd": 0.0001,
            "scoreDelta": 5.0
        },
        "createdAt": now
    })

    # Insert 1 failed job with retry
    await db["shadow_evaluation_jobs"].insert_one({
        "simulationId": sim_2,
        "userId": "user_obs",
        "status": "failed",
        "attempts": 3,
        "modelId": "gemini-flash-lite-latest",
        "rubricVersion": "8.5.0",
        "promptVersion": "2026.04.1",
        "executionDurationMs": 100.0,
        "queueWaitMs": 20.0,
        "lastError": "Sanitized error message",
        "createdAt": now
    })

    # Insert 1 queued job
    await db["shadow_evaluation_jobs"].insert_one({
        "simulationId": sim_3,
        "userId": "user_obs",
        "status": "queued",
        "attempts": 0,
        "modelId": "gemini-flash-lite-latest",
        "rubricVersion": "8.5.0",
        "promptVersion": "2026.04.1",
        "createdAt": now
    })

    metrics = await shadow_service.get_observability_metrics()
    assert metrics["total_jobs"] >= 3
    assert metrics["queued_jobs"] >= 1
    assert metrics["failed_evaluations"] >= 1
    assert metrics["successful_evaluations"] >= 1
    assert metrics["total_retries"] >= 2  # from sim_2 (attempts=3 -> 2 retries)
    assert metrics["token_consumption"]["total_tokens"] >= 1000
    assert metrics["estimated_cost_usd"] >= 0.0001
    assert metrics["score_alignment"]["positive_deltas_count"] >= 1

    # Verify candidate answers and API keys are not in the metrics payload
    metrics_str = str(metrics)
    assert "AIza" not in metrics_str
    assert "password" not in metrics_str

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_many({"simulationId": {"$in": [sim_1, sim_2, sim_3]}})


# ═══════════════════════════════════════════════════════════════
# TEST 11: MODE TRANSITIONS (OFF, SHADOW, GUARDED ACTIVE)
# ═══════════════════════════════════════════════════════════════
@pytest.mark.asyncio
async def test_mode_transitions():
    """Verifies behavior across off, shadow, and guarded active modes."""
    db = get_database()
    sim_id = str(ObjectId())
    user_id = "user_mode_test"
    sim_doc = make_sim_fixture(sim_id, user_id)
    await db["placementsimulations"].insert_one(sim_doc)

    # 1. OFF Mode: Zero jobs created
    with patch("core.config.settings.LLM_JUDGE_MODE", "off"):
        rep_off = await SimulationService.complete_simulation(user_id, sim_id)
        assert "shadowLLMJudge" not in rep_off
        job_count = await db["shadow_evaluation_jobs"].count_documents({"simulationId": sim_id})
        assert job_count == 0

    # 2. ACTIVE Mode: Guarded, logs warning, executes in shadow mode without score overwrite
    with patch("core.config.settings.LLM_JUDGE_MODE", "active"):
        rep_active = await SimulationService.complete_simulation(user_id, sim_id, background_shadow=True)
        assert rep_active.get("activeModeGuarded") is True
        # Authoritative score must be the heuristic score
        assert rep_active["overallScore"] > 0
        # A durable job is created
        job = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
        assert job is not None
        assert job["payload"]["active_guarded"] is True

    # Cleanup
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


# ═══════════════════════════════════════════════════════════════
# TEST 12: P95 PERCENTILE HELPER
# ═══════════════════════════════════════════════════════════════
def test_calculate_p95_helper():
    """Validates percentile calculation on edge cases."""
    assert calculate_p95([]) == 0.0
    assert calculate_p95([100.0]) == 100.0
    vals = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
    p95 = calculate_p95(vals)
    assert p95 > 90.0 and p95 <= 100.0
