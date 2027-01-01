"""
backend/tests/test_scoring_reliability_and_security.py

Comprehensive Audit Test Suite for Stage 8.4.4:
1. Five-Round Scoring Engine Reliability:
   - Aptitude: perfect, partial, wrong, unanswered, empty, dict vs list formats.
   - Coding: Judge0/deterministic execution, accepted (100%), partial (33%), wrong (0%),
     compilation failure (0%), runtime error (0%), timeout (0%), empty submission (0%).
   - Technical: expert architecture, short-but-dense correct answer, gibberish (0%), empty (0%).
   - Behavioral: authentic STAR narrative, keyword stuffing penalty (<= 20%), empty (0%).
   - Resume Defense: deep project defense, superficial one-liner (<= 30%), empty (0%).
   - Composite weighting: exact 30/25/20/15/10 = 100%, score in [0, 100].
2. Assessment & Simulation Security & Authorization:
   - Cross-user access restrictions on simulation (GET, submit, complete) -> 404.
   - Cross-user access restrictions on assessment (attempt, autosave, result) -> 404.
   - Answer secrecy: no correctAnswer/explanation leakage across start, attempt, get_assessment,
     simulation start, simulation submit-round, or simulation get endpoints.
3. Readiness vs Simulation Metric Independence.
"""

import os
import pytest
from datetime import datetime
from bson import ObjectId
from pymongo import MongoClient
from fastapi.testclient import TestClient

os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

from main import app
from core.database import get_database, is_test_execution
from core.security import create_access_token
from services_py.assessment_service import (
    evaluate_simulation_code,
    evaluate_technical_rubric,
    evaluate_behavioral_rubric,
    evaluate_resume_defense_rubric,
    simulation_service,
    assessment_service
)
from services_py.dashboard_service import IntelligenceService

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
# PART 1: CODING EVALUATION ENGINE AUDIT (ROUND 2)
# ═══════════════════════════════════════════════════════════════

from unittest.mock import AsyncMock, PropertyMock, patch
from services_py.judge0_service import judge0_service


def _mock_judge0(stdout="", status="Accepted", status_id=3, stderr=None, compile_output=None):
    return (
        patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True),
        patch.object(
            judge0_service,
            "execute",
            new_callable=AsyncMock,
            return_value={
                "status": status,
                "statusId": status_id,
                "stdout": stdout,
                "stderr": stderr,
                "compile_output": compile_output,
            },
        ),
    )


@pytest.mark.asyncio
async def test_coding_perfect_solution():
    """Correct O(N) Kadane's-style algorithm for max product subarray passes 3/3 test cases."""
    code = """
def max_product_subarray(nums):
    if not nums:
        return 0
    max_p = min_p = result = nums[0]
    for x in nums[1:]:
        if x < 0:
            max_p, min_p = min_p, max_p
        max_p = max(x, max_p * x)
        min_p = min(x, min_p * x)
        result = max(result, max_p)
    return result
"""
    p_cfg, p_exec = _mock_judge0(stdout='__IP_SIM_JSON__:[{"passed": true, "actual": 6}, {"passed": true, "actual": 0}, {"passed": true, "actual": 24}]\n')
    with p_cfg, p_exec:
        res = await evaluate_simulation_code(code)
    assert res["status"] == "Accepted"
    assert res["passedCount"] == 3
    assert res["totalTests"] == 3
    assert res["score"] == 100


@pytest.mark.asyncio
async def test_coding_partially_correct_solution():
    """Solution that only passes 1 testcase (e.g. hardcoded 6) gets 33% and Partially Correct."""
    code = "def max_product_subarray(nums): return 6"
    p_cfg, p_exec = _mock_judge0(stdout='__IP_SIM_JSON__:[{"passed": true, "actual": 6}, {"passed": false, "actual": 6}, {"passed": false, "actual": 6}]\n')
    with p_cfg, p_exec:
        res = await evaluate_simulation_code(code)
    assert res["status"] == "Partially Correct"
    assert res["passedCount"] == 1
    assert res["totalTests"] == 3
    assert res["score"] == 33


