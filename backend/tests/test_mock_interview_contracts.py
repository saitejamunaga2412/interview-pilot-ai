import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import datetime
import pytest
from starlette.testclient import TestClient
from pymongo import MongoClient
from bson import ObjectId

from main import app
from core.config import settings
from core.database import get_database, verify_or_create_results_unique_index
from core.security import create_access_token

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

@pytest.fixture(scope="module")
def sync_db():
    client = MongoClient(settings.MONGO_URI)
    db = client[settings.DB_NAME]
    # Ensure test environment isolation and unique index
    assert "test" in settings.DB_NAME, f"Refusing to run tests on non-test DB: {settings.DB_NAME}"
    yield db
    client.close()

@pytest.fixture(scope="module")
def test_users(sync_db):
    user_a_id = "6a240f93ad13b23e263211aa"
    user_b_id = "6a59367a0dec87aefb27a4b5"

    token_a = create_access_token({"id": user_a_id})
    token_b = create_access_token({"id": user_b_id})

    return {
        "user_a_id": user_a_id,
        "token_a": token_a,
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "user_b_id": user_b_id,
        "token_b": token_b,
        "headers_b": {"Authorization": f"Bearer {token_b}"}
    }


def test_create_session_technical(client, test_users, sync_db):
    headers = test_users["headers_a"]
    user_id = test_users["user_a_id"]

    res = client.post(
        "/api/interview/generate",
        json={
            "role": "Software Engineer",
            "level": "Junior",
            "isTimedInterview": False,
            "interviewMode": "technical"
        },
        headers=headers
    )
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    data = body["data"]
    assert "sessionId" in data
    assert len(data["questions"]) >= 5
    assert data["isTimedInterview"] is False

    # Check session in MongoDB
    sess_doc = sync_db["interviewsessions"].find_one({"_id": ObjectId(data["sessionId"])})
    assert sess_doc is not None
    assert sess_doc["userId"] == user_id
    assert sess_doc["role"] == "Software Engineer"
    assert sess_doc["level"] == "Junior"
    assert sess_doc["status"] == "In Progress"


def test_create_session_timed(client, test_users, sync_db):
    headers = test_users["headers_a"]
    user_id = test_users["user_a_id"]

    res = client.post(
        "/api/interview/generate",
        json={
            "role": "Frontend Developer",
            "level": "Mid Level",
            "isTimedInterview": True,
            "duration": 45,
            "interviewMode": "technical"
        },
        headers=headers
    )
    assert res.status_code == 200
    body = res.json()
    data = body["data"]
    assert data["isTimedInterview"] is True
    assert data["duration"] == 45
    assert data["startTime"] is not None

    sess_doc = sync_db["interviewsessions"].find_one({"_id": ObjectId(data["sessionId"])})
    assert sess_doc is not None
    assert sess_doc["isTimedInterview"] is True
    assert sess_doc["duration"] == 45


def test_get_roles_endpoint(client):
    res = client.get("/api/interview/roles")
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert isinstance(body["data"], list)
    assert len(body["data"]) > 0


def test_evaluate_open_ended_technical(client, test_users, sync_db):
    headers = test_users["headers_a"]
    user_id = test_users["user_a_id"]

    # 1. Create a session
    gen_res = client.post(
        "/api/interview/generate",
        json={"role": "Backend Developer", "level": "Mid Level", "interviewMode": "technical"},
        headers=headers
    )
    session_id = gen_res.json()["data"]["sessionId"]
    question = gen_res.json()["data"]["questions"][0]
    question_text = question if isinstance(question, str) else question.get("questionText", "")
    # Ensure question context matches architectural answer to guarantee deterministic scoring under test fallbacks
    eval_question = question_text if ("architectur" in question_text.lower() or "backend" in question_text.lower()) else "Explain the core architectural components and design patterns in a modern Backend Developer system."

    # 2. Evaluate answer
    eval_res = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Backend Developer",
            "level": "Mid Level",
            "question": eval_question,
            "questionIndex": 0,
            "answer": "In a modern backend system, the core architectural components include an API gateway for request routing, decoupled microservices handling business logic, and a distributed cache like Redis to reduce database load. Common design patterns include the repository pattern for data abstraction, dependency injection, and event-driven message queues to guarantee reliable asynchronous processing.",
            "submissionSource": "manual"
        },
        headers=headers
    )
    assert eval_res.status_code == 200
    eval_data = eval_res.json()["data"]
    assert "score" in eval_data
    assert eval_data["score"] >= 30
    assert eval_data["attemptStatus"] == "Attempted"
    assert "feedback" in eval_data
    assert "evaluationStatus" in eval_data
    assert eval_data["retryAllowed"] is True

    # 3. Verify in results collection
    res_doc = sync_db["results"].find_one({"sessionId": session_id, "userId": user_id, "questionIndex": 0})
    assert res_doc is not None
    assert res_doc["score"] == eval_data["score"]


