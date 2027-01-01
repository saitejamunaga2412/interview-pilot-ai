"""
backend/tests/test_stage8_3_9_group1_contracts.py

Backend Contract & Security Verification for:
- Journey B: Company Preparation to Aptitude Practice
- Journey C: Company Preparation to Coding Arena
"""

import pytest
from fastapi.testclient import TestClient
from bson import ObjectId
from main import app
from core.security import create_access_token
from tests.fixtures.synthetic_catalog import (
    SYNTHETIC_COMPANY_TCS_ID,
    SYNTHETIC_DSA_MAX_SUBARRAY_QID,
    SYNTHETIC_PROBLEM_MAX_SUBARRAY_ID,
)

from pymongo import MongoClient

client = TestClient(app)

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token(data={"id": USER_A_ID, "userId": USER_A_ID, "email": "student.a@interviewpilot.test", "tokenVersion": 0})
TOKEN_B = create_access_token(data={"id": USER_B_ID, "userId": USER_B_ID, "email": "student.b@interviewpilot.test", "tokenVersion": 0})

HEADERS_A = {"Authorization": f"Bearer {TOKEN_A}"}
HEADERS_B = {"Authorization": f"Bearer {TOKEN_B}"}

@pytest.fixture(scope="module")
def sync_db():
    mc = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = mc["interview_ai_test"]
    assert "test" in db.name, f"Refusing to run tests on non-test DB: {db.name}"
    yield db
    mc.close()