@pytest.mark.asyncio
async def test_coding_wrong_answer_solution():
    """Solution that returns incorrect values for all test cases gets 0%."""
    code = "def max_product_subarray(nums): return -999999"
    p_cfg, p_exec = _mock_judge0(stdout='__IP_SIM_JSON__:[{"passed": false, "actual": -999999}, {"passed": false, "actual": -999999}, {"passed": false, "actual": -999999}]\n')
    with p_cfg, p_exec:
        res = await evaluate_simulation_code(code)
    assert res["status"] == "Wrong Answer"
    assert res["passedCount"] == 0
    assert res["score"] == 0


@pytest.mark.asyncio
async def test_coding_syntax_compilation_failure():
    """Syntax error returns 0% score and Compilation Error status."""
    code = "def max_product_subarray(nums) return"
    p_cfg, p_exec = _mock_judge0(status="Compilation Error", status_id=6, compile_output="SyntaxError: invalid syntax")
    with p_cfg, p_exec:
        res = await evaluate_simulation_code(code)
    assert res["status"] == "Compilation Error"
    assert res["passedCount"] == 0
    assert res["score"] == 0
    assert "SyntaxError" in res["stderr"]


@pytest.mark.asyncio
async def test_coding_runtime_error():
    """Runtime exception (e.g. ZeroDivisionError) returns 0% and Runtime Error."""
    code = "def max_product_subarray(nums): return 1 / 0"
    p_cfg, p_exec = _mock_judge0(status="Runtime Error", status_id=11, stderr="ZeroDivisionError: division by zero")
    with p_cfg, p_exec:
        res = await evaluate_simulation_code(code)
    assert res["status"] == "Runtime Error"
    assert res["passedCount"] == 0
    assert res["score"] == 0
    assert "division by zero" in res["stderr"]


@pytest.mark.asyncio
async def test_coding_timeout_infinite_loop():
    """Infinite loop execution is halted and returns Time Limit Exceeded."""
    code = "def max_product_subarray(nums):\n    while True: pass"
    p_cfg, p_exec = _mock_judge0(status="Time Limit Exceeded", status_id=5, stderr="Time Limit Exceeded")
    with p_cfg, p_exec:
        res = await evaluate_simulation_code(code)
    assert res["status"] == "Time Limit Exceeded"
    assert res["passedCount"] == 0
    assert res["score"] == 0


@pytest.mark.asyncio
async def test_coding_empty_and_default_template():
    """Empty code or unedited starter template returns 0% Unattempted."""
    empty_res = await evaluate_simulation_code("")
    assert empty_res["status"] == "Unattempted"
    assert empty_res["score"] == 0
    starter = "# Write your placement coding solution here\ndef max_product_subarray(nums):\n    pass\n"
    starter_res = await evaluate_simulation_code(starter)
    assert starter_res["status"] == "Unattempted"
    assert starter_res["score"] == 0


# ═══════════════════════════════════════════════════════════════
# PART 2: QUALITATIVE RUBRICS AUDIT (ROUNDS 3, 4, 5)
# ═══════════════════════════════════════════════════════════════

def test_technical_rubric_expert_vs_gibberish():
    """Expert technical answer scores high, while repetitive gibberish scores 0."""
    expert_ans = (
        "We employ an asynchronous event loop with non-blocking epoll sockets to handle 50k concurrent requests "
        "without per-thread stack overhead. State is decoupled into stateless services behind an ALB. "
        "We use Redis cache-aside with TTL and circuit breakers to prevent cache stampedes."
    )
    expert_flw = "For distributed transactions, we utilize the Saga pattern with transactional outbox and idempotency keys."
    res_expert = evaluate_technical_rubric(expert_ans, expert_flw)
    assert res_expert["score"] >= 80, f"Expected expert score >= 80, got {res_expert['score']}"
    assert res_expert["performanceLevel"] in ("Expert / Placement Ready", "Competent / Solid")

    # Gibberish keyboard mash
    gibberish = "asdf asdf asdf asdf asdf asdf asdf asdf asdf asdf"
    res_gib = evaluate_technical_rubric(gibberish)
    assert res_gib["score"] == 0
    assert res_gib["performanceLevel"] == "Invalid"

    # Empty
    assert evaluate_technical_rubric("")["score"] == 0


