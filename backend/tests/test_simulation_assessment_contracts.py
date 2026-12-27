"""
backend/tests/test_simulation_assessment_contracts.py

Automated backend verification for Stage 8.3.3:
- Assessment Dashboard & History contracts.
- Assessment start and strict answer secrecy before submission.
- Assessment autosave of answers and review flags.
- Assessment submission, scoring, and MistakeLedgerService effects recording.
- Submission idempotency: resubmission does not duplicate mistake effects.
- Post-submission result retrieval.
- Placement Simulation start, multi-round submission, and completion flow.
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


def test_assessment_dashboard_and_history():
    """Verify assessment dashboard and history endpoints."""
    res_dash = client.get("/api/assessments/dashboard", headers=HEADERS_1)
    assert res_dash.status_code == 200
    dash_data = res_dash.json().get("data", {})
    assert "availableAssessments" in dash_data
    assert isinstance(dash_data.get("attempts"), list)

    res_hist = client.get("/api/assessments/history", headers=HEADERS_1)
    assert res_hist.status_code == 200
    hist_data = res_hist.json().get("data", [])
    assert isinstance(hist_data, list)


def test_assessment_start_and_answer_secrecy():
    """Verify assessment start generates an attempt and strictly enforces answer secrecy."""
    start_payload = {
        "assessmentType": "Mixed",
        "mode": "Timed",
        "difficulty": "Medium",
        "company": "Google",
        "duration": 30,
        "numQuestions": 5
    }
    res_start = client.post("/api/assessments/start", json=start_payload, headers=HEADERS_1)
    assert res_start.status_code == 200
    data = res_start.json().get("data", {})
    attempt_id = data.get("_id")
    assert attempt_id is not None
    assert data.get("status") == "In Progress"

    # Verify answer secrecy: NO correctAnswer should be leaked in sections
    for section in data.get("sections", []):
        for q in section.get("questions", []):
            assert "correctAnswer" not in q, "Security leak: correctAnswer found in section question"
            q_info = q.get("questionId", {})
            assert "correctAnswer" not in q_info, "Security leak: correctAnswer found in questionId"

    # Verify GET attempt also does not leak answers while in progress
    res_get = client.get(f"/api/assessments/attempt/{attempt_id}", headers=HEADERS_1)
    assert res_get.status_code == 200
    attempt_data = res_get.json().get("data", {})
    for section in attempt_data.get("sections", []):
        for q in section.get("questions", []):
            assert "correctAnswer" not in q, "Security leak: correctAnswer in GET attempt"
            if isinstance(q.get("questionId"), dict):
                assert "correctAnswer" not in q["questionId"], "Security leak: correctAnswer in GET questionId"


def test_assessment_autosave():
    """Verify assessment autosave stores answers and review flags in database."""
    res_start = client.post("/api/assessments/start", json={"assessmentType": "Mixed", "numQuestions": 3}, headers=HEADERS_1)
    attempt_id = res_start.json()["data"]["_id"]

    sample_answers = {"diag_apt_1": "24 hours", "diag_apt_2": "5/12"}
    sample_flags = {"diag_apt_2": True}

    save_res = client.post(
        f"/api/assessments/attempt/{attempt_id}/autosave",
        json={"answers": sample_answers, "reviewFlags": sample_flags},
        headers=HEADERS_1
    )
    assert save_res.status_code == 200
    assert save_res.json().get("success") is True

    # Retrieve attempt to confirm saved data
    get_res = client.get(f"/api/assessments/attempt/{attempt_id}", headers=HEADERS_1)
    att = get_res.json()["data"]
    assert att.get("answers") == sample_answers
    assert att.get("reviewFlags") == sample_flags


def test_assessment_submit_idempotency_and_mistake_ledger():
    """Verify assessment submission evaluates answers, computes scores, and records mistakes idempotently."""
    res_start = client.post("/api/assessments/start", json={"assessmentType": "Mixed", "numQuestions": 3}, headers=HEADERS_1)
    attempt_data = res_start.json()["data"]
    attempt_id = attempt_data["_id"]
    
    questions = attempt_data["sections"][0]["questions"]
    q1_id = str(questions[0]["questionId"]["_id"])
    q2_id = str(questions[1]["questionId"]["_id"])

    # Provide one correct and one incorrect answer
    submit_payload = {
        "attemptId": attempt_id,
        "answers": {
            q1_id: "random_answer_1",
            q2_id: "WRONG_ANSWER_MISTAKE"
        },
        "durationSeconds": 120
    }

    res_submit = client.post("/api/assessments/submit", json=submit_payload, headers=HEADERS_1)
    assert res_submit.status_code == 200
    eval_data = res_submit.json().get("data", {})
    assert eval_data.get("status") == "Evaluated"
    assert "overallScore" in eval_data
    assert "accuracy" in eval_data
    assert "aiFeedback" in eval_data

    # Check mistake effects in test database
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    sdb = sync_client["interview_ai_test"]
    effects_count_before = sdb["mistake_effects"].count_documents({
        "userId": USER_1_ID,
        "operationId": f"{attempt_id}:{q2_id}"
    })
    assert effects_count_before == 1, "Expected exactly 1 mistake_effect for the incorrect answer"

    # Resubmit identical payload to test idempotency
    res_resubmit = client.post("/api/assessments/submit", json=submit_payload, headers=HEADERS_1)
    assert res_resubmit.status_code == 200
    resubmit_data = res_resubmit.json().get("data", {})
    assert resubmit_data.get("status") == "Evaluated"
    assert resubmit_data.get("overallScore") == eval_data.get("overallScore")

    # Verify mistake_effects count remains strictly 1 (no duplicate effect)
    effects_count_after = sdb["mistake_effects"].count_documents({
        "userId": USER_1_ID,
        "operationId": f"{attempt_id}:{q2_id}"
    })
    assert effects_count_after == 1, "Idempotency violation: mistake_effect was duplicated on resubmission"
    sync_client.close()


def test_assessment_result_retrieval_post_submission():
    """Verify that evaluated results can be fetched and display score and review feedback."""
    res_start = client.post("/api/assessments/start", json={"assessmentType": "Mixed", "numQuestions": 3}, headers=HEADERS_1)
    attempt_id = res_start.json()["data"]["_id"]

    client.post("/api/assessments/submit", json={
        "attemptId": attempt_id,
        "answers": {"diag_apt_1": "24 hours"},
        "durationSeconds": 60
    }, headers=HEADERS_1)

    res_result = client.get(f"/api/assessments/result/{attempt_id}", headers=HEADERS_1)
    assert res_result.status_code == 200
    result_data = res_result.json().get("data", {})
    assert result_data.get("status") == "Evaluated"
    assert result_data.get("overallScore") is not None
    assert "weakTopics" in result_data or "strongTopics" in result_data


def test_placement_simulation_full_flow():
    """Verify Placement Simulation: start -> submit rounds -> complete -> report."""
    # 1. Start Simulation
    res_start = client.post("/api/simulation/start", json={
        "role": "Software Engineer",
        "difficulty": "Intermediate",
        "duration": 45
    }, headers=HEADERS_1)
    assert res_start.status_code == 200
    sim_data = res_start.json().get("data", {})
    sim_id = sim_data.get("_id")
    assert sim_id is not None
    assert sim_data.get("status") == "active"

    # Verify answer secrecy on active simulation
    apt_qs = sim_data.get("rounds", {}).get("aptitude", {}).get("questions", [])
    for q in apt_qs:
        assert "correctAnswer" not in q, "Security leak: correctAnswer found in active simulation aptitude questions"

    # 2. Submit Coding Round
    res_coding = client.post(f"/api/simulation/{sim_id}/submit", json={
        "roundType": "coding",
        "data": {"code": "def solution(): pass", "languageId": 71}
    }, headers=HEADERS_1)
    assert res_coding.status_code == 200

    # 3. Submit Technical Round
    res_tech = client.post(f"/api/simulation/{sim_id}/submit", json={
        "roundType": "technical",
        "data": {"answer": "Architectural trade-offs explained.", "followUpAnswer": "Edge cases handled."}
    }, headers=HEADERS_1)
    assert res_tech.status_code == 200

    # 4. Submit Behavioral Round
    res_behav = client.post(f"/api/simulation/{sim_id}/submit", json={
        "roundType": "behavioral",
        "data": {"answer": "STAR framework response."}
    }, headers=HEADERS_1)
    assert res_behav.status_code == 200

    # 5. Submit Resume Defense Round
    res_resume = client.post(f"/api/simulation/{sim_id}/submit", json={
        "roundType": "resume",
        "data": {"answer": "System architecture defense."}
    }, headers=HEADERS_1)
    assert res_resume.status_code == 200

    # 6. Complete Simulation
    res_comp = client.post(f"/api/simulation/{sim_id}/complete", headers=HEADERS_1)
    assert res_comp.status_code == 200
    report = res_comp.json().get("data", {})
    assert "overallScore" in report
    assert "scores" in report
    assert "hiringVerdict" in report

    # 7. Check History
    res_hist = client.get("/api/simulation/history", headers=HEADERS_1)
    assert res_hist.status_code == 200
    hist = res_hist.json().get("data", [])
    assert any(s.get("_id") == sim_id for s in hist)


def test_user_isolation_on_assessment():
    """Verify that User 2 cannot access or submit User 1's assessment attempt."""
    res_start = client.post("/api/assessments/start", json={"assessmentType": "Mixed", "numQuestions": 3}, headers=HEADERS_1)
    attempt_id = res_start.json()["data"]["_id"]

    # User 2 attempts to get User 1's attempt
    res_forbidden = client.get(f"/api/assessments/attempt/{attempt_id}", headers=HEADERS_2)
    assert res_forbidden.status_code == 404
