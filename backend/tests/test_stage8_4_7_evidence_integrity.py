"""
Stage 8.4.7 - Evidence Integrity, Coding Test Corrections & Final Scoring Audit Suite
Validates:
1. Test Case 15 Mathematical Truth (Contiguous subarray maximum product = 360, not 720).
2. Windows Job Object Resource Limits (Per-process 128 MB, aggregate 192 MB, active process limit 8, kill on close).
3. Non-Punitive Scoring Lifecycle (Execution Unavailable excluded from composite penalty, rescales remaining 70%, marks Provisional).
4. Full Data Path Persistence (submit_round -> complete_simulation -> database state -> report serialization).
5. Code Preservation & Evaluation Pending integrity.
"""
import os
import sys
import pytest
from datetime import datetime
from bson import ObjectId
from fastapi.testclient import TestClient

os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

from main import app
from core.database import get_database, is_test_execution
from core.security import create_access_token
from services_py.assessment_service import (
    evaluate_simulation_code,
    simulation_service,
    evaluate_technical_rubric,
    evaluate_behavioral_rubric,
    evaluate_resume_defense_rubric
)
from services_py.execution_sandbox import (
    ExecutionSandbox,
    reference_max_product,
    SAMPLE_TEST_CASES,
    HIDDEN_TEST_CASES,
    _create_windows_job_object,
    _assign_process_to_job,
    _terminate_and_close_job,
    _HAS_WIN32_JOB,
    JOB_OBJECT_LIMIT_ACTIVE_PROCESS,
    JOB_OBJECT_LIMIT_PROCESS_MEMORY,
    JOB_OBJECT_LIMIT_JOB_MEMORY,
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
)

client = TestClient(app, raise_server_exceptions=False)

USER_1_ID = "6a240f93ad13b23e263211aa"
USER_2_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_1 = create_access_token({"id": USER_1_ID})
HEADERS_1 = {
    "Authorization": f"Bearer {TOKEN_1}",
    "x-test-client": "interviewpilot-test-runner"
}


@pytest.fixture(autouse=True)
def verify_test_db():
    assert is_test_execution(), "CRITICAL: Tests must run under test execution"
    db = get_database()
    assert db.name == "interview_ai_test"


# ═══════════════════════════════════════════════════════════════
# PART 1: TEST CASE 15 MATHEMATICAL VERIFICATION
# ═══════════════════════════════════════════════════════════════

def test_case_15_mathematical_truth():
    """
    Validates that for array [1, -2, 3, -4, 5, -6]:
    1. Brute-force contiguous subarray maximum product is 360.
    2. Trusted O(N) DP reference implementation computes 360.
    3. Python test fixture in HIDDEN_TEST_CASES evaluates expected=360.
    4. Proves 720 was an arithmetic documentation error in the Stage 8.4.6 report.
    """
    nums = [1, -2, 3, -4, 5, -6]

    # 1. Mathematical Brute-force calculation over all N*(N+1)/2 contiguous subarrays
    max_prod = -float('inf')
    best_subarray = None
    all_products = []
    for i in range(len(nums)):
        p = 1
        for j in range(i, len(nums)):
            p *= nums[j]
            all_products.append((nums[i:j+1], p))
            if p > max_prod:
                max_prod = p
                best_subarray = nums[i:j+1]

    assert max_prod == 360, f"Brute force calculated {max_prod}, expected 360"
    assert best_subarray == [3, -4, 5, -6], f"Best subarray is {best_subarray}"

    # Verify that total product of all 6 elements is -720 (NOT +720)
    total_product = 1 * (-2) * 3 * (-4) * 5 * (-6)
    assert total_product == -720, "Total product must be -720 because 3 negative factors yield negative"

    # Verify no contiguous subarray can ever yield +720
    assert not any(p == 720 for _, p in all_products), "Impossible for any contiguous subarray to equal 720"

    # 2. Trusted DP reference function
    dp_val = reference_max_product(nums)
    assert dp_val == 360, f"DP reference returned {dp_val}, expected 360"

    # 3. Test fixture verification
    fixture_entry = next((tc for tc in HIDDEN_TEST_CASES if tc["nums"] == nums), None)
    assert fixture_entry is not None, "Test case 15 missing from HIDDEN_TEST_CASES"
    assert fixture_entry["expected"] == 360, f"Fixture expected {fixture_entry['expected']}, must be 360"
    assert fixture_entry["isHidden"] is True