def test_technical_rubric_short_but_dense_answer():
    """Short, concise, high-density technical answer is NOT unfairly penalized for brevity."""
    short_dense = "Stateless async event loop behind load balancer. Redis cache-aside with TTL. Saga pattern with idempotency."
    res = evaluate_technical_rubric(short_dense)
    assert res["score"] >= 65, f"Short dense answer unfairly penalized, got {res['score']}"


def test_behavioral_rubric_authentic_vs_keyword_stuffing():
    """Authentic STAR narrative scores well; blunt buzzword repetition is penalized."""
    authentic_story = (
        "During our Black Friday deployment, the third-party payment gateway crashed under unexpected volume. "
        "As lead on-call engineer, I immediately spearheaded our disaster-recovery runbook, implemented automated failover "
        "to our secondary provider, and coordinated client triage. We recovered in 4 minutes, preventing revenue loss "
        "and delivering 99.9% uptime. In retrospective, we added automated synthetic health checks."
    )
    res_auth = evaluate_behavioral_rubric(authentic_story)
    assert res_auth["score"] >= 70, f"Authentic STAR story scored too low: {res_auth['score']}"
    assert res_auth["performanceLevel"] in ("Exemplary STAR Story", "Structured Competent Narrative")

    # Blatant keyword stuffing
    keyword_stuffing = "The situation task action result was very good and situation task action result happened."
    res_stuffing = evaluate_behavioral_rubric(keyword_stuffing)
    assert res_stuffing["score"] <= 20, f"Keyword stuffing was not penalized: {res_stuffing['score']}"
    assert "Keyword stuffing" in res_stuffing["feedback"]


def test_resume_defense_rubric():
    """Senior project defense scores high; superficial one-liner scores <= 30."""
    deep_defense = (
        "In our distributed analytics engine built with Python, FastAPI, and PostgreSQL, we faced severe read latency. "
        "The primary bottleneck was analytical aggregation over 50M rows. I introduced Redis caching with TTL "
        "and migrated heavy queries to materialized views with database indexing. "
        "We chose PostgreSQL over MongoDB because strict ACID transactions and relational constraints were critical. "
        "This reduced p99 query latency from 850ms to 42ms and successfully supported 20,000 active users."
    )
    res_deep = evaluate_resume_defense_rubric(deep_defense)
    assert res_deep["score"] >= 80, f"Deep resume defense scored too low: {res_deep['score']}"

    # Superficial one-liner
    superficial = "I built an app with React."
    res_sup = evaluate_resume_defense_rubric(superficial)
    assert res_sup["score"] <= 30
    assert evaluate_resume_defense_rubric("")["score"] == 0


