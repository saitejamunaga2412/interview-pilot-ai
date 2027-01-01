"""
Stage 8.5.4 Integration Test: Actual Operating-System Process Restart Recovery
Verifies durable job persistence, recovery across separate OS processes,
and strict candidate authoritative score preservation.
"""
import os
import sys
import time
import subprocess
import pytest
from bson import ObjectId

# Strict test database isolation
os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from core.database import get_database, to_object_id


@pytest.mark.asyncio
async def test_actual_os_process_restart_recovery():
    """
    Spawns Process A (subshell) to enqueue job and terminate.
    Verifies that Process A has exited and job is persisted in MongoDB.
    Spawns Process B (subshell) to recover the job from MongoDB and finalize.
    Verifies result persistence and authoritative score preservation.
    """
    db = get_database()
    assert "test" in getattr(db, "name", "").lower(), "Must use test database"

    sim_id = str(ObjectId())
    user_id = f"test_restart_user_{int(time.time())}"
    authoritative_score = 82.5

    script_a = os.path.join(BASE_DIR, "scripts", "process_restart_helper_a.py")
    script_b = os.path.join(BASE_DIR, "scripts", "process_restart_helper_b.py")

    # 1. Launch Process A in a separate OS process
    proc_a = subprocess.Popen(
        [sys.executable, script_a, sim_id, user_id, str(authoritative_score)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=BASE_DIR
    )
    stdout_a, stderr_a = proc_a.communicate(timeout=15)
    assert proc_a.returncode == 0, f"Process A failed with code {proc_a.returncode}. Stderr: {stderr_a}"
    assert f"ENQUEUED:job_{sim_id}" in stdout_a

    # 2. Verify in MongoDB that job is stored in 'queued' state and Process A is no longer running
    job_in_db = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
    assert job_in_db is not None, "Job was not persisted in MongoDB by Process A"
    assert job_in_db["status"] == "queued"
    assert job_in_db["attempts"] == 0
    assert job_in_db["result"] is None

    # Verify simulation exists with authoritative score
    sim_in_db = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id)})
    assert sim_in_db is not None
    assert sim_in_db["report"]["overallScore"] == authoritative_score

    # 3. Launch Process B (a completely new OS process) to restart and recover
    proc_b = subprocess.Popen(
        [sys.executable, script_b, sim_id],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=BASE_DIR
    )
    stdout_b, stderr_b = proc_b.communicate(timeout=15)
    assert proc_b.returncode == 0, f"Process B failed with code {proc_b.returncode}. Stderr: {stderr_b}"
    assert f"PROCESSED:job_{sim_id}:success" in stdout_b

    # 4. Verify MongoDB state after Process B completion
    final_job = await db["shadow_evaluation_jobs"].find_one({"simulationId": sim_id})
    assert final_job is not None
    assert final_job["status"] == "success"
    assert final_job["result"] is not None
    assert final_job["executionDurationMs"] > 0
    assert final_job["pilotRecord"] is not None
    assert final_job["pilotRecord"]["authoritativeHeuristicScore"] == authoritative_score

    # 5. STRICT SCORE INVARIANCE: Official placement scores MUST NOT be mutated
    final_sim = await db["placementsimulations"].find_one({"_id": to_object_id(sim_id)})
    assert final_sim["report"]["overallScore"] == authoritative_score, "Authoritative overall score was mutated!"
    assert final_sim["report"]["shadowLLMJudge"]["authoritativeScorePreserved"] == authoritative_score

    # 6. Cleanup
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})
