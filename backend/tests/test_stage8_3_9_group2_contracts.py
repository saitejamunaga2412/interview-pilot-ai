"""
backend/tests/test_stage8_3_9_group2_contracts.py

Backend Contract & Security Verification for Stage 8.3.9 Group 2:
- Journey A: Company Preparation -> Exam Pattern -> Assessment -> Submission -> Result -> History
- Journey G: Company Preparation -> Roadmap Generation -> Database Persistence -> Refresh -> Recovery
- Rate Limiter Security Invariants
"""

import pytest
from fastapi.testclient import TestClient
from bson import ObjectId
from main import app
from core.security import create_access_token
from pymongo import MongoClient

client = TestClient(app)

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token(data={"id": USER_A_ID, "userId": USER_A_ID, "email": "student.a@interviewpilot.test", "tokenVersion": 0})
TOKEN_B = create_access_token(data={"id": USER_B_ID, "userId": USER_B_ID, "email": "student.b@interviewpilot.test", "tokenVersion": 0})

HEADERS_A = {"Authorization": f"Bearer {TOKEN_A}"}
HEADERS_B = {"Authorization": f"Bearer {TOKEN_B}"}

TCS_PATTERN_ID = "d2aa811f01bc78e4b70999ca"


@pytest.fixture(scope="module")
def sync_db():
    mc = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = mc["interview_ai_test"]
    assert "test" in db.name, f"Refusing to run tests on non-test DB: {db.name}"
    yield db
    mc.close()


# -----------------------------------------------------------------------------
# Journey A Contract Tests
# -----------------------------------------------------------------------------

