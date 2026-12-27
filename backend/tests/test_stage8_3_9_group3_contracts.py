"""
backend/tests/test_stage8_3_9_group3_contracts.py

Backend Contract & Isolation Verification for Stage 8.3.9 Group 3:
- Journey D: Company Preparation -> Mock Interview -> Evaluation -> Result -> History
- Journey E: Mistake Book -> Contextual AI Tutor -> Learning Hub -> Related Practice -> Progress
- Multi-User Isolation (User A vs User B) across Sessions, Mistakes, and Learning Progress
"""

import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from bson import ObjectId
from pymongo import MongoClient

from main import app
from core.security import create_access_token

client = TestClient(app)

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token(data={"id": USER_A_ID, "userId": USER_A_ID, "email": "student.a@interviewpilot.test", "name": "Student A", "tokenVersion": 0})
TOKEN_B = create_access_token(data={"id": USER_B_ID, "userId": USER_B_ID, "email": "student.b@interviewpilot.test", "name": "Student B", "tokenVersion": 0})

HEADERS_A = {"Authorization": f"Bearer {TOKEN_A}"}
HEADERS_B = {"Authorization": f"Bearer {TOKEN_B}"}


@pytest.fixture(scope="module")
def sync_db():
    mc = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = mc["interview_ai_test"]
    assert "test" in db.name, f"Refusing to run tests on non-test DB: {db.name}"
    yield db
    mc.close()


# =============================================================================
# Journey D Contract Tests: Mock Interview Studio & History
# =============================================================================

def test_journey_d_mock_interview_generation_with_company(sync_db):
    """
    POST /api/interview/generate creates a session grounded in target company context.
    Stores company in MongoDB interviewsessions and returns questions.
    """
    payload = {
        "role": "Full Stack Developer",
        "level": "Junior",
        "isTimedInterview": True,
        "duration": 30,
        "interviewMode": "technical",
        "company": "TCS"
    }
    res = client.post("/api/interview/generate", json=payload, headers=HEADERS_A)
    assert res.status_code == 200, f"Generate failed: {res.text}"
    body = res.json()
    assert body["success"] is True
    data = body["data"]

    session_id = data["sessionId"]
    assert session_id, "SessionId must be present"
    assert data["company"] == "TCS", "Company context must be returned"
    assert isinstance(data["questions"], list)
    assert len(data["questions"]) >= 5

    # Verify MongoDB persistence in interviewsessions
    doc = sync_db["interviewsessions"].find_one({"_id": ObjectId(session_id)})
    assert doc is not None, "Session document must exist in interviewsessions"
    assert doc["userId"] == USER_A_ID
    assert doc["company"] == "TCS"
    assert doc["role"] == "Full Stack Developer"
    assert doc["status"] == "In Progress"


def test_journey_d_mock_interview_modes_behavioral_sjt_mixed(sync_db):
    """
    Verify interview modes: Behavioral, SJT, and Mixed.
    """
    # 1. Behavioral
    res_beh = client.post("/api/interview/generate", json={
        "role": "Software Engineer",
        "level": "Junior",
        "interviewMode": "behavioral",
        "company": "Infosys"
    }, headers=HEADERS_A)
    assert res_beh.status_code == 200
    data_beh = res_beh.json()["data"]
    assert len(data_beh["questions"]) > 0

    # 2. SJT
    res_sjt = client.post("/api/interview/generate", json={
        "role": "Software Engineer",
        "level": "Junior",
        "interviewMode": "sjt",
        "company": "Infosys"
    }, headers=HEADERS_A)
    assert res_sjt.status_code == 200
    data_sjt = res_sjt.json()["data"]
    assert len(data_sjt["questions"]) > 0
    # SJT questions must have responseFormat single_choice if curated
    first_sjt = data_sjt["questions"][0]
    if isinstance(first_sjt, dict):
        assert first_sjt.get("responseFormat") == "single_choice" or first_sjt.get("type") == "SJT"

    # 3. Mixed
    res_mix = client.post("/api/interview/generate", json={
        "role": "Software Engineer",
        "level": "Junior",
        "interviewMode": "mixed",
        "company": "Amazon"
    }, headers=HEADERS_A)
    assert res_mix.status_code == 200
    data_mix = res_mix.json()["data"]
    assert len(data_mix["questions"]) > 0


