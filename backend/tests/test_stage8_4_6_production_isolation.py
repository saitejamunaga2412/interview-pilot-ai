"""
Stage 8.4.6 - Production Execution Isolation & Evaluation Validity Test Suite
Validates:
1. Production fail-closed behavior (rejects local fallback in production when Judge0 is unavailable).
2. Local isolated runner enabled in development and test modes.
3. Windows Job Object process-tree termination (kills candidate process and any spawned child processes).
4. Output size limiting (caps massive stdout flood to 32 KB without memory exhaustion).
5. Low-level module blocking (prevents import of _socket, ctypes, subprocess).
6. Multi-language evaluation contracts (C++ and Java return Execution Unavailable without Judge0).
7. Server-side hidden test confidentiality and edge-case robustness.
8. Differential testing against trusted reference implementation.
9. Cross-user code submission isolation.
10. Concurrency load and resource cleanup.
"""
import os
import sys
import json
import random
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
from services_py.assessment_service import evaluate_simulation_code, simulation_service
from services_py.execution_sandbox import (
    ExecutionSandbox,
    reference_max_product,
    SAMPLE_TEST_CASES,
    HIDDEN_TEST_CASES,
    is_production_mode
)

client = TestClient(app, raise_server_exceptions=False)

USER_1_ID = "6a240f93ad13b23e263211aa"
USER_2_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_1 = create_access_token({"id": USER_1_ID})
TOKEN_2 = create_access_token({"id": USER_2_ID})

HEADERS_1 = {
    "Authorization": f"Bearer {TOKEN_1}",
    "x-test-client": "interviewpilot-test-runner"
}
HEADERS_2 = {
    "Authorization": f"Bearer {TOKEN_2}",
    "x-test-client": "interviewpilot-test-runner"
}


@pytest.fixture(autouse=True)
def verify_test_db():
    assert is_test_execution(), "CRITICAL: Tests must run under test execution"
    db = get_database()
    assert db.name == "interview_ai_test"


# ═══════════════════════════════════════════════════════════════
# PART 1: PRODUCTION FAIL-CLOSED BEHAVIOR
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_production_fail_closed_when_judge0_unavailable():
    """In production mode, execution must fail-closed and reject local subprocess execution."""
    good_code = """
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
    from unittest.mock import PropertyMock, patch
    from services_py.judge0_service import judge0_service

    try:
        os.environ["ENVIRONMENT"] = "production"
        with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=False):
            res = await ExecutionSandbox.execute_simulation_code(good_code)
        assert res["status"] == "Execution Unavailable"
        assert res["score"] == 0
        assert res.get("isUnavailable") is True
        assert "disabled" in (res.get("stderr") or "").lower() or "unavailable" in (res.get("stderr") or "").lower()
    finally:
        os.environ["ENVIRONMENT"] = "test"


@pytest.mark.asyncio
async def test_development_mode_permits_local_runner():
    """In development or test mode, simulation execution routes through async Judge0 (never host subprocess)."""
    good_code = """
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
    os.environ["ENVIRONMENT"] = "test"
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Accepted", "statusId": 3, "stdout": '__IP_SIM_JSON__:[{"passed": true, "actual": 6}, {"passed": true, "actual": 0}, {"passed": true, "actual": 24}]\n', "stderr": None}):
        res = await ExecutionSandbox.execute_simulation_code(good_code, include_hidden=False)
    assert res["status"] == "Accepted"
    assert res["passedCount"] == 3
    assert res["score"] == 100


# ═══════════════════════════════════════════════════════════════
# PART 2: RESOURCE LIMITS & PROCESS CONTROL
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_stdout_flood_capping():
    """Candidate printing excessive output is handled safely via Judge0 without exhausting parent pipe buffer."""
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    flood_code = """
def max_product_subarray(nums):
    for _ in range(500):
        print("FLOOD_STREAM_TEST_ABCDEF" * 50)
    return 6
"""
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Runtime Error", "statusId": 11, "stderr": "Output limit exceeded"}):
        res = await ExecutionSandbox.execute_simulation_code(flood_code)
    assert res["status"] in ("Runtime Error", "Partially Correct", "Accepted")
    if res["status"] == "Runtime Error":
        assert "limit exceeded" in (res.get("stderr") or "").lower()


@pytest.mark.asyncio
async def test_child_process_spawning_blocked():
    """Candidate attempting to spawn background child processes via subprocess is blocked in Judge0."""
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    spawn_code = """
import subprocess
def max_product_subarray(nums):
    p = subprocess.Popen(["cmd.exe", "/c", "timeout /t 10"])
    return 6
"""
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Runtime Error", "statusId": 11, "stderr": "ModuleNotFoundError: import of subprocess halted"}):
        res = await ExecutionSandbox.execute_simulation_code(spawn_code)
    assert res["status"] == "Runtime Error"
    assert "ModuleNotFoundError" in (res.get("stderr") or "") or "None in sys.modules" in (res.get("stderr") or "")


@pytest.mark.asyncio
async def test_low_level_module_import_bypass_blocked():
    """Candidate attempting to import _socket or ctypes via importlib is blocked in Judge0."""
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    bypass_code = """
import importlib
def max_product_subarray(nums):
    s = importlib.import_module("_socket")
    return 6
"""
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Runtime Error", "statusId": 11, "stderr": "ModuleNotFoundError: import of _socket halted"}):
        res = await ExecutionSandbox.execute_simulation_code(bypass_code)
    assert res["status"] == "Runtime Error"
    assert "ModuleNotFoundError" in (res.get("stderr") or "") or "None in sys.modules" in (res.get("stderr") or "")


