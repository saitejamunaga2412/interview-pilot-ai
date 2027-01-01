import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from starlette.testclient import TestClient
from pymongo import MongoClient
from bson import ObjectId
from main import app
from core.config import settings
from core.security import create_access_token

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

@pytest.fixture(scope="module")
def sync_db():
    client = MongoClient(settings.MONGO_URI)
    db = client[settings.DB_NAME]
    yield db
    client.close()

@pytest.fixture(scope="module")
def user_tokens():
    u_a_id = "6a240f93ad13b23e263211aa"
    u_b_id = "6a59367a0dec87aefb27a4b5"
    token_a = create_access_token({"id": u_a_id})
    token_b = create_access_token({"id": u_b_id})
    return {
        "user_a_id": u_a_id,
        "token_a": token_a,
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "user_b_id": u_b_id,
        "token_b": token_b,
        "headers_b": {"Authorization": f"Bearer {token_b}"},
    }

# 1. Learn completion persistence
def test_learn_completion_persistence(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    topic = "time-and-work"

    # Reset test topic progress for User A
    user_oid = ObjectId(user_a)
    sync_db["topicprogresses"].delete_many({
        "$or": [{"user": user_oid}, {"user": str(user_a)}, {"userId": str(user_a)}],
        "topicId": topic
    })

    # Call complete-learn
    res = client.post(f"/api/aptitude/topics/{topic}/complete-learn", json={"domain": "Aptitude"}, headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["data"]["learnCompleted"] is True
    assert data["data"]["masteryPercentage"] >= 30

    # Verify directly in MongoDB topicprogresses
    doc = sync_db["topicprogresses"].find_one({
        "$or": [{"user": user_oid}, {"user": str(user_a)}, {"userId": str(user_a)}],
        "topicId": topic
    })
    assert doc is not None
    assert doc.get("learnCompleted") is True
    assert doc.get("masteryPercentage") >= 30

# 2. Completion idempotency: repeated calls do not create duplicates
def test_completion_idempotency(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    user_oid = ObjectId(user_a)
    topic = "time-and-work"

    # Call complete-learn twice more
    res1 = client.post(f"/api/aptitude/topics/{topic}/complete-learn", json={"domain": "Aptitude"}, headers=headers)
    res2 = client.post(f"/api/aptitude/topics/{topic}/complete-learn", json={"domain": "Aptitude"}, headers=headers)
    assert res1.status_code == 200
    assert res2.status_code == 200

    # Verify count is exactly 1
    cnt = sync_db["topicprogresses"].count_documents({
        "$or": [{"user": user_oid}, {"user": str(user_a)}, {"userId": str(user_a)}],
        "topicId": topic
    })
    assert cnt == 1, f"Expected exactly 1 progress record, found {cnt}"

# 3. User isolation: User A completion does not affect User B
def test_user_isolation(client, sync_db, user_tokens):
    headers_b = user_tokens["headers_b"]
    topic = "time-and-work"

    # Ensure User B's progress for time-and-work is cleared
    user_b_oid = ObjectId(user_tokens["user_b_id"])
    sync_db["topicprogresses"].delete_many({
        "$or": [{"user": user_b_oid}, {"user": str(user_tokens["user_b_id"])}, {"userId": str(user_tokens["user_b_id"])}],
        "topicId": topic
    })

    # Fetch User B's topic details
    res_b = client.get(f"/api/aptitude/topics/{topic}", headers=headers_b)
    assert res_b.status_code == 200
    prog_b = res_b.json()["data"]["progress"]
    assert prog_b["learnCompleted"] is False

    # Fetch User A's topic details (must still be completed)
    res_a = client.get(f"/api/aptitude/topics/{topic}", headers=user_tokens["headers_a"])
    assert res_a.status_code == 200
    prog_a = res_a.json()["data"]["progress"]
    assert prog_a["learnCompleted"] is True

# 4. Topic isolation: Topic A completion does not complete Topic B
def test_topic_isolation(client, sync_db, user_tokens):
    headers_a = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    user_oid = ObjectId(user_a)

    # Clean profit-and-loss for User A
    sync_db["topicprogresses"].delete_many({
        "$or": [{"user": user_oid}, {"user": str(user_a)}, {"userId": str(user_a)}],
        "topicId": "profit-and-loss"
    })

    # Check profit-and-loss (should be false) while time-and-work is true
    res_pnl = client.get("/api/aptitude/topics/profit-and-loss", headers=headers_a)
    assert res_pnl.status_code == 200
    assert res_pnl.json()["data"]["progress"]["learnCompleted"] is False

    res_taw = client.get("/api/aptitude/topics/time-and-work", headers=headers_a)
    assert res_taw.status_code == 200
    assert res_taw.json()["data"]["progress"]["learnCompleted"] is True

# 5. Refresh / reload persistence: GET /topics/{id} returns saved state
def test_refresh_reload_persistence(client, user_tokens):
    headers_a = user_tokens["headers_a"]
    # Simulate reload
    for _ in range(2):
        res = client.get("/api/aptitude/topics/time-and-work", headers=headers_a)
        assert res.status_code == 200
        data = res.json()["data"]
        assert data["progress"]["learnCompleted"] is True
        assert data["progress"]["masteryPercentage"] >= 30

# 6. Practice topic continuity: Practice returns questions for active topic
def test_practice_topic_continuity(client, user_tokens):
    headers_a = user_tokens["headers_a"]
    res = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=Easy", headers=headers_a)
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    assert len(questions) > 0
    for q in questions:
        assert q["category"] == "Aptitude"
        assert q["topicId"] == "time-and-work"
        assert q["type"] == "MCQ"

# 7. Timed test topic continuity: Timed test returns questions for active topic
def test_timed_test_topic_continuity(client, user_tokens):
    headers_a = user_tokens["headers_a"]
    res = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=all&mode=test&limit=10", headers=headers_a)
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    assert len(questions) > 0
    for q in questions:
        assert q["category"] == "Aptitude"
        assert q["topicId"] == "time-and-work"
        assert q["type"] == "MCQ"

# 8. Invalid topic handling: complete-learn returns 404 for nonexistent topic
def test_invalid_topic_handling(client, user_tokens):
    headers = user_tokens["headers_a"]
    res = client.post("/api/aptitude/topics/completely-invalid-nonexistent-topic/complete-learn", json={"domain": "Aptitude"}, headers=headers)
    assert res.status_code == 404

# 9. Authentication handling: unauthenticated completion rejected with 401
def test_authentication_handling(client):
    res = client.post("/api/aptitude/topics/time-and-work/complete-learn", json={"domain": "Aptitude"})
    assert res.status_code == 401

# 10. Practice/Test retrieval integration: practice submit updates progress
def test_practice_submission_progress(client, user_tokens):
    headers = user_tokens["headers_a"]
    # Fetch a real question from time-and-work
    res_q = client.get("/api/aptitude/topics/time-and-work/practice?difficulty=Easy", headers=headers)
    q = res_q.json()["data"]["questions"][0]
    
    # Submit answer
    submit_payload = {
        "topicId": "time-and-work",
        "domain": "Aptitude",
        "mode": "practice",
        "answers": [{
            "questionId": q["_id"],
            "answer": q.get("correctAnswer", "Option A"),
            "timeSpentSeconds": 30
        }]
    }
    res_sub = client.post("/api/aptitude/practice/submit", json=submit_payload, headers=headers)
    assert res_sub.status_code == 200
    sub_data = res_sub.json()["data"]
    assert "score" in sub_data
    assert "highestDifficultyUnlocked" in sub_data
    assert "masteryPercentage" in sub_data
    assert "timeAnalytics" in sub_data