def test_journey_d_session_restore_and_refresh_recovery(sync_db):
    """
    GET /api/result/session/{sessionId} restores the session and questions upon page refresh.
    Returns session document containing company, role, level, duration, and question list.
    """
    # Create a session
    gen_res = client.post("/api/interview/generate", json={
        "role": "Backend Architect",
        "level": "Senior",
        "company": "Google",
        "interviewMode": "technical"
    }, headers=HEADERS_A)
    assert gen_res.status_code == 200
    session_id = gen_res.json()["data"]["sessionId"]

    # User A restores session
    res = client.get(f"/api/result/session/{session_id}", headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    details = body["data"]

    session_data = details["session"]
    assert session_data["_id"] == session_id
    assert session_data["company"] == "Google"
    assert session_data["role"] == "Backend Architect"
    assert session_data["level"] == "Senior"
    assert isinstance(session_data["questions"], list)
    assert len(session_data["questions"]) >= 5


def test_journey_d_user_b_isolation_on_session():
    """
    Security invariant: User B cannot view User A's session details (404/Not Found).
    """
    gen_res = client.post("/api/interview/generate", json={
        "role": "Full Stack Developer",
        "level": "Junior",
        "company": "TCS"
    }, headers=HEADERS_A)
    session_id = gen_res.json()["data"]["sessionId"]

    # User B attempts to access User A's session
    res = client.get(f"/api/result/session/{session_id}", headers=HEADERS_B)
    assert res.status_code == 404, f"Expected 404 for foreign session access, got {res.status_code}"


def test_journey_d_evaluation_and_session_completion(sync_db):
    """
    POST /api/result/evaluate analyzes the answer and writes the evaluated score.
    """
    gen_res = client.post("/api/interview/generate", json={
        "role": "Frontend Developer",
        "level": "Junior",
        "company": "Accenture",
        "interviewMode": "technical"
    }, headers=HEADERS_A)
    session_id = gen_res.json()["data"]["sessionId"]

    eval_payload = {
        "sessionId": session_id,
        "role": "Frontend Developer",
        "level": "Junior",
        "question": "Explain React hooks and component lifecycle.",
        "questionIndex": 0,
        "answer": "React hooks allow functional components to use state, effects, and context without class lifecycles."
    }
    res = client.post("/api/result/evaluate", json=eval_payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]

    assert "score" in data
    assert "feedback" in data
    assert "evaluationStatus" in data or "score" in data

    # Check MongoDB results collection
    result_doc = sync_db["results"].find_one({"sessionId": session_id, "userId": USER_A_ID})
    assert result_doc is not None
    assert result_doc["userId"] == USER_A_ID
    assert result_doc["score"] == data["score"]


def test_journey_d_user_b_cannot_evaluate_user_a_session():
    """
    Security invariant: User B cannot submit an evaluation for User A's session (403/Forbidden).
    """
    gen_res = client.post("/api/interview/generate", json={
        "role": "Frontend Developer",
        "level": "Junior",
        "company": "Accenture"
    }, headers=HEADERS_A)
    session_id = gen_res.json()["data"]["sessionId"]

    evil_eval = {
        "sessionId": session_id,
        "role": "Frontend Developer",
        "level": "Junior",
        "question": "Explain React hooks and component lifecycle.",
        "questionIndex": 0,
        "answer": "Unauthorized injection attempt."
    }
    res = client.post("/api/result/evaluate", json=evil_eval, headers=HEADERS_B)
    assert res.status_code in [403, 404], f"Expected 403 or 404 for foreign evaluation, got {res.status_code}"


def test_journey_d_history_scoping(sync_db):
    """
    GET /api/result/history returns only the authenticated user's sessions.
    """
    # Create session for User A
    gen_a = client.post("/api/interview/generate", json={
        "role": "DevOps Engineer",
        "level": "Mid Level",
        "company": "Amazon"
    }, headers=HEADERS_A)
    sess_a_id = gen_a.json()["data"]["sessionId"]

    # Create session for User B
    gen_b = client.post("/api/interview/generate", json={
        "role": "Machine Learning Engineer",
        "level": "Senior",
        "company": "Google"
    }, headers=HEADERS_B)
    sess_b_id = gen_b.json()["data"]["sessionId"]

    # User A checks history
    res_a = client.get("/api/result/history", headers=HEADERS_A)
    assert res_a.status_code == 200
    sessions_a = res_a.json()["data"]["sessions"]
    session_a_ids = [s["_id"] for s in sessions_a]
    assert sess_a_id in session_a_ids
    assert sess_b_id not in session_a_ids

    # User B checks history
    res_b = client.get("/api/result/history", headers=HEADERS_B)
    assert res_b.status_code == 200
    sessions_b = res_b.json()["data"]["sessions"]
    session_b_ids = [s["_id"] for s in sessions_b]
    assert sess_b_id in session_b_ids
    assert sess_a_id not in session_b_ids


# =============================================================================
# Journey E Contract Tests: Mistake Book -> AI Tutor -> Learning Hub Progress
# =============================================================================

def test_journey_e_mistake_book_scoping_and_isolation(sync_db):
    """
    Mistakes stored in MongoDB are strictly scoped by userId.
    User B cannot retrieve User A's mistakes via GET /api/mistakes.
    """
    now = datetime.utcnow()
    sync_db["mistakes"].delete_many({"userId": USER_A_ID, "topic": "Binary Search"})
    # Insert synthetic mistake for User A
    mistake_a_doc = {
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Binary Search",
        "difficulty": "Medium",
        "question": "Find first and last position of element in sorted array",
        "userAnswer": "while low < high: mid = (low + high) // 2",
        "correctAnswer": "while low <= high: mid = low + (high - low) // 2",
        "explanation": "Off-by-one boundary failure causes missing target when array length is 1.",
        "resolved": False,
        "priority": "HIGH",
        "attemptCount": 1,
        "createdAt": now,
        "updatedAt": now
    }
    insert_res = sync_db["mistakes"].insert_one(mistake_a_doc)
    mistake_a_id = str(insert_res.inserted_id)

    # User A retrieves mistakes
    res_a = client.get("/api/mistakes?limit=50", headers=HEADERS_A)
    assert res_a.status_code == 200
    mistakes_a = res_a.json()["data"]["mistakes"]
    mistake_a_ids = [m["_id"] for m in mistakes_a]
    assert mistake_a_id in mistake_a_ids

    # User B retrieves mistakes
    res_b = client.get("/api/mistakes?limit=50", headers=HEADERS_B)
    assert res_b.status_code == 200
    mistakes_b = res_b.json()["data"]["mistakes"]
    mistake_b_ids = [m["_id"] for m in mistakes_b]
    assert mistake_a_id not in mistake_b_ids, "User B must not see User A's mistake"

    # Clean up mistake
    sync_db["mistakes"].delete_one({"_id": insert_res.inserted_id})


def test_journey_e_remediation_isolation(sync_db):
    """
    GET /api/mistakes/{id}/remediation: User B cannot access User A's mistake remediation (404).
    """
    now = datetime.utcnow()
    insert_res = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Dynamic Programming",
        "difficulty": "Hard",
        "question": "Coin Change minimum coins problem",
        "userAnswer": "Greedy approach taking largest coin first",
        "correctAnswer": "Bottom-up DP table tracking min coins for each sub-amount",
        "explanation": "Greedy fails on non-canonical coin denominations (e.g. [1, 3, 4] for 6).",
        "resolved": False,
        "priority": "HIGH",
        "attemptCount": 2,
        "createdAt": now,
        "updatedAt": now
    })
    mistake_id = str(insert_res.inserted_id)

    # User A gets remediation
    res_a = client.get(f"/api/mistakes/{mistake_id}/remediation", headers=HEADERS_A)
    assert res_a.status_code == 200
    assert "practiceRoute" in res_a.json()["data"]
    assert "topic" in res_a.json()["data"]

    # User B attempts to get User A's remediation
    res_b = client.get(f"/api/mistakes/{mistake_id}/remediation", headers=HEADERS_B)
    assert res_b.status_code == 404

    sync_db["mistakes"].delete_one({"_id": insert_res.inserted_id})