def test_evaluate_open_ended_idempotent_retry(client, test_users, sync_db):
    headers = test_users["headers_a"]
    user_id = test_users["user_a_id"]

    # Create session
    gen_res = client.post(
        "/api/interview/generate",
        json={"role": "Backend Developer", "level": "Mid Level", "interviewMode": "technical"},
        headers=headers
    )
    session_id = gen_res.json()["data"]["sessionId"]
    question = gen_res.json()["data"]["questions"][1]
    question_text = question if isinstance(question, str) else question.get("questionText", "")

    # Submit first answer
    res1 = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Backend Developer",
            "level": "Mid Level",
            "question": question_text,
            "questionIndex": 1,
            "answer": "Initial attempt explaining thread concurrency and race conditions.",
            "submissionSource": "manual"
        },
        headers=headers
    )
    assert res1.status_code == 200

    # Retry with improved answer
    res2 = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Backend Developer",
            "level": "Mid Level",
            "question": question_text,
            "questionIndex": 1,
            "answer": "Improved comprehensive attempt with mutex locks, atomic operations, and deadlock prevention algorithms.",
            "submissionSource": "retry"
        },
        headers=headers
    )
    assert res2.status_code == 200

    # Ensure only ONE record exists in results for (sessionId, questionIndex: 1)
    results_count = sync_db["results"].count_documents({
        "sessionId": session_id,
        "userId": user_id,
        "questionIndex": 1
    })
    assert results_count == 1, f"Expected 1 record, found {results_count}"


def test_evaluate_sjt_workflow(client, test_users, sync_db):
    headers = test_users["headers_a"]
    user_id = test_users["user_a_id"]

    # Use existing curated SJT question from test database
    sjt_q_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5b538ca8910d300a01a3b5")})
    assert sjt_q_doc is not None, "Curated SJT question 6a5b538ca8910d300a01a3b5 not found in test db"
    sjt_q_id = sjt_q_doc["_id"]
    options = sjt_q_doc["options"]
    correct_opt = sjt_q_doc["correctAnswer"]
    wrong_opt = [opt for opt in options if opt != correct_opt][0]

    # Create session with this SJT question
    sess_doc = {
        "userId": user_id,
        "role": "Full Stack Developer",
        "level": "Junior",
        "interviewMode": "sjt",
        "questions": [
            {
                "id": str(sjt_q_id),
                "title": sjt_q_doc.get("title", ""),
                "questionText": sjt_q_doc.get("questionText", sjt_q_doc.get("title", "")),
                "type": "SJT",
                "responseFormat": "single_choice",
                "questionPurpose": "sjt",
                "options": options,
                "competency": sjt_q_doc.get("competency", "")
            }
        ],
        "totalQuestions": 1,
        "status": "In Progress",
        "createdAt": datetime.utcnow()
    }
    insert_res = sync_db["interviewsessions"].insert_one(sess_doc)
    session_id = str(insert_res.inserted_id)

    # 1. Invalid option submission -> 422
    err_res = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Full Stack Developer",
            "level": "Junior",
            "questionId": str(sjt_q_id),
            "questionIndex": 0,
            "answer": "Invalid random text option"
        },
        headers=headers
    )
    assert err_res.status_code == 422

    # 2. Valid correct option submission -> 200
    ok_res = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Full Stack Developer",
            "level": "Junior",
            "questionId": str(sjt_q_id),
            "questionIndex": 0,
            "answer": correct_opt
        },
        headers=headers
    )
    assert ok_res.status_code == 200
    data = ok_res.json()["data"]
    assert data["score"] == 100
    assert data["status"] == "Correct"

    # 3. Idempotent re-submission of SAME option -> 200
    same_res = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Full Stack Developer",
            "level": "Junior",
            "questionId": str(sjt_q_id),
            "questionIndex": 0,
            "answer": correct_opt
        },
        headers=headers
    )
    assert same_res.status_code == 200
    assert same_res.json()["data"]["score"] == 100

    # 4. Conflicting re-submission of DIFFERENT option -> 409 Conflict
    conflict_res = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Full Stack Developer",
            "level": "Junior",
            "questionId": str(sjt_q_id),
            "questionIndex": 0,
            "answer": wrong_opt
        },
        headers=headers
    )
    assert conflict_res.status_code == 409


