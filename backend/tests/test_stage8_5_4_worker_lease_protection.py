"""
Stage 8.5.4 Test Suite: Worker Lease & Stale-Job Concurrency Protection
Verifies:
- Unique lease token ownership prevents delayed workers from overwriting newer worker results
- Active worker lease renewal keeps lock fresh
- Bounded retries permanently fail poison jobs to prevent infinite worker loops
"""
import os
import sys
import time
import asyncio
import pytest
from bson import ObjectId
from unittest.mock import patch

os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.database import get_database, to_object_id
from services_py.shadow_job_service import shadow_job_service
from schemas_py.llm_judge_schemas import LLMJudgeEvaluation, DimensionScore


def make_mock_eval(score: int, worker_name: str):
    async def _mock(round_type, answer, follow_up=""):
        return LLMJudgeEvaluation(
            evaluation_status="success",
            round_type=round_type,
            overall_score=score,
            performance_level="Level 3 (Competent)",
            technical_correctness="sound",
            dimension_scores=[
                DimensionScore(name="Concept", score=25, max_score=30, evidence=[worker_name])
            ],
            positive_evidence=[f"Evaluated by {worker_name}"],
            missing_evidence=[],
            factual_concerns=[],
            reasoning_summary=f"Processed by {worker_name}",
            evaluation_confidence=0.90,
            needs_human_review=False,
            model_id="gemini-3.5-flash-lite",
            token_usage={"promptTokens": 100, "completionTokens": 30, "totalTokens": 130},
            estimated_cost_usd=0.000015
        )
    return _mock


@pytest.mark.asyncio
async def test_delayed_worker_cannot_overwrite_newer_worker_result():
    """
    Simulates race condition:
    1. Worker 1 claims job with lease_token_1.
    2. Worker 1 pauses/stalls.
    3. Job exceeds stale threshold, Worker 2 re-claims job with lease_token_2.
    4. Worker 2 finishes evaluation and successfully writes to MongoDB.
    5. Worker 1 wakes up and attempts to write with lease_token_1.
    6. Assertion: Worker 1's write is REJECTED and Worker 2's result is protected.
    """
    db = get_database()
    assert "test" in getattr(db, "name", "").lower(), "Must use test database"
    await shadow_job_service.ensure_indexes()

    sim_id = str(ObjectId())
    user_id = f"test_lease_user_{int(time.time())}"
    auth_score = 75.0

    # Insert simulation
    await db["placementsimulations"].insert_one({
        "_id": to_object_id(sim_id),
        "userId": user_id,
        "status": "In Progress",
        "rounds": {
            "technical": {"answer": "Consistent hashing ring with virtual nodes."},
            "behavioral": {"answer": "Mentored junior engineers during migration."},
            "resume": {"answer": "Engineered rate limiter in Redis."}
        },
        "report": {"overallScore": auth_score, "status": "In Progress"}
    })

    # Enqueue job
    job_enqueued = await shadow_job_service.enqueue_job(
        simulation_id=sim_id,
        user_id=user_id,
        payload={
            "tech_ans": "Consistent hashing ring with virtual nodes.",
            "tech_followup": "",
            "behav_ans": "Mentored junior engineers during migration.",
            "resume_ans": "Engineered rate limiter in Redis.",
            "aptitude_score": 75,
            "coding_score": 75,
            "coding_is_unavailable": False,
            "authoritative_overall_score": auth_score,
            "active_guarded": True
        },
        evaluation_type="automated_test"
    )

    # 1. Worker 1 claims job
    worker_1_job = await shadow_job_service.claim_job("worker_1", simulation_id=sim_id)
    assert worker_1_job is not None
    assert worker_1_job["status"] == "running"
    lease_token_1 = worker_1_job["leaseToken"]
    assert lease_token_1.startswith("lease_worker_1_")

    # 2. Simulate stale timeout passing (0.01s)
    await asyncio.sleep(0.05)

    # 3. Worker 2 claims the stale job (with stale_timeout_sec=0.01)
    worker_2_job = await shadow_job_service.claim_job("worker_2", stale_timeout_sec=0.01, simulation_id=sim_id)
    assert worker_2_job is not None
    lease_token_2 = worker_2_job["leaseToken"]
    assert lease_token_2 != lease_token_1
    assert lease_token_2.startswith("lease_worker_2_")

    # 4. Worker 2 completes evaluation with Score 92
    with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", side_effect=make_mock_eval(92, "worker_2")):
        res_worker_2 = await shadow_job_service.process_job(worker_2_job)
        assert res_worker_2 is not None
        assert res_worker_2["status"] == "success"

    # Verify Worker 2 wrote result to DB
    job_after_w2 = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
    assert job_after_w2["status"] == "success"
    assert job_after_w2["leaseToken"] == lease_token_2

    # 5. Delayed Worker 1 finally tries to process and write result with Score 40
    with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", side_effect=make_mock_eval(40, "worker_1")):
        res_worker_1 = await shadow_job_service.process_job(worker_1_job)
        # MUST BE REJECTED because lease_token_1 is no longer valid!
        assert res_worker_1 is None, "Worker 1 with expired lease should have been rejected!"

    # 6. Verify MongoDB was NOT overwritten by Worker 1
    final_job = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
    assert final_job["leaseToken"] == lease_token_2
    assert final_job["status"] == "success"
    # Worker 2's evaluation remains intact
    tech_evidence = final_job["result"]["technical"]["positive_evidence"]
    assert "Evaluated by worker_2" in tech_evidence
    assert "Evaluated by worker_1" not in tech_evidence

    # Authoritative score remains untouched
    final_sim = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id)})
    assert final_sim["report"]["overallScore"] == auth_score

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})