def test_journey_e_contextual_ai_tutor_with_mistake_context():
    """
    POST /api/learning/teacher/chat receives placement_assistant with contextual mistake context.
    Returns conceptual guidance and remedial action.
    """
    payload = {
        "assistantType": "placement_assistant",
        "currentMessage": "Can you explain why my greedy approach failed for Coin Change and how DP solves it?",
        "step": "general",
        "contextMeta": {
          "mode": "mistake_coach",
          "activePage": "/mistakes",
          "mistakeContext": {
            "topic": "Dynamic Programming",
            "question": "Coin Change minimum coins problem",
            "explanation": "Greedy approach fails on non-canonical denominations.",
            "userAnswer": "Greedy picking largest coin first",
            "correctAnswer": "Bottom-up DP table dp[i] = min(dp[i], dp[i - c] + 1)"
          }
        }
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert "reply" in data
    reply = data["reply"]
    assert len(reply.strip()) > 0
    # Must provide substantive conceptual feedback
    assert any(term in reply.lower() for term in ["dp", "dynamic", "subproblem", "greedy", "optimal", "state", "table", "coin"])


def test_journey_e_learning_topic_curriculum_and_progress(sync_db):
    """
    GET /api/learning/topic/{topicId} returns structured lesson, visualizer metadata, code, and user progress.
    """
    res = client.get("/api/learning/topic/arrays", headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()["data"]
    assert "topic" in body
    assert "lesson" in body

    topic = body["topic"]
    assert topic["title"]
    assert "category" in topic


def test_journey_e_related_practice_updates_mongodb_progress(sync_db):
    """
    Completing practice/quiz on a learning topic persists verified progress in MongoDB learningprogresses.
    Verify progress is strictly scoped by userId in MongoDB.
    """
    # Ensure fresh start for User A and User B on this topic
    sync_db["learningprogresses"].delete_many({
        "topicId": "arrays",
        "user": {"$in": [ObjectId(USER_A_ID), ObjectId(USER_B_ID)]}
    })

    quiz_payload = {
        "topicId": "arrays",
        "answers": [
            {"selected": 0, "correct": 0, "isCorrect": True},
            {"selected": 1, "correct": 1, "isCorrect": True},
            {"selected": 2, "correct": 2, "isCorrect": True}
        ]
    }
    res = client.post("/api/learning/quiz", json=quiz_payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["score"] == 100
    assert data["passed"] is True

    # Check MongoDB learningprogresses for User A
    prog_a = sync_db["learningprogresses"].find_one({
        "user": ObjectId(USER_A_ID),
        "topicId": "arrays"
    })
    assert prog_a is not None, "Progress document must be inserted/updated in MongoDB"
    assert prog_a["score"] == 100
    assert prog_a["status"] == "completed"

    # Verify User B has NO progress record created
    prog_b = sync_db["learningprogresses"].find_one({
        "user": ObjectId(USER_B_ID),
        "topicId": "arrays"
    })
    assert prog_b is None, "User B's progress must remain completely isolated and unaffected"


def test_journey_e_section_progress_update(sync_db):
    """
    POST /api/learning/progress records student's section completion.
    """
    res = client.post("/api/learning/progress", json={
        "topicId": "arrays",
        "section": "visualization"
    }, headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