def test_user_isolation_on_session(client, test_users, sync_db):
    headers_a = test_users["headers_a"]
    headers_b = test_users["headers_b"]

    # User A creates a session
    gen_res = client.post(
        "/api/interview/generate",
        json={"role": "DevOps Engineer", "level": "Senior", "interviewMode": "technical"},
        headers=headers_a
    )
    session_id = gen_res.json()["data"]["sessionId"]

    # User B attempts to access User A's session -> 404
    b_get = client.get(f"/api/result/session/{session_id}", headers=headers_b)
    assert b_get.status_code == 404

    # User B attempts to evaluate User A's session -> 403 Forbidden
    b_eval = client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "DevOps Engineer",
            "level": "Senior",
            "question": "Sample question",
            "questionIndex": 0,
            "answer": "Explaining CI/CD pipeline automation and Kubernetes ingress."
        },
        headers=headers_b
    )
    assert b_eval.status_code == 403

    # User B attempts to delete User A's session -> 404
    b_del = client.delete(f"/api/result/session/{session_id}", headers=headers_b)
    assert b_del.status_code == 404

    # User A CAN access their session
    a_get = client.get(f"/api/result/session/{session_id}", headers=headers_a)
    assert a_get.status_code == 200
    assert a_get.json()["data"]["session"]["_id"] == session_id


def test_session_completion_and_history(client, test_users, sync_db):
    headers = test_users["headers_a"]
    user_id = test_users["user_a_id"]

    # 1. Create a 2-question session manually
    q1 = "Explain REST vs GraphQL trade-offs."
    q2 = "How do you handle database migration rollbacks?"
    sess_doc = {
        "userId": user_id,
        "role": "Full Stack Developer",
        "level": "Mid Level",
        "interviewMode": "technical",
        "questions": [q1, q2],
        "totalQuestions": 2,
        "status": "In Progress",
        "createdAt": datetime.utcnow()
    }
    insert_res = sync_db["interviewsessions"].insert_one(sess_doc)
    session_id = str(insert_res.inserted_id)

    # 2. Evaluate Question 0
    client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Full Stack Developer",
            "level": "Mid Level",
            "question": q1,
            "questionIndex": 0,
            "answer": "REST uses standard HTTP verbs and caching while GraphQL allows client-specified queries to eliminate over-fetching at the cost of caching complexity."
        },
        headers=headers
    )

    # Check status is still In Progress (1 of 2 evaluated)
    sess_mid = sync_db["interviewsessions"].find_one({"_id": ObjectId(session_id)})
    assert sess_mid["status"] == "In Progress"

    # 3. Evaluate Question 1
    client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Full Stack Developer",
            "level": "Mid Level",
            "question": q2,
            "questionIndex": 1,
            "answer": "We write backwards-compatible migrations, apply non-destructive schema changes first, and maintain down scripts alongside continuous integration tests."
        },
        headers=headers
    )

    # Check status transitioned to Completed
    sess_done = sync_db["interviewsessions"].find_one({"_id": ObjectId(session_id)})
    assert sess_done["status"] == "Completed"
    assert "overallScore" in sess_done
    assert sess_done["overallScore"] > 0
    assert sess_done.get("completedAt") is not None

    # 4. History endpoint includes completed session
    hist_res = client.get("/api/result/history", headers=headers)
    assert hist_res.status_code == 200
    sessions = hist_res.json()["data"]["sessions"]
    matching = [s for s in sessions if s["_id"] == session_id]
    assert len(matching) == 1
    assert matching[0]["status"] == "Completed"


def test_delete_session_cleans_results(client, test_users, sync_db):
    headers = test_users["headers_a"]
    user_id = test_users["user_a_id"]

    # Create session with an evaluated question
    sess_doc = {
        "userId": user_id,
        "role": "Test Role",
        "level": "Entry Level",
        "questions": ["Test Question?"],
        "totalQuestions": 1,
        "status": "In Progress",
        "createdAt": datetime.utcnow()
    }
    insert_res = sync_db["interviewsessions"].insert_one(sess_doc)
    session_id = str(insert_res.inserted_id)

    client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_id,
            "role": "Test Role",
            "level": "Entry Level",
            "question": "Test Question?",
            "questionIndex": 0,
            "answer": "Valid entry-level explanation with foundational software engineering concepts."
        },
        headers=headers
    )

    # Verify results exist
    assert sync_db["results"].count_documents({"sessionId": session_id}) == 1

    # Delete session
    del_res = client.delete(f"/api/result/session/{session_id}", headers=headers)
    assert del_res.status_code == 200

    # Verify session and results are gone
    assert sync_db["interviewsessions"].find_one({"_id": ObjectId(session_id)}) is None
    assert sync_db["results"].count_documents({"sessionId": session_id}) == 0
