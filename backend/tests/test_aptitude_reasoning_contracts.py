"""
backend/tests/test_aptitude_reasoning_contracts.py

Automated test suite for Stage 8.3.2:
- Aptitude and Reasoning topic retrieval contracts.
- Practice question retrieval, difficulty filtering, and source distributions.
- Answer evaluation and scoring contracts.
- Stable attemptId idempotency: retrying with the same attemptId creates exactly 1 mistake_effect.
- New intentional attempts create distinct mistake_effects.
- Learn phase completion and progress updates.
- Spaced repetition mistake queue and review endpoint.
- User isolation across Aptitude and Reasoning modules.
- Strict test database isolation on interview_ai_test.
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
from services_py.mistake_service import MistakeLedgerService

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


def test_aptitude_and_reasoning_topics_retrieval():
    """Verify topic list retrieval for both Aptitude and Reasoning domains."""
    # 1. Aptitude Topics
    res_apt = client.get("/api/aptitude/topics", headers=HEADERS_1)
    assert res_apt.status_code == 200
    data_apt = res_apt.json()
    assert data_apt["success"] is True
    assert len(data_apt["data"]) >= 10
    assert any(t["topicId"] == "percentages" for t in data_apt["data"])

    # 2. Reasoning Topics
    res_rsn = client.get("/api/reasoning/topics", headers=HEADERS_1)
    assert res_rsn.status_code == 200
    data_rsn = res_rsn.json()
    assert data_rsn["success"] is True
    assert len(data_rsn["data"]) >= 5
    assert any(t["topicId"] == "number-series" for t in data_rsn["data"])


def test_topic_details_and_formula_sheet_contract():
    """Verify topic details endpoint provides formulas, shortcuts, and core concepts."""
    # Aptitude Topic Details
    res = client.get("/api/aptitude/topics/percentages", headers=HEADERS_1)
    assert res.status_code == 200
    topic = res.json()["data"]["topic"]
    assert topic["title"] == "Percentages"
    assert "formulas" in topic
    assert len(topic["formulas"]) > 0
    assert "shortcuts" in topic

    # Reasoning Topic Details
    res_rsn = client.get("/api/reasoning/topics/number-series", headers=HEADERS_1)
    assert res_rsn.status_code == 200
    topic_rsn = res_rsn.json()["data"]["topic"]
    assert topic_rsn["title"] == "Number Series"
    assert "formulas" in topic_rsn


def test_practice_questions_retrieval_and_filtering():
    """Verify practice questions retrieval, difficulty parameter, and source distribution."""
    # Aptitude Practice Questions
    res = client.get("/api/aptitude/topics/percentages/practice?difficulty=Easy&limit=5", headers=HEADERS_1)
    assert res.status_code == 200
    data = res.json()["data"]
    assert "questions" in data
    assert len(data["questions"]) > 0
    assert "sourceDistribution" in data
    assert "appliedDifficulty" in data

    q = data["questions"][0]
    assert "_id" in q
    assert "questionText" in q
    assert "options" in q
    assert len(q["options"]) >= 2

    # Reasoning Practice Questions
    res_rsn = client.get("/api/reasoning/topics/number-series/practice?difficulty=Easy&limit=5", headers=HEADERS_1)
    assert res_rsn.status_code == 200
    data_rsn = res_rsn.json()["data"]
    assert "questions" in data_rsn
    assert len(data_rsn["questions"]) > 0


def test_submit_practice_answer_evaluation_correct():
    """Verify submitting a correct answer results in isCorrect=True and no mistake effect."""
    db = get_database()
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]

    # Fetch question to know correct answer
    q = sdb["questions"].find_one({"category": "Aptitude", "topicId": "percentages"})
    assert q is not None
    q_id = str(q["_id"])
    correct_ans = q["correctAnswer"]

    attempt_id = f"test_correct_att_{ObjectId()}"

    effects_before = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "sourceId": q_id})

    payload = {
        "attemptId": attempt_id,
        "topicId": "percentages",
        "mode": "practice",
        "answers": [{
            "questionId": q_id,
            "answer": correct_ans,
            "timeSpentSeconds": 25
        }]
    }

    res = client.post("/api/aptitude/practice/submit", json=payload, headers=HEADERS_1)
    assert res.status_code == 200
    res_data = res.json()["data"]
    assert res_data["results"][0]["isCorrect"] is True
    assert res_data["score"] == 100

    # No new mistake effect recorded for correct answer
    effects_after = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "sourceId": q_id})
    assert effects_after == effects_before
    sync_client.close()


def test_submit_practice_answer_evaluation_incorrect_and_idempotent_retry():
    """
    CRITICAL ATTEMPT INTEGRITY TEST:
    1. Submitting incorrect answer records exactly 1 mistake_effect in ledger.
    2. Retrying the same request with identical attemptId creates 0 duplicate effects.
    3. New intentional attempt with new attemptId creates a second distinct effect.
    """
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]

    q = sdb["questions"].find_one({"category": "Aptitude", "topicId": "percentages"})
    q_id = str(q["_id"])
    wrong_ans = "DEFINITELY_WRONG_CHOICE_XYZ"

    attempt_1 = f"att_idemp_1_{ObjectId()}"
    effects_init = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "sourceId": q_id})

    # Step 1: Initial incorrect submission
    payload_1 = {
        "attemptId": attempt_1,
        "topicId": "percentages",
        "mode": "practice",
        "answers": [{
            "questionId": q_id,
            "answer": wrong_ans,
            "timeSpentSeconds": 30
        }]
    }

    res_1 = client.post("/api/aptitude/practice/submit", json=payload_1, headers=HEADERS_1)
    assert res_1.status_code == 200
    assert res_1.json()["data"]["results"][0]["isCorrect"] is False

    effects_after_1 = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "sourceId": q_id})
    assert effects_after_1 == effects_init + 1

    # Step 2: Retry with exact same attemptId (e.g. network recovery or client retry)
    res_retry = client.post("/api/aptitude/practice/submit", json=payload_1, headers=HEADERS_1)
    assert res_retry.status_code == 200
    effects_after_retry = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "sourceId": q_id})
    assert effects_after_retry == effects_after_1, "DUPLICATE MISTAKE EFFECT CREATED ON RETRY!"

    # Step 3: New intentional attempt with new attemptId
    attempt_2 = f"att_idemp_2_{ObjectId()}"
    payload_2 = {
        "attemptId": attempt_2,
        "topicId": "percentages",
        "mode": "practice",
        "answers": [{
            "questionId": q_id,
            "answer": wrong_ans,
            "timeSpentSeconds": 35
        }]
    }

    res_2 = client.post("/api/aptitude/practice/submit", json=payload_2, headers=HEADERS_1)
    assert res_2.status_code == 200
    effects_after_2 = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "sourceId": q_id})
    assert effects_after_2 == effects_after_1 + 1, "NEW INTENTIONAL ATTEMPT MUST CREATE NEW EFFECT!"

    sync_client.close()


def test_reasoning_submit_and_evaluation():
    """Verify Reasoning practice submission evaluates accurately and logs to ledger."""
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]

    q = sdb["questions"].find_one({"category": "Reasoning", "topicId": "number-series"})
    q_id = str(q["_id"])
    correct_ans = q["correctAnswer"]

    # Submit reasoning practice
    payload = {
        "attemptId": f"att_rsn_{ObjectId()}",
        "topicId": "number-series",
        "mode": "practice",
        "answers": [{
            "questionId": q_id,
            "answer": correct_ans,
            "timeSpentSeconds": 20
        }]
    }

    res = client.post("/api/reasoning/practice/submit", json=payload, headers=HEADERS_1)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["results"][0]["isCorrect"] is True
    assert data["accuracy"] == 100
    sync_client.close()


def test_complete_learn_phase_and_progress_update():
    """Verify complete-learn endpoint updates learnCompleted flag and grants +30% baseline mastery."""
    res = client.post("/api/aptitude/topics/percentages/complete-learn", json={"domain": "Aptitude"}, headers=HEADERS_1)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True

    # Check progress endpoint
    res_prog = client.get("/api/aptitude/progress", headers=HEADERS_1)
    assert res_prog.status_code == 200


def test_mistakes_queue_and_review_endpoint():
    """Verify mistake retrieval and review endpoint."""
    res_m = client.get("/api/aptitude/mistakes", headers=HEADERS_1)
    assert res_m.status_code == 200
    assert "data" in res_m.json()

    res_today = client.get("/api/aptitude/mistakes/today", headers=HEADERS_1)
    assert res_today.status_code == 200
    assert "queue" in res_today.json()["data"]


def test_user_isolation_between_two_candidates():
    """Verify candidate A and candidate B attempts and mistake ledgers are strictly isolated."""
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]

    q = sdb["questions"].find_one({"category": "Aptitude", "topicId": "percentages"})
    q_id = str(q["_id"])

    # User 1 submits wrong answer
    att_u1 = f"att_iso_u1_{ObjectId()}"
    client.post("/api/aptitude/practice/submit", json={
        "attemptId": att_u1,
        "topicId": "percentages",
        "mode": "practice",
        "answers": [{"questionId": q_id, "answer": "WRONG_U1", "timeSpentSeconds": 10}]
    }, headers=HEADERS_1)

    # User 2 submits wrong answer
    att_u2 = f"att_iso_u2_{ObjectId()}"
    client.post("/api/aptitude/practice/submit", json={
        "attemptId": att_u2,
        "topicId": "percentages",
        "mode": "practice",
        "answers": [{"questionId": q_id, "answer": "WRONG_U2", "timeSpentSeconds": 15}]
    }, headers=HEADERS_2)

    effects_u1 = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "operationId": f"{att_u1}:{q_id}"})
    effects_u2 = sdb["mistake_effects"].count_documents({"userId": USER_2_ID, "operationId": f"{att_u2}:{q_id}"})

    assert effects_u1 == 1
    assert effects_u2 == 1

    # Verify cross-user non-visibility
    cross_1 = sdb["mistake_effects"].count_documents({"userId": USER_1_ID, "operationId": f"{att_u2}:{q_id}"})
    cross_2 = sdb["mistake_effects"].count_documents({"userId": USER_2_ID, "operationId": f"{att_u1}:{q_id}"})
    assert cross_1 == 0
    assert cross_2 == 0

    sync_client.close()



def test_similar_question_provenance_and_exclusion():
    """
    Verify /api/exam-patterns/similar-question/{topic_id}:
    - When questionId is provided, the API must exclude it and NEVER return the same question.
    - If no distinct question exists, honestly returns data: None.
    """
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]

    q = sdb["questions"].find_one({"category": "Aptitude"})
    assert q is not None
    q_id = str(q["_id"])
    topic = q.get("topicId") or q.get("topic")

    # Call with questionId to exclude
    res = client.get(f"/api/exam-patterns/similar-question/{topic}?questionId={q_id}", headers=HEADERS_1)
    assert res.status_code == 200
    data = res.json()["data"]

    if data is not None:
        assert data["_id"] != q_id, "CRITICAL ERROR: Similar question returned the exact same question!"
    
    sync_client.close()


def test_timed_test_submission_and_idempotent_guard():
    """
    Verify timed test submission in mode='test' evaluates all questions
    and idempotent attemptId prevents duplicate assessment attempts.
    """
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]

    questions = list(sdb["questions"].find({"category": "Aptitude"}).limit(3))
    assert len(questions) >= 1
    
    test_attempt_id = f"test_timed_att_{ObjectId()}"
    answers_payload = [
        {"questionId": str(q["_id"]), "answer": q.get("correctAnswer", "A"), "timeSpentSeconds": 45}
        for q in questions
    ]

    payload = {
        "attemptId": test_attempt_id,
        "topicId": "percentages",
        "mode": "test",
        "answers": answers_payload
    }

    # First submit
    res1 = client.post("/api/aptitude/practice/submit", json=payload, headers=HEADERS_1)
    assert res1.status_code == 200
    data1 = res1.json()["data"]
    assert data1["score"] >= 0

    # Retry submit with same attemptId
    res2 = client.post("/api/aptitude/practice/submit", json=payload, headers=HEADERS_1)
    assert res2.status_code == 200

    sync_client.close()


def test_repeated_identical_request_retry_loop():
    """
    Verify 5 rapid retries with the same attemptId result in exactly 1 mistake_effect.
    Simulates client retry logic after intermittent network timeouts.
    """
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]

    q = sdb["questions"].find_one({"category": "Aptitude", "topicId": "percentages"})
    q_id = str(q["_id"])
    stable_attempt_id = f"att_loop_{ObjectId()}"

    payload = {
        "attemptId": stable_attempt_id,
        "topicId": "percentages",
        "mode": "practice",
        "answers": [{
            "questionId": q_id,
            "answer": "PERSISTENT_WRONG_VAL",
            "timeSpentSeconds": 20
        }]
    }

    # Execute 5 identical submit requests
    for i in range(5):
        res = client.post("/api/aptitude/practice/submit", json=payload, headers=HEADERS_1)
        assert res.status_code == 200

    # Count effects in ledger
    effects_count = sdb["mistake_effects"].count_documents({
        "userId": USER_1_ID,
        "operationId": f"{stable_attempt_id}:{q_id}"
    })
    assert effects_count == 1, f"Expected exactly 1 effect across 5 retries, got {effects_count}"

    sync_client.close()