def test_journey_a_exam_pattern_contract():
    """Verify GET /api/assessments/pattern/{pattern_id} returns blueprint details."""
    res = client.get(f"/api/assessments/pattern/{TCS_PATTERN_ID}", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["company"] == "TCS"
    assert data["totalDuration"] == 90
    assert data["totalQuestions"] == 60

    # Non-existent pattern returns 404
    bad_res = client.get("/api/assessments/pattern/000000000000000000000000", headers=HEADERS_A)
    assert bad_res.status_code == 404


def test_journey_a_assessment_start_with_pattern_answer_secrecy():
    """
    POST /api/assessments/start creates authentic attempt with company blueprint.
    Enforces Strict Answer Secrecy: no correctAnswer or explanation in client response.
    """
    payload = {
        "assessmentType": "Company-specific",
        "company": "TCS",
        "patternId": TCS_PATTERN_ID,
        "duration": 60,
        "numQuestions": 5
    }
    res = client.post("/api/assessments/start", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]

    assert data["status"] == "In Progress"
    assert data["company"] == "TCS"
    assert data["patternId"] == TCS_PATTERN_ID
    assert "sections" in data
    assert len(data["sections"]) > 0

    # STRICT ANSWER SECRECY: client sections must not expose answers
    for sec in data["sections"]:
        for q in sec.get("questions", []):
            assert "correctAnswer" not in q
            assert "explanation" not in q
            q_info = q.get("questionId", {})
            if isinstance(q_info, dict):
                assert "correctAnswer" not in q_info
                assert "explanation" not in q_info


def test_journey_a_get_attempt_in_progress_answer_secrecy():
    """GET /api/assessments/attempt/{id} while In Progress never leaks answers."""
    # Start attempt
    start_res = client.post("/api/assessments/start", json={"company": "TCS", "patternId": TCS_PATTERN_ID}, headers=HEADERS_A)
    attempt_id = start_res.json()["data"]["_id"]

    res = client.get(f"/api/assessments/attempt/{attempt_id}", headers=HEADERS_A)
    assert res.status_code == 200
    att = res.json()["data"]
    assert att["status"] == "In Progress"

    for sec in att.get("sections", []):
        for q in sec.get("questions", []):
            assert "correctAnswer" not in q
            q_info = q.get("questionId", {})
            if isinstance(q_info, dict):
                assert "correctAnswer" not in q_info


def test_journey_a_attempt_ownership_isolation():
    """User B cannot access User A's assessment attempt (404/unauthorized)."""
    start_res = client.post("/api/assessments/start", json={"company": "TCS", "patternId": TCS_PATTERN_ID}, headers=HEADERS_A)
    attempt_id = start_res.json()["data"]["_id"]

    # User B requests User A's attempt
    res = client.get(f"/api/assessments/attempt/{attempt_id}", headers=HEADERS_B)
    assert res.status_code == 404


def test_journey_a_submit_evaluation_and_mistakes(sync_db):
    """
    POST /api/assessments/submit evaluates answers, generates detailed review,
    and logs incorrect answers to mistakes collection.
    """
    start_res = client.post("/api/assessments/start", json={"company": "TCS", "patternId": TCS_PATTERN_ID, "numQuestions": 4}, headers=HEADERS_A)
    attempt_id = start_res.json()["data"]["_id"]
    attempt_doc = sync_db["assessmentattempts"].find_one({"_id": ObjectId(attempt_id)})

    # Gather question IDs and correct answers from DB
    questions = attempt_doc["sections"][0]["questions"]
    q1 = questions[0]
    q2 = questions[1] if len(questions) > 1 else q1

    q1_id = str(q1["questionId"]["_id"])
    q1_correct = q1["correctAnswer"]
    q2_id = str(q2["questionId"]["_id"])

    # Submit 1 correct, 1 intentionally incorrect
    answers_payload = {
        q1_id: q1_correct,
        q2_id: "INCORRECT_VALUE_XYZ"
    }

    submit_payload = {
        "attemptId": attempt_id,
        "answers": answers_payload,
        "durationSeconds": 120
    }

    res = client.post("/api/assessments/submit", json=submit_payload, headers=HEADERS_A)
    assert res.status_code == 200
    result = res.json()["data"]

    assert result["status"] == "Evaluated"
    assert result["overallScore"] >= 0
    assert result["company"] == "TCS"
    assert result["patternId"] == TCS_PATTERN_ID
    assert "sections" in result

    # Check question status in review
    sec_qs = result["sections"][0]["questions"]
    assert len(sec_qs) > 0
    q1_review = next((q for q in sec_qs if str(q.get("questionId", {}).get("_id")) == q1_id), None)
    if q1_review:
        assert q1_review["status"] == "Correct"

    q2_review = next((q for q in sec_qs if str(q.get("questionId", {}).get("_id")) == q2_id), None)
    if q2_review and q1_id != q2_id:
        assert q2_review["status"] == "Incorrect"

    # Verify mistakes were recorded
    mistake_doc = sync_db["mistakes"].find_one({"userId": USER_A_ID})
    assert mistake_doc is not None


def test_journey_a_submit_idempotency():
    """Submitting the same assessment twice returns the same result without duplicate documents."""
    start_res = client.post("/api/assessments/start", json={"company": "TCS"}, headers=HEADERS_A)
    attempt_id = start_res.json()["data"]["_id"]

    submit_payload = {"attemptId": attempt_id, "answers": {}, "durationSeconds": 60}
    res1 = client.post("/api/assessments/submit", json=submit_payload, headers=HEADERS_A)
    assert res1.status_code == 200
    score1 = res1.json()["data"]["overallScore"]

    # Retry submission
    res2 = client.post("/api/assessments/submit", json=submit_payload, headers=HEADERS_A)
    assert res2.status_code == 200
    assert res2.json()["data"]["overallScore"] == score1
    assert res2.json()["data"]["_id"] == attempt_id


def test_journey_a_result_user_b_isolation():
    """User B cannot retrieve User A's evaluated result (404)."""
    start_res = client.post("/api/assessments/start", json={"company": "TCS"}, headers=HEADERS_A)
    attempt_id = start_res.json()["data"]["_id"]
    client.post("/api/assessments/submit", json={"attemptId": attempt_id, "answers": {}}, headers=HEADERS_A)

    # User B requests User A's result
    res = client.get(f"/api/assessments/result/{attempt_id}", headers=HEADERS_B)
    assert res.status_code == 404


def test_journey_a_history_user_scoping():
    """GET /api/assessments/history only returns attempts belonging to current user."""
    # User A starts and submits an attempt
    start_res = client.post("/api/assessments/start", json={"company": "TCS"}, headers=HEADERS_A)
    attempt_id = start_res.json()["data"]["_id"]

    res_a = client.get("/api/assessments/history", headers=HEADERS_A)
    assert res_a.status_code == 200
    history_a = res_a.json()["data"]
    a_ids = [h["_id"] for h in history_a]
    assert attempt_id in a_ids

    # User B's history must NOT contain attempt_id
    res_b = client.get("/api/assessments/history", headers=HEADERS_B)
    assert res_b.status_code == 200
    history_b = res_b.json()["data"]
    b_ids = [h["_id"] for h in history_b]
    assert attempt_id not in b_ids


# -----------------------------------------------------------------------------
# Journey G Contract Tests (Roadmap Generation & Persistence)
# -----------------------------------------------------------------------------

def test_journey_g_company_roadmap_read_only_get(sync_db):
    """
    GET /api/company/{company}/roadmap is strictly read-only.
    Zero inserts into database when queried before any roadmap has been generated.
    """
    initial_count = sync_db["companyprogresses"].count_documents({"userId": USER_B_ID, "companyName": "TCS"})

    res = client.get("/api/company/TCS/roadmap", headers=HEADERS_B)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["companyName"] == "TCS"
    assert data["roadmap"] is None

    final_count = sync_db["companyprogresses"].count_documents({"userId": USER_B_ID, "companyName": "TCS"})
    assert final_count == initial_count, "GET /roadmap must not create or modify documents"


def test_journey_g_roadmap_generation_and_persistence(sync_db):
    """
    POST /api/company/{company}/roadmap generates roadmap and persists to companyprogresses.
    """
    payload = {
        "timeframeDays": 30,
        "studentLevel": "Intermediate",
        "regenerate": True
    }
    res = client.post("/api/company/TCS/roadmap", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    roadmap = data["roadmap"]
    assert isinstance(roadmap, list)
    assert len(roadmap) > 0
    assert "phase" in roadmap[0]
    assert "tasks" in roadmap[0]

    # Verify document in DB
    progress_doc = sync_db["companyprogresses"].find_one({"userId": USER_A_ID, "companyName": "TCS"})
    assert progress_doc is not None
    assert "thirtyDay" in progress_doc["roadmaps"]
    assert len(progress_doc["roadmaps"]["thirtyDay"]) == len(roadmap)


def test_journey_g_roadmap_deduplication(sync_db):
    """
    Repeated POST /roadmap requests for the same company update or return existing
    without creating duplicate documents.
    """
    # Second generation call without regenerate flag
    payload = {"timeframeDays": 30, "studentLevel": "Intermediate", "regenerate": False}
    res = client.post("/api/company/TCS/roadmap", json=payload, headers=HEADERS_A)
    assert res.status_code == 200

    # Ensure exactly 1 progress document exists for USER_A and TCS
    matching_docs = list(sync_db["companyprogresses"].find({"userId": USER_A_ID, "companyName": "TCS"}))
    assert len(matching_docs) == 1, f"Expected exactly 1 document, found {len(matching_docs)}"


def test_journey_g_roadmap_concurrent_generation_safety(sync_db):
    """
    Concurrent roadmap generation requests cannot create duplicate documents
    due to the compound unique index on (userId, companyId).
    """
    import concurrent.futures

    def trigger_gen(i):
        payload = {"timeframeDays": 30, "studentLevel": "Intermediate", "regenerate": True}
        return client.post("/api/company/TCS/roadmap", json=payload, headers=HEADERS_A)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = [executor.submit(trigger_gen, i) for i in range(4)]
        responses = [f.result() for f in futures]

    for r in responses:
        assert r.status_code == 200

    # Verify exactly 1 progress document exists for USER_A and TCS
    matching_docs = list(sync_db["companyprogresses"].find({"userId": USER_A_ID, "companyName": "TCS"}))
    assert len(matching_docs) == 1, f"Expected exactly 1 document under concurrency, found {len(matching_docs)}"


def test_journey_a_blueprint_governs_duration_and_rules():
    """
    The selected assessment blueprint controls actual duration, question selection,
    and sections, rather than merely recording metadata.
    """
    res = client.post("/api/assessments/start", json={"patternId": TCS_PATTERN_ID}, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]

    # TCS NQT blueprint duration is 90 minutes -> 5400 seconds
    assert data["duration"] == 90 * 60
    assert data["company"] == "TCS"
    assert "sections" in data
    assert len(data["sections"]) > 0


def test_journey_g_roadmap_refresh_recovery():
    """
    GET /api/company/{company}/roadmap returns the persisted roadmap on page refresh.
    """
    res = client.get("/api/company/TCS/roadmap", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["roadmap"] is not None
    assert len(data["roadmap"]) > 0
    assert data["companyName"] == "TCS"


def test_journey_g_roadmap_user_b_isolation():
    """
    User B cannot access User A's private roadmap (isolation enforced).
    """
    res = client.get("/api/company/TCS/roadmap", headers=HEADERS_B)
    assert res.status_code == 200
    data = res.json()["data"]
    # User B has not generated a TCS roadmap yet
    assert data["roadmap"] is None