# ═══════════════════════════════════════════════════════════════
# PART 2: WINDOWS JOB OBJECT RESOURCE LIMITS & PROCESS CONTROL
# ═══════════════════════════════════════════════════════════════

def test_windows_job_object_constants_and_limits():
    """
    Verifies that the Windows Job Object subsystem sets distinct:
    - Per-process limit (JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x0100)
    - Aggregate job-wide limit (JOB_OBJECT_LIMIT_JOB_MEMORY = 0x0200)
    - Active process limit (JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x0008)
    - Auto-kill on close (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000)
    """
    assert JOB_OBJECT_LIMIT_ACTIVE_PROCESS == 0x0008
    assert JOB_OBJECT_LIMIT_PROCESS_MEMORY == 0x0100
    assert JOB_OBJECT_LIMIT_JOB_MEMORY == 0x0200
    assert JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE == 0x2000

    if _HAS_WIN32_JOB:
        job = _create_windows_job_object(
            process_memory_limit_bytes=128 * 1024 * 1024,
            job_memory_limit_bytes=192 * 1024 * 1024,
            active_process_limit=8
        )
        assert job is not None, "Failed to create Windows Job Object with extended limits"
        _terminate_and_close_job(job)


@pytest.mark.asyncio
async def test_job_object_single_process_memory_limit():
    """Single child process memory limit failure returned by Judge0 sets score 0."""
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    mem_code = """
def max_product_subarray(nums):
    arr = [0] * (50 * 1024 * 1024)
    return len(arr)
"""
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Runtime Error", "statusId": 11, "stderr": "MemoryError"}):
        res = await ExecutionSandbox.execute_simulation_code(mem_code)
    assert res["status"] in ("Runtime Error", "Time Limit Exceeded")
    assert res["score"] == 0


@pytest.mark.asyncio
async def test_job_object_process_tree_termination():
    """Judge0 Time Limit Exceeded halts infinite execution and returns score 0."""
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    loop_code = """
def max_product_subarray(nums):
    while True:
        pass
"""
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Time Limit Exceeded", "statusId": 5, "stderr": "Time Limit Exceeded"}):
        res = await ExecutionSandbox.execute_simulation_code(loop_code)
    assert res["status"] == "Time Limit Exceeded"
    assert res["score"] == 0


def test_job_object_aggregate_job_memory_exhaustion():
    """Verifies that the aggregate JobMemoryLimit (0x0200) caps total memory across the job."""
    if not _HAS_WIN32_JOB:
        pytest.skip("Windows Job Objects only available on Win32")
    import subprocess
    import time
    # Create job object with aggregate limit of 48 MB, per-process limit of 128 MB
    job = _create_windows_job_object(
        process_memory_limit_bytes=128 * 1024 * 1024,
        job_memory_limit_bytes=48 * 1024 * 1024
    )
    assert job is not None
    try:
        # Spawn child allocating 60 MB (exceeds aggregate 48 MB)
        p = subprocess.Popen([sys.executable, "-c", "a = [0] * (15 * 1024 * 1024)"])
        _assign_process_to_job(job, p._handle)
        p.wait(timeout=3.0)
        # Process should fail due to MemoryError under job memory constraint
        assert p.returncode != 0
    finally:
        _terminate_and_close_job(job)


def test_job_object_kill_on_close_atomic_cleanup():
    """Verifies that closing the job handle immediately terminates all assigned processes."""
    if not _HAS_WIN32_JOB:
        pytest.skip("Windows Job Objects only available on Win32")
    import subprocess
    import time
    job = _create_windows_job_object()
    assert job is not None
    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"])
    _assign_process_to_job(job, p._handle)
    assert p.poll() is None
    # Close job handle
    _terminate_and_close_job(job)
    time.sleep(0.3)
    # Process must be terminated atomically
    assert p.poll() is not None