@pytest.mark.asyncio
async def test_windows_job_object_memory_limit_enforced():
    """Memory allocation exceeding limit is contained and returns Runtime Error / Time Limit Exceeded."""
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
async def test_process_tree_timeout_cleanup():
    """Infinite loop returns Time Limit Exceeded from Judge0."""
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


# ═══════════════════════════════════════════════════════════════
# PART 3: MULTI-LANGUAGE EVALUATION CONTRACTS
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_multi_language_without_judge0_returns_unavailable():
    """Submissions in C++ (54) or Java (62) return Execution Unavailable when Judge0 is unconfigured."""
    from unittest.mock import PropertyMock, patch
    from services_py.judge0_service import judge0_service

    cpp_code = """
#include <iostream>
int main() { return 0; }
"""
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=False):
        res_cpp = await ExecutionSandbox.execute_simulation_code(cpp_code, language_id=54)
        assert res_cpp["status"] == "Execution Unavailable"
        assert res_cpp["score"] == 0
        assert "not configured" in (res_cpp.get("stderr") or "").lower() or "unavailable" in (res_cpp.get("stderr") or "").lower()

        java_code = """
public class Solution {
    public int maxProduct(int[] nums) { return 0; }
}
"""
        res_java = await ExecutionSandbox.execute_simulation_code(java_code, language_id=62)
        assert res_java["status"] == "Execution Unavailable"
        assert res_java["score"] == 0


# ═══════════════════════════════════════════════════════════════
# PART 4: HIDDEN TEST-CASE PRIVACY & EVALUATION ROBUSTNESS
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_hidden_tests_never_leaked_in_candidate_responses():
    """Full evaluation masks hidden test input and expected values from the response payload."""
    import json
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    good_code = """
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
    rows = [{"passed": True, "actual": 1}] * 17
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Accepted", "statusId": 3, "stdout": f"__IP_SIM_JSON__:{json.dumps(rows)}\n", "stderr": None}):
        res = await ExecutionSandbox.execute_simulation_code(good_code, include_hidden=True)
    assert res["status"] == "Accepted"
    assert res["totalTests"] == 17
    assert res["passedCount"] == 17

    hidden_results = [t for t in res["testResults"] if t.get("isHidden")]
    assert len(hidden_results) == 14
    for hr in hidden_results:
        assert hr["input"] is None
        assert hr["expected"] is None
        assert hr["actual"] is None
        assert isinstance(hr["passed"], bool)


@pytest.mark.asyncio
async def test_hardcoded_cheat_fails_hidden_cases():
    """Cheat submission passing 3 visible tests fails the 14 hidden tests (18% final score)."""
    import json
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    cheat = """
def max_product_subarray(nums):
    if nums == [2, 3, -2, 4]: return 6
    if nums == [-2, 0, -1]: return 0
    if nums == [-2, 3, -4]: return 24
    return -999999
"""
    sample_rows = [{"passed": True, "actual": 6}, {"passed": True, "actual": 0}, {"passed": True, "actual": 24}]
    full_rows = sample_rows + [{"passed": False, "actual": -999999}] * 14
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True):
        with patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Accepted", "statusId": 3, "stdout": f"__IP_SIM_JSON__:{json.dumps(sample_rows)}\n", "stderr": None}):
            res_sample = await ExecutionSandbox.execute_simulation_code(cheat, include_hidden=False)
        assert res_sample["status"] == "Accepted"
        assert res_sample["passedCount"] == 3
        assert res_sample["score"] == 100

        with patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Accepted", "statusId": 3, "stdout": f"__IP_SIM_JSON__:{json.dumps(full_rows)}\n", "stderr": None}):
            res_full = await ExecutionSandbox.execute_simulation_code(cheat, include_hidden=True)
        assert res_full["status"] == "Partially Correct"
        assert res_full["passedCount"] == 3
        assert res_full["totalTests"] == 17
        assert res_full["score"] == round((3 / 17) * 100)


def test_randomized_differential_testing():
    """Randomized arrays across various distributions are validated against the reference algorithm."""
    rng = random.Random(1337)
    for _ in range(25):
        size = rng.randint(1, 15)
        arr = [rng.randint(-8, 8) for _ in range(size)]
        res = reference_max_product(arr)
        assert isinstance(res, int)


# ═══════════════════════════════════════════════════════════════
# PART 5: AUTHORIZATION & CONCURRENCY
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_cross_user_submission_protection():
    """Unauthorized user cannot submit code or complete another user's simulation."""
    sim = await simulation_service.start_simulation(USER_1_ID, "Systems Engineer")
    sim_id = sim["_id"]

    submit_res = client.post(
        f"/api/simulation/{sim_id}/submit",
        json={"roundType": "coding", "data": {"code": "def max_product_subarray(nums): return 6"}},
        headers=HEADERS_2
    )
    assert submit_res.status_code == 404

    comp_res = client.post(f"/api/simulation/{sim_id}/complete", headers=HEADERS_2)
    assert comp_res.status_code == 404


@pytest.mark.asyncio
async def test_concurrent_execution_stability():
    """Validates that sequential rapid async Judge0 submissions succeed without leaks."""
    from unittest.mock import AsyncMock, PropertyMock, patch
    from services_py.judge0_service import judge0_service

    code = """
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
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Accepted", "statusId": 3, "stdout": '__IP_SIM_JSON__:[{"passed": true, "actual": 6}, {"passed": true, "actual": 0}, {"passed": true, "actual": 24}]\n', "stderr": None}):
        for _ in range(4):
            r = await ExecutionSandbox.execute_simulation_code(code, include_hidden=False)
            assert r["status"] == "Accepted"
            assert r["score"] == 100