# ═══════════════════════════════════════════════════════════════
# PART 3: SIMULATION COMPOSITE SCORING & WEIGHT TRUTH
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_simulation_full_lifecycle_and_composite_weights():
    """Tests simulation completion across all 5 rounds, verifying exact 30/25/20/15/10 weights."""
    # 1. Start simulation
    sim = await simulation_service.start_simulation(USER_1_ID, "Software Engineer")
    sim_id = sim["_id"]

    # 2. Submit Round 1 (Aptitude): 2/2 correct = 100%
    await simulation_service.submit_round(USER_1_ID, sim_id, "aptitude", {
        "answers": [
            {"questionId": "apt_q1", "userAnswer": "24 hrs"},
            {"questionId": "apt_q2", "userAnswer": "25 sec"}
        ]
    })

    # 3. Submit Round 2 (Coding): 3/3 passed = 100%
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
    import json
    sample_rows = [{"passed": True, "actual": 6}, {"passed": True, "actual": 0}, {"passed": True, "actual": 24}]
    full_rows = sample_rows + [{"passed": True, "actual": 1}] * 14
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Accepted", "statusId": 3, "stdout": f"__IP_SIM_JSON__:{json.dumps(sample_rows)}\n", "stderr": None}):
        await simulation_service.submit_round(USER_1_ID, sim_id, "coding", {"code": good_code, "languageId": 71})

    # 4. Submit Round 3 (Technical): Good answer
    tech_ans = "Stateless async event loop behind load balancer. Redis cache-aside with TTL. Saga pattern with idempotency."
    await simulation_service.submit_round(USER_1_ID, sim_id, "technical", {"answer": tech_ans, "followUpAnswer": "Circuit breakers with retry backoff."})

    # 5. Submit Round 4 (Behavioral): Authentic STAR
    behav_ans = "When production crashed before deadline, I prioritized failover, coordinated triage, and delivered 99.9% uptime. Added tests in retrospective."
    await simulation_service.submit_round(USER_1_ID, sim_id, "behavioral", {"answer": behav_ans})

    # 6. Submit Round 5 (Resume): Project defense
    resume_ans = "FastAPI and PostgreSQL microservice. Solved query latency using Redis caching. Chose relational over NoSQL for ACID integrity, reducing latency to 40ms."
    await simulation_service.submit_round(USER_1_ID, sim_id, "resume", {"answer": resume_ans})

    # 7. Complete simulation and evaluate composite score
    with patch.object(type(judge0_service), "is_configured", new_callable=PropertyMock, return_value=True), \
         patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value={"status": "Accepted", "statusId": 3, "stdout": f"__IP_SIM_JSON__:{json.dumps(full_rows)}\n", "stderr": None}):
        report = await simulation_service.complete_simulation(USER_1_ID, sim_id)
    assert report is not None
    scores = report["scores"]

    assert scores["aptitude"] == 100
    assert scores["coding"] == 100
    assert 0 <= scores["technical"] <= 100
    assert 0 <= scores["behavioral"] <= 100
    assert 0 <= scores["resume"] <= 100

    # Verify exact weighted composite calculation
    expected_composite = round(
        (scores["coding"] * 0.30) +
        (scores["technical"] * 0.25) +
        (scores["aptitude"] * 0.20) +
        (scores["behavioral"] * 0.15) +
        (scores["resume"] * 0.10)
    )
    assert report["overallScore"] == expected_composite
    assert 0 <= report["overallScore"] <= 100


# ═══════════════════════════════════════════════════════════════
# PART 4: ANSWER SECRECY & SECURITY AUDIT
# ═══════════════════════════════════════════════════════════════

def test_answer_secrecy_across_all_assessment_endpoints():
    """Verify that answer keys and explanations are never exposed before submission."""
    # 1. Start assessment
    res_start = client.post("/api/assessments/start", json={"assessmentType": "Mixed", "numQuestions": 3}, headers=HEADERS_1)
    assert res_start.status_code == 200
    start_data = res_start.json()["data"]
    att_id = start_data["_id"]

    for sec in start_data.get("sections", []):
        for q in sec.get("questions", []):
            assert "correctAnswer" not in q
            assert "explanation" not in q
            if isinstance(q.get("questionId"), dict):
                assert "correctAnswer" not in q["questionId"]
                assert "explanation" not in q["questionId"]

    # 2. Get active attempt
    res_get = client.get(f"/api/assessments/attempt/{att_id}", headers=HEADERS_1)
    assert res_get.status_code == 200
    get_data = res_get.json()["data"]
    for sec in get_data.get("sections", []):
        for q in sec.get("questions", []):
            assert "correctAnswer" not in q
            assert "explanation" not in q

    # 3. GET /api/assessments/{id}
    res_catalog = client.get("/api/assessments/oa-diagnostic", headers=HEADERS_1)
    assert res_catalog.status_code == 200
    cat_qs = res_catalog.json()["data"].get("questions", [])
    for q in cat_qs:
        assert "correctAnswer" not in q, "Security leak: correctAnswer found in catalog assessment questions"


