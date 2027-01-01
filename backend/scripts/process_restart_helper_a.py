"""
Stage 8.5.4 Process A: Runs in isolated OS process, enqueues job and terminates abruptly.
"""
import os
import sys
import asyncio
from bson import ObjectId

os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.database import get_database, to_object_id
from services_py.shadow_job_service import shadow_job_service

async def run_process_a(sim_id, user_id, auth_score):
    db = get_database()
    assert "test" in getattr(db, "name", "").lower(), "Must use test database"
    await shadow_job_service.ensure_indexes()
    
    # 1. Insert simulation with authoritative score
    sim_doc = {
        "_id": to_object_id(sim_id),
        "userId": user_id,
        "status": "In Progress",
        "targetRole": "Backend Systems Engineer",
        "rounds": {
            "technical": {"answer": "Event-driven architecture with Kafka partitioned by tenantId."},
            "behavioral": {"answer": "Resolved Sev-1 connection storm with backoff jitter."},
            "resume": {"answer": "Designed zero-downtime database migration tool."}
        },
        "report": {
            "overallScore": auth_score,
            "status": "In Progress",
            "scores": {"aptitude": 80, "coding": 85, "technical": 80, "behavioral": 80, "resume": 85}
        }
    }
    await db["placementsimulations"].insert_one(sim_doc)

    # 2. Enqueue shadow evaluation job
    payload = {
        "tech_ans": "Event-driven architecture with Kafka partitioned by tenantId.",
        "tech_followup": "",
        "behav_ans": "Resolved Sev-1 connection storm with backoff jitter.",
        "resume_ans": "Designed zero-downtime database migration tool.",
        "aptitude_score": 80,
        "coding_score": 85,
        "coding_is_unavailable": False,
        "authoritative_overall_score": auth_score,
        "active_guarded": True
    }
    job = await shadow_job_service.enqueue_job(
        simulation_id=sim_id,
        user_id=user_id,
        payload=payload,
        evaluation_type="automated_test"
    )
    # Output confirmation for verification
    print(f"ENQUEUED:{job['jobId']}", flush=True)
    # Simulate sudden crash / shutdown before processing can begin
    sys.exit(0)

if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: process_restart_helper_a.py <sim_id> <user_id> <auth_score>")
        sys.exit(1)
    sim_id = sys.argv[1]
    user_id = sys.argv[2]
    auth_score = float(sys.argv[3])
    asyncio.run(run_process_a(sim_id, user_id, auth_score))
