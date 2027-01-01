"""
InterviewPilot AI - Stage 8.5.2 Operational Validation Script
Executes live operational validation on MongoDB `interview_ai_test`.
Strict Database Safety: NEVER connects to or mutates `interview_ai`.

Demonstrates:
1. Heuristic-only baseline evaluation (off mode).
2. Shadow Mode evaluation (shadow mode).
3. Authoritative candidate score invariance proof.
4. Metadata integrity, delta tracking, and non-blocking safety.
"""
import os
import sys
import json
import asyncio
from datetime import datetime
from bson import ObjectId
import pymongo

# Ensure test environment
os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

# Add backend directory to sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.config import settings
from core.database import get_database
from services_py.assessment_service import SimulationService
from schemas_py.llm_judge_schemas import LLMJudgeEvaluation, DimensionScore


async def run_operational_validation():
    print("=" * 70)
    print("STAGE 8.5.2 OPERATIONAL VALIDATION: LLM JUDGE SHADOW MODE")
    print("=" * 70)
    print(f"Target Database: {settings.MONGO_URI} (DB: {settings.DB_NAME})")
    assert "test" in settings.DB_NAME.lower(), "ABORT: DB_NAME must be test!"

    db = get_database()

    # Synthetic candidate data
    user_id = f"test_candidate_val_{int(datetime.utcnow().timestamp())}"
    sim_id_off = str(ObjectId())
    sim_id_shadow = str(ObjectId())

    # Representative candidate submission across 5 rounds
    test_rounds = {
        "aptitude": {
            "questions": [
                {"questionId": "q1", "correctAnswer": "A"},
                {"questionId": "q2", "correctAnswer": "C"},
                {"questionId": "q3", "correctAnswer": "B"},
                {"questionId": "q4", "correctAnswer": "D"}
            ],
            "answers": {"q1": "A", "q2": "C", "q3": "B", "q4": "A"}  # 3/4 = 75%
        },
        "coding": {
            "score": 85,
            "status": "Accepted"
        },
        "technical": {
            "answer": (
                "To scale our payment ledger for 50,000 TPS, we shard horizontally by accountId using consistent hashing "
                "with 128 virtual nodes. A Redis cluster serves as a write-through read cache with 99.9% hit rate. "
                "For consensus across replicas, we use Raft with leader leases to prevent split-brain. "
                "Database writes use two-phase commits with idempotent transaction tokens to eliminate duplicate debit risks."
            ),
            "followUpAnswer": (
                "During high-load spikes, we apply distributed token-bucket rate limiting via Envoy proxies. "
                "If downstream write throughput drops, messages buffer in Apache Kafka with DLQs for retryable processing."
            )
        },
        "behavioral": {
            "answer": (
                "Situation: At my prior internship, our CI/CD pipeline crashed during an enterprise client release week.\n"
                "Task: As the lead on-call engineer, I was responsible for diagnosing the root cause and restoring deploys.\n"
                "Action: I analyzed runner container logs, identified a Docker socket file descriptor leak, pinned base images, "
                "and provisioned auto-scaling runner nodes on Kubernetes.\n"
                "Result: Deployments resumed within 45 minutes with zero build failures, reducing release cycle time by 30%."
            )
        },
        "resume": {
            "answer": (
                "In my High-Throughput Analytics Gateway project, I architected an async Python FastAPI microservice handling "
                "15,000 HTTP requests per second. I implemented uvloop event loop optimizations, asynchronous PostgreSQL pools "
                "via asyncpg, and Redis caching. We benchmarked p99 latency at 12ms and load-tested with Locust."
            )
        }
    }

    # Insert test simulation documents
    doc_off = {
        "_id": ObjectId(sim_id_off),
        "userId": user_id,
        "status": "In Progress",
        "title": "Full-Stack Software Engineer Placement Simulation (Baseline)",
        "rounds": test_rounds,
        "createdAt": datetime.utcnow()
    }
    doc_shadow = {
        "_id": ObjectId(sim_id_shadow),
        "userId": user_id,
        "status": "In Progress",
        "title": "Full-Stack Software Engineer Placement Simulation (Shadow Mode)",
        "rounds": test_rounds,
        "createdAt": datetime.utcnow()
    }

    await db["placementsimulations"].insert_one(doc_off)
    await db["placementsimulations"].insert_one(doc_shadow)

    print("\n[STEP 1] Running Baseline Heuristic Evaluation (LLM_JUDGE_MODE='off')...")
    settings.LLM_JUDGE_MODE = "off"
    report_off = await SimulationService.complete_simulation(user_id, sim_id_off)

    print(f"  -> Heuristic Overall Score: {report_off['overallScore']}%")
    print(f"  -> Hiring Verdict: {report_off['hiringVerdict']}")
    print(f"  -> Round Scores: {report_off['scores']}")
    print(f"  -> shadowLLMJudge present: {'shadowLLMJudge' in report_off}")

    print("\n[STEP 2] Running Shadow Mode Evaluation (LLM_JUDGE_MODE='shadow')...")
    settings.LLM_JUDGE_MODE = "shadow"
    report_shadow = await SimulationService.complete_simulation(user_id, sim_id_shadow)

    print(f"  -> Authoritative Overall Score: {report_shadow['overallScore']}%")
    print(f"  -> Authoritative Hiring Verdict: {report_shadow['hiringVerdict']}")
    print(f"  -> Authoritative Round Scores: {report_shadow['scores']}")
    print(f"  -> shadowLLMJudge present: {'shadowLLMJudge' in report_shadow}")

    shadow_meta = report_shadow.get("shadowLLMJudge", {})
    print("\n[STEP 3] Inspecting Shadow Metadata...")
    print(f"  -> Shadow Model ID: {shadow_meta.get('modelId')}")
    print(f"  -> Evaluation Status: {shadow_meta.get('evaluation_status')}")
    print(f"  -> Composite Shadow Score: {shadow_meta.get('compositeShadowScore')}%")
    print(f"  -> Authoritative Score Preserved: {shadow_meta.get('authoritativeScorePreserved')}%")
    print(f"  -> Score Delta (Shadow - Heuristic): {shadow_meta.get('scoreDelta'):+0.2f} pts")
    print(f"  -> Latency: {shadow_meta.get('latency_ms')} ms")
    print(f"  -> Total Tokens: {shadow_meta.get('totalTokens')}")
    print(f"  -> Estimated Cost: ${shadow_meta.get('totalCostUsd'):.6f} USD")
    print(f"  -> Needs Human Review: {shadow_meta.get('needsHumanReview')}")

    print("\n[STEP 4] Verifying Authoritative Invariance...")
    assert report_off["overallScore"] == report_shadow["overallScore"], (
        f"VIOLATION: Overall score changed! Off={report_off['overallScore']}, Shadow={report_shadow['overallScore']}"
    )
    assert report_off["hiringVerdict"] == report_shadow["hiringVerdict"], (
        f"VIOLATION: Verdict changed! Off={report_off['hiringVerdict']}, Shadow={report_shadow['hiringVerdict']}"
    )
    assert report_off["scores"] == report_shadow["scores"], (
        f"VIOLATION: Scores changed! Off={report_off['scores']}, Shadow={report_shadow['scores']}"
    )
    print("  [SUCCESS] All authoritative metrics are 100% IDENTICAL across heuristic baseline and Shadow Mode!")

    print("\n[STEP 5] Verifying MongoDB Document Persistence...")
    saved_shadow_doc = await db["placementsimulations"].find_one({"_id": ObjectId(sim_id_shadow), "userId": user_id})
    assert saved_shadow_doc is not None
    assert "shadowLLMJudge" in saved_shadow_doc
    assert saved_shadow_doc["shadowLLMJudge"]["authoritativeScorePreserved"] == report_shadow["overallScore"]
    print("  [SUCCESS] MongoDB document contains shadowLLMJudge payload and preserved authoritative metrics.")

    print("\n[STEP 6] Cleaning up test records from interview_ai_test...")
    await db["placementsimulations"].delete_many({"userId": user_id})
    print("  [SUCCESS] Cleaned up synthetic validation documents.")

    output_summary = {
        "validation_timestamp": datetime.utcnow().isoformat(),
        "database": settings.MONGO_URI,
        "authoritative_score_off": report_off["overallScore"],
        "authoritative_score_shadow": report_shadow["overallScore"],
        "scores_dict": report_off["scores"],
        "hiring_verdict": report_off["hiringVerdict"],
        "shadow_composite_score": shadow_meta.get("compositeShadowScore"),
        "score_delta": shadow_meta.get("scoreDelta"),
        "shadow_evaluation_status": shadow_meta.get("evaluation_status"),
        "shadow_model_id": shadow_meta.get("modelId"),
        "authoritative_invariance_verified": True
    }

    repo_root = os.path.dirname(BASE_DIR)
    out_path = os.path.join(repo_root, "artifacts", "stage8_5_2_operational_validation_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output_summary, f, indent=2)
    print(f"\nSaved operational validation summary to: {out_path}")
    print("\nSTAGE 8.5.2 OPERATIONAL VALIDATION: ALL CHECKS PASSED SUCCESSFULLY!\n")


if __name__ == "__main__":
    asyncio.run(run_operational_validation())