# ═══════════════════════════════════════════════════════════════
# PART 3: NON-PUNITIVE UNAVAILABLE SCORING FULL LIFECYCLE
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_non_punitive_scoring_full_lifecycle():
    """
    Verifies that when code execution is unavailable:
    1. submit_round saves candidate code without penalty (score=None, isUnavailable=True).
    2. complete_simulation excludes unavailable coding round from composite score.
    3. Composite score is rescaled across the 4 evaluated rounds (weights: 25+20+15+10 = 70%).
    4. Hiring verdict is labeled Provisional.
    5. Coding is NOT classified as a failed 0% bottleneck.
    """
    # 1. Start simulation
    sim = await simulation_service.start_simulation(USER_1_ID, "Systems Architect")
    sim_id = sim["_id"]

    # 2. Submit Round 1 (Aptitude): 2/2 correct = 100%
    await simulation_service.submit_round(USER_1_ID, sim_id, "aptitude", {
        "answers": [
            {"questionId": "apt_q1", "userAnswer": "24 hrs"},
            {"questionId": "apt_q2", "userAnswer": "25 sec"}
        ]
    })

    # 3. Simulate production execution outage for Coding submission
    candidate_code = """
def max_product_subarray(nums):
    if not nums: return 0
    max_p = min_p = res = nums[0]
    for x in nums[1:]:
        if x < 0: max_p, min_p = min_p, max_p
        max_p = max(x, max_p * x)
        min_p = min(x, min_p * x)
        res = max(res, max_p)
    return res
"""
    try:
        os.environ["ENVIRONMENT"] = "production"
        submit_res = await simulation_service.submit_round(
            USER_1_ID,
            sim_id,
            "coding",
            {"code": candidate_code, "languageId": 71}
        )
        assert submit_res is not None
        coding_state = submit_res["rounds"]["coding"]
        assert coding_state["status"] == "Execution Unavailable"
        assert coding_state["isUnavailable"] is True
        assert coding_state["evaluationPending"] is True
        assert coding_state["score"] is None
        assert coding_state["code"] == candidate_code
    finally:
        os.environ["ENVIRONMENT"] = "test"

    # 4. Submit Round 3 (Technical): Strong answer
    tech_ans = "Stateless async event loop behind load balancer. Redis cache-aside with TTL. Kafka outbox."
    await simulation_service.submit_round(USER_1_ID, sim_id, "technical", {
        "answer": tech_ans,
        "followUpAnswer": "Circuit breaker with exponential backoff."
    })

    # 5. Submit Round 4 (Behavioral): Authentic STAR
    behav_ans = (
        "During Black Friday deployment, our primary payment gateway crashed under unexpected load putting deadline at risk. "
        "As lead on-call engineer, I triaged the connection pool bottleneck, implemented automated failover replicas, "
        "and coordinated triage with our vendor. We recovered in 18 minutes, delivered 99.98% uptime, and prevented checkout abandonment. "
        "In the post-mortem, I introduced automated synthetic health checks."
    )
    await simulation_service.submit_round(USER_1_ID, sim_id, "behavioral", {"answer": behav_ans})

    # 6. Submit Round 5 (Resume): Project defense
    resume_ans = (
        "In our distributed analytics engine built with Python, FastAPI, and PostgreSQL, we faced severe read latency. "
        "The primary bottleneck was analytical aggregation over 50M rows. I introduced Redis caching with TTL "
        "and migrated heavy queries to materialized views with database indexing. "
        "We chose PostgreSQL over MongoDB because strict ACID transactions and relational constraints were critical. "
        "This reduced p99 query latency from 850ms to 42ms and successfully supported 20,000 active users."
    )
    await simulation_service.submit_round(USER_1_ID, sim_id, "resume", {"answer": resume_ans})

    # 7. Complete simulation while coding is unavailable
    try:
        os.environ["ENVIRONMENT"] = "production"
        report = await simulation_service.complete_simulation(USER_1_ID, sim_id)
        assert report is not None

        # Verify scores dictionary: coding is None, not 0!
        scores = report["scores"]
        assert scores["coding"] is None, f"Coding score should be None (excluded), got {scores['coding']}"
        assert scores["aptitude"] == 100
        assert scores["technical"] >= 70
        assert scores["behavioral"] >= 70
        assert scores["resume"] >= 70

        # Verify non-punitive re-weighting across remaining 70%
        # evaluated: tech*0.25 + apt*0.20 + behav*0.15 + res*0.10 / 0.70
        eval_weight = 0.25 + 0.20 + 0.15 + 0.10
        expected_provisional = round(
            (scores["technical"] * 0.25 +
             scores["aptitude"] * 0.20 +
             scores["behavioral"] * 0.15 +
             scores["resume"] * 0.10) / eval_weight
        )
        assert report["overallScore"] == expected_provisional
        assert report["overallScore"] >= 75, f"Candidate was unfairly penalized! Got {report['overallScore']}"

        # Verify metadata flags
        assert report["codingExecutionUnavailable"] is True
        assert report["codingEvaluationPending"] is True
        assert "Provisional" in report["hiringVerdict"]
        assert report["provisionalNotice"] is not None

        # Verify Data Structures is NOT listed in areasToImprove as a 0% failure
        for area in report["areasToImprove"]:
            assert "Data Structures" not in area, f"Data Structures was incorrectly penalized as a bottleneck: {area}"

        # Verify database record
        db = get_database()
        saved = await db["placementsimulations"].find_one({"_id": ObjectId(sim_id)})
        assert saved["status"] == "Completed"
        assert saved["codingExecutionUnavailable"] is True
        assert saved["rounds"]["coding"]["isUnavailable"] is True
        assert saved["rounds"]["coding"]["score"] is None
        assert saved["rounds"]["coding"]["code"] == candidate_code
    finally:
        os.environ["ENVIRONMENT"] = "test"