@pytest.mark.asyncio
async def test_lease_renewal_protects_active_worker():
    """
    Verifies that an actively executing worker can renew its lease,
    preventing stale recovery from prematurely reclaiming it.
    """
    db = get_database()
    sim_id = str(ObjectId())
    user_id = f"test_renew_user_{int(time.time())}"

    await shadow_job_service.enqueue_job(
        simulation_id=sim_id,
        user_id=user_id,
        payload={"authoritative_overall_score": 80},
        evaluation_type="automated_test"
    )

    job = await shadow_job_service.claim_job("active_worker_1")
    assert job is not None
    lease_token = job["leaseToken"]

    # Sleep slightly, then renew lease
    await asyncio.sleep(0.05)
    renewed = await shadow_job_service.renew_lease(job["_id"], lease_token)
    assert renewed is True

    # Attempt stale recovery with a 0.5s timeout: Should NOT recover because it was just renewed!
    recovered = await shadow_job_service.recover_stale_jobs(stale_timeout_sec=0.5)
    assert recovered == 0

    # Job remains running with same lease
    job_in_db = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
    assert job_in_db["status"] == "running"
    assert job_in_db["leaseToken"] == lease_token

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})


@pytest.mark.asyncio
async def test_poison_job_fails_permanently_after_max_retries():
    """
    Verifies bounded retries:
    When a poison job crashes/stalls maxAttempts times (default 3),
    stale recovery permanently marks it 'failed' and clears the lease.
    It is never re-queued again, preventing infinite worker loops.
    """
    db = get_database()
    sim_id = str(ObjectId())
    user_id = f"test_poison_user_{int(time.time())}"

    await shadow_job_service.enqueue_job(
        simulation_id=sim_id,
        user_id=user_id,
        payload={"authoritative_overall_score": 80},
        evaluation_type="automated_test"
    )

    # Simulate 3 failed attempts by repeatedly claiming with stale timeout
    job1 = await shadow_job_service.claim_job("worker_a", stale_timeout_sec=0.01, simulation_id=sim_id)
    assert job1["attempts"] == 1

    await asyncio.sleep(0.02)
    job2 = await shadow_job_service.claim_job("worker_b", stale_timeout_sec=0.01, simulation_id=sim_id)
    assert job2["attempts"] == 2

    await asyncio.sleep(0.02)
    job3 = await shadow_job_service.claim_job("worker_c", stale_timeout_sec=0.01, simulation_id=sim_id)
    assert job3["attempts"] == 3

    # Now recover stale jobs past timeout
    await asyncio.sleep(0.02)
    recovered = await shadow_job_service.recover_stale_jobs(stale_timeout_sec=0.01)
    assert recovered == 1

    # In database, job should be permanently failed
    final_job = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
    assert final_job["status"] == "failed"
    assert "Exceeded maximum retry attempts" in final_job["lastError"]

    # Verify worker cannot claim it anymore
    next_claim = await shadow_job_service.claim_job("worker_d", stale_timeout_sec=0.01)
    assert next_claim is None, "Poison job should not be claimable after exceeding max attempts"

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})