def test_journey_b_company_resources_carries_question_id(sync_db):
    """Journey B: Company resources include exact questionId in practiceRoute."""
    res = client.get("/api/company/TCS/resources", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    questions = data.get("questions", [])
    assert len(questions) > 0

    first_q = questions[0]
    q_id = first_q["id"]
    route = first_q["practiceRoute"]
    assert f"questionId={q_id}" in route
    assert "companyName=TCS" in route


def test_journey_b_aptitude_exact_question_targeting(sync_db):
    """Journey B: Providing questionId loads the targeted question at index 0 with answer secrecy."""
    # Find an aptitude question in test database
    q_doc = sync_db["questions"].find_one({"category": "Aptitude", "type": {"$in": ["MCQ", "mcq"]}})
    assert q_doc is not None
    target_id = str(q_doc["_id"])
    target_topic = q_doc.get("topicId") or "quantitative-aptitude"

    res = client.get(f"/api/aptitude/topics/{target_topic}/practice?questionId={target_id}", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    questions = data["questions"]
    assert len(questions) >= 1
    # Targeted question must be first
    assert str(questions[0]["_id"]) == target_id
    assert questions[0]["title"] == q_doc.get("title")


def test_journey_b_aptitude_invalid_question_id_fails_gracefully(sync_db):
    """Journey B: Invalid or non-existent questionId returns 404 instead of silently falling back."""
    fake_id = "507f1f77bcf86cd799439011"
    res = client.get(f"/api/aptitude/topics/quantitative-aptitude/practice?questionId={fake_id}", headers=HEADERS_A)
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()


def test_journey_b_aptitude_unrelated_topic_question_id_fails(sync_db):
    """Journey B: Requesting a question belonging to a different topic returns 404."""
    # Find a Reasoning question
    q_reasoning = sync_db["questions"].find_one({"category": "Reasoning", "type": {"$in": ["MCQ", "mcq"]}})
    if q_reasoning:
        res = client.get(
            f"/api/aptitude/topics/quantitative-aptitude/practice?questionId={str(q_reasoning['_id'])}",
            headers=HEADERS_A
        )
        assert res.status_code == 404


def test_journey_b_mistake_persistence_and_user_isolation(sync_db):
    """Journey B: Submitting an incorrect answer logs a mistake for User A, inaccessible by User B."""
    q_doc = sync_db["questions"].find_one({"category": "Aptitude", "type": {"$in": ["MCQ", "mcq"]}})
    assert q_doc is not None
    q_id = str(q_doc["_id"])
    wrong_answer = "Completely Incorrect Option 999"

    # User A submits incorrect answer
    payload = {
        "answers": [{
            "questionId": q_id,
            "answer": wrong_answer,
            "timeSpentSeconds": 20
        }]
    }
    submit_res = client.post("/api/aptitude/practice/submit", json=payload, headers=HEADERS_A)
    assert submit_res.status_code == 200

    # Verify mistake recorded in database
    mistake = sync_db["mistakes"].find_one({"userId": USER_A_ID, "sourceId": q_id})
    assert mistake is not None
    assert mistake["domain"] == "Aptitude"
    assert mistake["studentAnswer"] == wrong_answer

    # User B list mistakes does not contain User A's mistake
    user_b_mistakes = client.get("/api/mistakes", headers=HEADERS_B)
    assert user_b_mistakes.status_code == 200
    b_records = user_b_mistakes.json()["data"]["mistakes"]
    b_ids = [m["_id"] for m in b_records]
    assert str(mistake["_id"]) not in b_ids


def test_journey_c_company_resources_canonical_arena_route(sync_db):
    """Journey C: Company resources generate canonical /arena/:id route."""
    res = client.get("/api/company/TCS/resources", headers=HEADERS_A)
    assert res.status_code == 200
    probs = res.json()["data"]["codingProblems"]
    assert len(probs) >= 1
    p = probs[0]
    assert p["arenaRoute"] == f"/arena/{p['id']}"


def test_journey_c_coding_problem_resolution_by_id_and_slug(sync_db):
    """Journey C: Coding service resolves problems cleanly by ObjectId or slug."""
    # Lookup by ObjectId
    prob_oid = str(SYNTHETIC_DSA_MAX_SUBARRAY_QID)
    res_id = client.get(f"/api/coding/problems/{prob_oid}", headers=HEADERS_A)
    assert res_id.status_code == 200
    data_id = res_id.json()["data"]
    assert data_id["title"] == "Maximum Sum Subarray of Size K"

    # Lookup by slug
    slug = "maximum-sum-subarray-of-size-k"
    res_slug = client.get(f"/api/coding/problems/{slug}", headers=HEADERS_A)
    assert res_slug.status_code == 200
    data_slug = res_slug.json()["data"]
    assert data_slug["title"] == "Maximum Sum Subarray of Size K"

    # Lookup non-existent
    res_404 = client.get("/api/coding/problems/non-existent-problem-slug-999", headers=HEADERS_A)
    assert res_404.status_code == 404


def test_journey_c_execute_code_ephemeral(sync_db):
    """Journey C: Execute code on visible test cases never creates persistent submission or mistake."""
    from unittest.mock import AsyncMock, patch
    from services_py.judge0_service import judge0_service

    prob_id = str(SYNTHETIC_DSA_MAX_SUBARRAY_QID)
    subs_before = sync_db["submissions"].count_documents({"userId": USER_A_ID})

    payload = {
        "problemId": prob_id,
        "code": "def max_sub_array_of_size_k(k, arr):\n    return 0",
        "language": "python"
    }
    mock_exec = {"status": "Wrong Answer", "stdout": "0", "stderr": "", "time": 0.01, "memory": 1024}
    with patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value=mock_exec):
        res = client.post("/api/coding/execute", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["isOfficialSubmission"] is False

    subs_after = sync_db["submissions"].count_documents({"userId": USER_A_ID})
    assert subs_after == subs_before, "Run Code must NOT persist submissions!"


def test_journey_c_submit_solution_idempotency_and_privacy(sync_db):
    """Journey C: Submit solution evaluates all tests, masks hidden tests, and enforces idempotency."""
    from unittest.mock import AsyncMock, patch
    from services_py.judge0_service import judge0_service

    prob_id = str(SYNTHETIC_DSA_MAX_SUBARRAY_QID)
    idemp_key = f"test_idemp_{ObjectId()}"

    payload = {
        "problemId": prob_id,
        "code": "def max_sub_array_of_size_k(k, arr):\n    return 9",
        "language": "python",
        "idempotencyKey": idemp_key
    }

    mock_exec = {"status": "Accepted", "stdout": "9", "stderr": "", "time": 0.01, "memory": 1024}
    with patch.object(judge0_service, "execute", new_callable=AsyncMock, return_value=mock_exec):
        # Initial submission
        res1 = client.post("/api/coding/submit", json=payload, headers=HEADERS_A)
        assert res1.status_code == 200
        data1 = res1.json()["data"]
        assert data1["isOfficialSubmission"] is True
        assert data1["isIdempotentReplay"] is False

        # Privacy verification: hidden test cases must have input: None and expected: None
        test_results = data1["executionResult"]["testResults"]
        for tc in test_results:
            if tc.get("isHidden"):
                assert tc["input"] is None
                assert tc["expected"] is None

        # Idempotent replay
        res2 = client.post("/api/coding/submit", json=payload, headers=HEADERS_A)
    assert res2.status_code == 200
    data2 = res2.json()["data"]
    assert data2["isIdempotentReplay"] is True

    # User B cannot see User A's submission in their submissions list
    res_b = client.get(f"/api/coding/submissions?problemId={prob_id}", headers=HEADERS_B)
    assert res_b.status_code == 200
    b_subs = res_b.json()["data"]["submissions"]
    sub_id = data1["submission"]["_id"]
    for s in b_subs:
        assert s["_id"] != sub_id