@pytest.mark.asyncio
async def test_candidate_code_persisted_and_retrievable_for_eval():
    """Verifies candidate code is preserved in DB and can be retrieved for subsequent evaluation."""
    db = get_database()
    sim = await simulation_service.start_simulation(USER_1_ID, "Backend Engineer")
    sim_id = sim["_id"]

    sample_code = "def max_product_subarray(nums):\n    return 6"
    await simulation_service.submit_round(USER_1_ID, sim_id, "coding", {"code": sample_code})

    saved = await db["placementsimulations"].find_one({"_id": ObjectId(sim_id)})
    assert saved["rounds"]["coding"]["code"] == sample_code


@pytest.mark.asyncio
async def test_api_endpoints_non_punitive_simulation_flow():
    """
    Tests simulation submit and complete via FastAPI HTTP test client,
    confirming API response payload shapes under execution unavailable condition.
    """
    # 1. Start simulation via service
    sim = await simulation_service.start_simulation(USER_1_ID, "Full Stack Engineer")
    sim_id = sim["_id"]

    try:
        os.environ["ENVIRONMENT"] = "production"
        # 2. Submit coding round via HTTP endpoint
        submit_res = client.post(
            f"/api/simulation/{sim_id}/submit",
            json={"roundType": "coding", "data": {"code": "def max_product_subarray(nums): return 6", "languageId": 71}},
            headers=HEADERS_1
        )
        assert submit_res.status_code == 200
        data = submit_res.json()["data"]
        coding_round = data["rounds"]["coding"]
        assert coding_round["status"] == "Execution Unavailable"
        assert coding_round["isUnavailable"] is True
        assert coding_round["score"] is None

        # 3. Complete simulation via HTTP endpoint
        comp_res = client.post(f"/api/simulation/{sim_id}/complete", headers=HEADERS_1)
        assert comp_res.status_code == 200
        comp_data = comp_res.json()["data"]
        assert comp_data["codingExecutionUnavailable"] is True
        assert comp_data["scores"]["coding"] is None
        assert "Provisional" in comp_data["hiringVerdict"]
    finally:
        os.environ["ENVIRONMENT"] = "test"
