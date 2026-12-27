"""
Stage 8.5.4 Process B: Runs in newly restarted OS process, recovers persisted job and completes it.
"""
import os
import sys
import asyncio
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

async def mock_llm_eval(round_type, answer, follow_up=""):
    return LLMJudgeEvaluation(
        evaluation_status="success",
        round_type=round_type,
        overall_score=86,
        performance_level="Level 4 (Exemplary)",
        technical_correctness="sound",
        dimension_scores=[
            DimensionScore(name="Architecture", score=28, max_score=30, evidence=["Kafka partitioned by tenantId"])
        ],
        positive_evidence=["Sound distributed systems understanding"],
        missing_evidence=[],
        factual_concerns=[],
        reasoning_summary="Excellent technical depth and concrete production experience.",
        evaluation_confidence=0.96,
        needs_human_review=False,
        model_id="gemini-3.5-flash-lite",
        token_usage={"promptTokens": 140, "completionTokens": 50, "totalTokens": 190},
        estimated_cost_usd=0.000025
    )

async def run_process_b(sim_id):
    db = get_database()
    assert "test" in getattr(db, "name", "").lower(), "Must use test database"
    
    # 1. Recover any stale or queued jobs in database
    recovered = await shadow_job_service.recover_stale_jobs()
    
    # 2. Worker claims the persisted job created by Process A
    with patch("services_py.llm_judge_service.llm_judge_service.evaluate_round", side_effect=mock_llm_eval):
        job = await shadow_job_service.claim_job("process_b_worker")
        if not job:
            print("ERROR:NO_JOB_CLAIMED", flush=True)
            sys.exit(1)
        
        # Verify it claimed the correct job
        assert job["simulationId"] == sim_id, f"Claimed unexpected job {job['simulationId']}"
        assert job["status"] == "running"
        assert job.get("leaseToken") is not None
        
        # 3. Process and finalize the job
        res = await shadow_job_service.process_job(job)
        if not res:
            print("ERROR:PROCESS_FAILED", flush=True)
            sys.exit(2)
        
        print(f"PROCESSED:{res['jobId']}:{res['status']}", flush=True)
        sys.exit(0)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: process_restart_helper_b.py <sim_id>")
        sys.exit(1)
    sim_id = sys.argv[1]
    asyncio.run(run_process_b(sim_id))