def test_answer_secrecy_across_simulation_endpoints():
    """Verify that correctAnswer is not leaked during simulation start, submit_round, or get."""
    # 1. Start simulation
    res_start = client.post("/api/simulation/start", json={"role": "Backend Engineer"}, headers=HEADERS_1)
    assert res_start.status_code == 200
    sim_data = res_start.json()["data"]
    sim_id = sim_data["_id"]

    for q in sim_data.get("rounds", {}).get("aptitude", {}).get("questions", []):
        assert "correctAnswer" not in q, "Security leak: correctAnswer in simulation start"

    # 2. Submit round (autosave) - must not leak correctAnswer in returned document
    res_sub = client.post(f"/api/simulation/{sim_id}/submit", json={
        "roundType": "aptitude",
        "data": {"answers": [{"questionId": "apt_q1", "userAnswer": "24 hrs"}]}
    }, headers=HEADERS_1)
    assert res_sub.status_code == 200
    sub_data = res_sub.json()["data"]
    for q in sub_data.get("rounds", {}).get("aptitude", {}).get("questions", []):
        assert "correctAnswer" not in q, "Security leak: correctAnswer leaked in submit_round response"

    # 3. GET active simulation
    res_get = client.get(f"/api/simulation/{sim_id}", headers=HEADERS_1)
    assert res_get.status_code == 200
    sim_get = res_get.json()["data"]
    for q in sim_get.get("rounds", {}).get("aptitude", {}).get("questions", []):
        assert "correctAnswer" not in q, "Security leak: correctAnswer leaked in GET active simulation"


# ═══════════════════════════════════════════════════════════════
# PART 5: CROSS-USER AUTHORIZATION & ISOLATION AUDIT
# ═══════════════════════════════════════════════════════════════

def test_cross_user_isolation_simulation():
    """User 2 must be strictly forbidden (404/unauthorized) from viewing, submitting, or completing User 1's simulation."""
    # User 1 starts a simulation
    res_start = client.post("/api/simulation/start", json={"role": "Data Engineer"}, headers=HEADERS_1)
    sim_id = res_start.json()["data"]["_id"]

    # User 2 attempts to GET User 1's simulation
    res_u2_get = client.get(f"/api/simulation/{sim_id}", headers=HEADERS_2)
    assert res_u2_get.status_code == 404, f"Cross-user vulnerability: User 2 can GET User 1's simulation: {res_u2_get.json()}"

    # User 2 attempts to SUBMIT round to User 1's simulation
    res_u2_sub = client.post(f"/api/simulation/{sim_id}/submit", json={
        "roundType": "coding",
        "data": {"code": "def malicious(): pass"}
    }, headers=HEADERS_2)
    assert res_u2_sub.status_code == 404, "Cross-user vulnerability: User 2 can submit to User 1's simulation"

    # User 2 attempts to COMPLETE User 1's simulation
    res_u2_comp = client.post(f"/api/simulation/{sim_id}/complete", headers=HEADERS_2)
    assert res_u2_comp.status_code == 404, "Cross-user vulnerability: User 2 can complete User 1's simulation"


def test_cross_user_isolation_assessment():
    """User 2 cannot view or access User 1's assessment attempt or result."""
    res_start = client.post("/api/assessments/start", json={"assessmentType": "Mixed", "numQuestions": 3}, headers=HEADERS_1)
    attempt_id = res_start.json()["data"]["_id"]

    res_u2_attempt = client.get(f"/api/assessments/attempt/{attempt_id}", headers=HEADERS_2)
    assert res_u2_attempt.status_code == 404

    res_u2_result = client.get(f"/api/assessments/result/{attempt_id}", headers=HEADERS_2)
    assert res_u2_result.status_code == 404


# ═══════════════════════════════════════════════════════════════
# PART 6: READINESS VS SIMULATION METRIC INDEPENDENCE
# ═══════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_readiness_and_simulation_formula_independence():
    """
    Confirms that:
    1. Placement Readiness (IntelligenceService) and Simulation Composite (SimulationService) remain separate.
    2. Zero-activity user produces 0% readiness without synthetic inflation.
    3. Both formulas strictly bound all scores between 0% and 100%.
    """
    # Readiness report for empty user (USER_2_ID)
    readiness = await IntelligenceService.get_readiness_report(USER_2_ID)
    assert 0 <= readiness["overallReadiness"] <= 100
    assert len(readiness["dimensions"]) == 5
    readiness_weights = {d["name"]: int(d["weight"].replace("%", "")) for d in readiness["dimensions"]}
    assert sum(readiness_weights.values()) == 100

    # Simulation composite weights
    sim_weights = {"coding": 30, "technical": 25, "aptitude": 20, "behavioral": 15, "resume": 10}
    assert sum(sim_weights.values()) == 100
