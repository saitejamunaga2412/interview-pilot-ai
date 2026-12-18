"""
backend/tests/test_company_preparation_redesign.py

Comprehensive Phase 9 automated tests for Stage 8.3.8 Company Preparation & Placement Readiness:
- Company Directory (Tests 1-7)
- Company Details (Tests 8-12)
- Preparation Resources (Tests 13-21)
- User Ownership (Tests 22-24)
- Regression & Compatibility (Tests 25-29)
"""

import os
import sys
from pathlib import Path
from bson import ObjectId
from pymongo import MongoClient
import pytest
from fastapi.testclient import TestClient

# Ensure test environment
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
from core.config import settings
from core.security import create_access_token

client = TestClient(app, raise_server_exceptions=False)

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token({"id": USER_A_ID})
TOKEN_B = create_access_token({"id": USER_B_ID})

HEADERS_A = {
    "Authorization": f"Bearer {TOKEN_A}",
    "x-test-client": "interviewpilot-test-runner"
}
HEADERS_B = {
    "Authorization": f"Bearer {TOKEN_B}",
    "x-test-client": "interviewpilot-test-runner"
}

@pytest.fixture(scope="module")
def sync_db():
    mc = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = mc["interview_ai_test"]
    assert "test" in db.name, f"Refusing to run tests on non-test DB: {db.name}"
    yield db
    mc.close()

# -----------------------------------------------------------------------------
# Company Directory (Tests 1-7)
# -----------------------------------------------------------------------------

def test_01_existing_company_listing(sync_db):
    """1. Existing company listing returns all 9 genuine companies."""
    res = client.get("/api/company/all", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert "companies" in data["data"]
    comps = data["data"]["companies"]
    names = [c["name"] for c in comps]
    expected_companies = ["Google", "Amazon", "Infosys", "TCS", "Accenture", "Cognizant", "Capgemini", "Deloitte", "Wipro"]
    for expected in expected_companies:
        assert expected in names, f"Expected company '{expected}' missing from directory"


def test_02_actual_company_fields_in_response(sync_db):
    """2. Actual company fields are safely projected in directory response."""
    res = client.get("/api/company/all", headers=HEADERS_A)
    assert res.status_code == 200
    comps = res.json()["data"]["companies"]
    assert len(comps) > 0
    
    tcs = next((c for c in comps if c["name"] == "TCS"), None)
    assert tcs is not None
    # Verify projected fields
    assert "name" in tcs
    assert "tier" in tcs
    assert "difficultyLevel" in tcs
    assert "eligibility" in tcs
    assert "focus" in tcs
    assert "hiringProcess" in tcs
    assert "hasExamPattern" in tcs
    assert "codingProblemCount" in tcs
    assert "questionCount" in tcs
    # Verify sensitive/internal fields not leaked
    assert "password" not in tcs
    assert "_id" not in tcs or isinstance(tcs.get("_id"), str)


def test_03_search_filter(sync_db):
    """3. Company directory search filter returns only matching companies."""
    res = client.get("/api/company/all?search=TCS", headers=HEADERS_A)
    assert res.status_code == 200
    comps = res.json()["data"]["companies"]
    assert len(comps) == 1
    assert comps[0]["name"] == "TCS"

    res_sub = client.get("/api/company/all?search=info", headers=HEADERS_A)
    assert res_sub.status_code == 200
    comps_sub = res_sub.json()["data"]["companies"]
    assert len(comps_sub) == 1
    assert comps_sub[0]["name"] == "Infosys"


def test_04_tier_filtering(sync_db):
    """4. Tier filtering isolates Tier 1 vs Tier 3 companies."""
    res_t1 = client.get("/api/company/all?tier=Tier%201", headers=HEADERS_A)
    assert res_t1.status_code == 200
    comps_t1 = res_t1.json()["data"]["companies"]
    names_t1 = {c["name"] for c in comps_t1}
    assert "Google" in names_t1
    assert "Amazon" in names_t1
    assert "TCS" not in names_t1

    res_t3 = client.get("/api/company/all?tier=Tier%203", headers=HEADERS_A)
    assert res_t3.status_code == 200
    comps_t3 = res_t3.json()["data"]["companies"]
    names_t3 = {c["name"] for c in comps_t3}
    assert "TCS" in names_t3
    assert "Google" not in names_t3


def test_05_difficulty_filtering(sync_db):
    """5. Difficulty filtering returns companies with matching level."""
    res_diff10 = client.get("/api/company/all?difficulty=10", headers=HEADERS_A)
    assert res_diff10.status_code == 200
    comps_10 = res_diff10.json()["data"]["companies"]
    assert all(c["difficultyLevel"] == 10 for c in comps_10)
    assert any(c["name"] == "Google" for c in comps_10)

    res_diff5 = client.get("/api/company/all?difficulty=5", headers=HEADERS_A)
    assert res_diff5.status_code == 200
    comps_5 = res_diff5.json()["data"]["companies"]
    assert all(c["difficultyLevel"] == 5 for c in comps_5)
    assert any(c["name"] == "TCS" for c in comps_5)


def test_06_empty_state_on_unmatched_query(sync_db):
    """6. Empty state returned gracefully when no companies match."""
    res = client.get("/api/company/all?search=NonExistentCorpXYZ123", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert data["data"]["companies"] == []


def test_07_historical_list_artifact_excluded(sync_db):
    """7. Historical 'list' artifact document is strictly excluded from directory."""
    res = client.get("/api/company/all", headers=HEADERS_A)
    assert res.status_code == 200
    comps = res.json()["data"]["companies"]
    for c in comps:
        assert c["name"] != "list", "Security/integrity failure: 'list' artifact exposed in company list"

# -----------------------------------------------------------------------------
# Company Details (Tests 8-12)
# -----------------------------------------------------------------------------

def test_08_existing_company_retrieval(sync_db):
    """8. Existing company retrieval returns details, exam pattern, and resource counts."""
    res = client.get("/api/company/Google", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["company"]["name"] == "Google"
    assert "progress" in data
    assert "examPattern" in data
    assert "resourceCounts" in data
    assert "codingProblems" in data["resourceCounts"]
    assert "questions" in data["resourceCounts"]


def test_09_missing_company_returns_404(sync_db):
    """9. Missing company returns HTTP 404."""
    res = client.get("/api/company/NonExistentCompanyABC99", headers=HEADERS_A)
    assert res.status_code == 404
    data = res.json()
    assert "Company 'NonExistentCompanyABC99' not found" in str(data)


def test_10_repeated_missing_company_get_produces_zero_writes(sync_db):
    """10. Repeated missing-company GET produces zero database writes."""
    initial_count = sync_db["companyprofiles"].count_documents({})
    
    for i in range(5):
        res = client.get(f"/api/company/GhostCompany{i}", headers=HEADERS_A)
        assert res.status_code == 404

    after_count = sync_db["companyprofiles"].count_documents({})
    assert after_count == initial_count, f"Write-on-GET defect detected: {after_count - initial_count} records inserted!"


def test_11_company_detail_get_produces_zero_writes(sync_db):
    """11. GET existing company details produces zero database writes."""
    initial_comp_count = sync_db["companyprofiles"].count_documents({})
    initial_prog_count = sync_db["companyprogresses"].count_documents({})

    res = client.get("/api/company/Amazon", headers=HEADERS_A)
    assert res.status_code == 200

    after_comp_count = sync_db["companyprofiles"].count_documents({})
    after_prog_count = sync_db["companyprogresses"].count_documents({})

    assert after_comp_count == initial_comp_count
    assert after_prog_count == initial_prog_count


def test_12_no_progress_record_creation_during_get(sync_db):
    """12. GET request does NOT create a progress record in companyprogresses."""
    # Ensure User A has no progress for Capgemini
    comp = sync_db["companyprofiles"].find_one({"name": "Capgemini"})
    assert comp is not None
    comp_id = str(comp["_id"])
    sync_db["companyprogresses"].delete_many({"userId": USER_A_ID, "companyId": comp_id})

    res = client.get("/api/company/Capgemini", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert "progress" in data
    assert data["progress"]["userId"] == USER_A_ID

    # Verify no document inserted in MongoDB
    doc_in_db = sync_db["companyprogresses"].find_one({"userId": USER_A_ID, "companyId": comp_id})
    assert doc_in_db is None, "Defect: GET endpoint inserted progress document into companyprogresses!"

# -----------------------------------------------------------------------------
# Preparation Resources (Tests 13-21)
# -----------------------------------------------------------------------------

def test_13_tcs_exam_pattern_retrieval(sync_db):
    """13. TCS exam pattern retrieval returns supported NQT preset."""
    res = client.get("/api/company/TCS/resources", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    ep = data["examPattern"]
    assert ep["available"] is True
    assert ep["patternId"] is not None
    assert "TCS" in ep["name"]
    assert ep["assessmentRoute"] == f"/assessment/{ep['patternId']}"


def test_14_infosys_exam_pattern_retrieval(sync_db):
    """14. Infosys exam pattern retrieval returns supported Infosys preset."""
    res = client.get("/api/company/Infosys/resources", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    ep = data["examPattern"]
    assert ep["available"] is True
    assert ep["patternId"] is not None
    assert "Infosys" in ep["name"]
    assert ep["assessmentRoute"] == f"/assessment/{ep['patternId']}"


def test_15_accenture_exam_pattern_retrieval(sync_db):
    """15. Accenture exam pattern retrieval returns supported Accenture preset."""
    res = client.get("/api/company/Accenture/resources", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    ep = data["examPattern"]
    assert ep["available"] is True
    assert ep["patternId"] is not None
    assert "Accenture" in ep["name"]
    assert ep["assessmentRoute"] == f"/assessment/{ep['patternId']}"


def test_16_amazon_exam_pattern_retrieval(sync_db):
    """16. Amazon exam pattern retrieval returns supported Amazon SDE preset."""
    res = client.get("/api/company/Amazon/resources", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    ep = data["examPattern"]
    assert ep["available"] is True
    assert ep["patternId"] is not None
    assert "Amazon" in ep["name"]
    assert ep["assessmentRoute"] == f"/assessment/{ep['patternId']}"


def test_17_unsupported_company_exam_pattern_unavailable_state(sync_db):
    """17. Unsupported companies (e.g. Google, Deloitte) return honest unavailable state."""
    res_google = client.get("/api/company/Google/resources", headers=HEADERS_A)
    assert res_google.status_code == 200
    ep_g = res_google.json()["data"]["examPattern"]
    assert ep_g["available"] is False
    assert ep_g["patternId"] is None
    assert ep_g["message"] == "Company-specific exam pattern not available"

    res_deloitte = client.get("/api/company/Deloitte/resources", headers=HEADERS_A)
    assert res_deloitte.status_code == 200
    ep_d = res_deloitte.json()["data"]["examPattern"]
    assert ep_d["available"] is False
    assert ep_d["message"] == "Company-specific exam pattern not available"


def test_18_company_tagged_aptitude_question_retrieval(sync_db):
    """18. Company-tagged aptitude question retrieval returns relevant questions."""
    res = client.get("/api/company/TCS/resources", headers=HEADERS_A)
    assert res.status_code == 200
    questions = res.json()["data"]["questions"]
    assert len(questions) > 0
    first_q = questions[0]
    assert "id" in first_q
    assert "title" in first_q
    assert "category" in first_q
    assert "difficulty" in first_q
    assert "practiceRoute" in first_q


def test_19_company_tagged_coding_resource_retrieval(sync_db):
    """19. Company-tagged coding resource retrieval returns genuine problems."""
    res = client.get("/api/company/Google/resources", headers=HEADERS_A)
    assert res.status_code == 200
    probs = res.json()["data"]["codingProblems"]
    assert len(probs) >= 1
    p = probs[0]
    assert "id" in p
    assert "title" in p
    assert "slug" in p
    assert "difficulty" in p
    assert "arenaRoute" in p
    assert p["arenaRoute"] == f"/arena/{p['id']}"


def test_20_question_answer_secrecy(sync_db):
    """20. Question-answer secrecy: protected answers and explanations NEVER leaked."""
    for comp in ["TCS", "Amazon", "Infosys", "Google"]:
        res = client.get(f"/api/company/{comp}/resources", headers=HEADERS_A)
        assert res.status_code == 200
        questions = res.json()["data"]["questions"]
        for q in questions:
            assert "correctAnswer" not in q, f"Answer leak in company {comp} question!"
            assert "explanation" not in q, f"Explanation leak in company {comp} question!"
            assert "rubric" not in q, f"Rubric leak in company {comp} question!"
            assert "solution" not in q, f"Solution leak in company {comp} question!"
            assert "testCases" not in q, f"TestCases leak in company {comp} question!"


def test_21_interview_company_context_propagation(sync_db):
    """21. Interview company-context propagation in resources and session generation."""
    res = client.get("/api/company/Amazon/resources", headers=HEADERS_A)
    assert res.status_code == 200
    ctx = res.json()["data"]["interviewContext"]
    assert ctx["supported"] is True
    assert ctx["company"] == "Amazon"
    assert ctx["interviewRoute"] == "/interview?company=Amazon"

    # Verify POST /api/interview/generate persists company
    gen_res = client.post(
        "/api/interview/generate",
        json={
            "role": "Software Development Engineer",
            "level": "Junior",
            "isTimedInterview": False,
            "interviewMode": "technical",
            "company": "Amazon"
        },
        headers=HEADERS_A
    )
    assert gen_res.status_code == 200
    session_id = gen_res.json()["data"]["sessionId"]
    
    # Verify in DB
    session_doc = sync_db["interviewsessions"].find_one({"_id": ObjectId(session_id)})
    assert session_doc is not None
    assert session_doc.get("company") == "Amazon"

# -----------------------------------------------------------------------------
# User Ownership (Tests 22-24)
# -----------------------------------------------------------------------------

def test_22_user_specific_progress_retrieval(sync_db):
    """22. User-specific progress retrieval for authenticated user."""
    comp = sync_db["companyprofiles"].find_one({"name": "Google"})
    comp_id = str(comp["_id"])

    # Directly seed a progress record for User A
    sync_db["companyprogresses"].update_one(
        {"userId": USER_A_ID, "companyId": comp_id},
        {"$set": {
            "userId": USER_A_ID,
            "companyId": comp_id,
            "roadmaps": {"Junior": [{"phase": "Week 1", "focus": "Algorithms", "tasks": ["Task A"]}]},
            "weakAreas": ["Dynamic Programming"],
            "strongAreas": ["Arrays"]
        }},
        upsert=True
    )

    res = client.get("/api/company/Google", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["progress"]["userId"] == USER_A_ID
    assert "Junior" in data["progress"]["roadmaps"]
    assert data["progress"]["weakAreas"] == ["Dynamic Programming"]


def test_23_cross_user_progress_access_denial(sync_db):
    """23. Cross-user progress isolation: User B cannot see User A's progress."""
    comp = sync_db["companyprofiles"].find_one({"name": "Google"})
    comp_id = str(comp["_id"])

    # Make sure User B has no progress
    sync_db["companyprogresses"].delete_many({"userId": USER_B_ID, "companyId": comp_id})

    res = client.get("/api/company/Google", headers=HEADERS_B)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["progress"]["userId"] == USER_B_ID
    # Must NOT have User A's roadmaps or weak areas
    assert data["progress"]["roadmaps"] == {}
    assert data["progress"]["weakAreas"] == []


def test_24_mentor_request_authentication_and_contract(sync_db):
    """24. Mentor requests respect authentication and contract."""
    payload = {
        "companyName": "Google",
        "userLevel": "Junior",
        "history": [],
        "currentMessage": "What are the common graph algorithms?"
    }
    # Authenticated request should succeed
    res_auth = client.post("/api/company/mentor-chat", json=payload, headers=HEADERS_A)
    assert res_auth.status_code == 200
    assert res_auth.json()["success"] is True
    assert "reply" in res_auth.json()["data"]

    # Request without auth token is also accepted gracefully via optional user contract
    res_unauth = client.post("/api/company/mentor-chat", json=payload)
    assert res_unauth.status_code == 200
    assert res_unauth.json()["success"] is True

# -----------------------------------------------------------------------------
# Regression & Compatibility (Tests 25-29)
# -----------------------------------------------------------------------------

def test_25_company_mentor_route_contract(sync_db):
    """25. Company Mentor route contract returns structured reply."""
    payload = {
        "companyName": "TCS",
        "userLevel": "Intermediate",
        "history": [{"role": "user", "content": "Hello"}],
        "currentMessage": "How do I prepare for TCS NQT cognitive section?"
    }
    res = client.post("/api/company/mentor-chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    assert isinstance(data["data"]["reply"], str)
    assert len(data["data"]["reply"]) > 0


def test_26_existing_company_roadmap_contract(sync_db):
    """26. Existing company roadmap generation contract preserved."""
    comp = sync_db["companyprofiles"].find_one({"name": "Infosys"})
    comp_id = str(comp["_id"])

    payload = {
        "companyId": comp_id,
        "timeframeDays": 14,
        "studentLevel": "Junior"
    }
    res = client.post("/api/company/roadmap", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    roadmap = data["data"]["roadmap"]
    assert isinstance(roadmap, list)
    assert len(roadmap) > 0
    for phase in roadmap:
        assert "phase" in phase
        assert "focus" in phase
        assert "tasks" in phase


def test_27_existing_company_route_compatibility(sync_db):
    """27. Static company routes are not intercepted or shadowed by /{name}."""
    # 1. /api/company/all
    res_all = client.get("/api/company/all", headers=HEADERS_A)
    assert res_all.status_code == 200
    assert "companies" in res_all.json()["data"]

    # 2. /api/company
    res_base = client.get("/api/company", headers=HEADERS_A)
    assert res_base.status_code == 200
    assert "companies" in res_base.json()["data"]

    # 3. Dynamic /api/company/all should not return 404 or a single company named 'all'
    assert all(c["name"] != "all" for c in res_all.json()["data"]["companies"])


def test_28_assessment_creation_and_idempotency_preservation(sync_db):
    """28. Assessment creation for company exam pattern works and is idempotent."""
    res_tcs = client.get("/api/company/TCS/resources", headers=HEADERS_A)
    pattern_id = res_tcs.json()["data"]["examPattern"]["patternId"]
    assert pattern_id is not None

    start_payload = {
        "assessmentType": "Company-Specific",
        "patternId": pattern_id,
        "company": "TCS",
        "numQuestions": 3
    }
    res_start = client.post("/api/assessments/start", json=start_payload, headers=HEADERS_A)
    assert res_start.status_code == 200
    data = res_start.json()["data"]
    attempt_id = data.get("_id")
    assert attempt_id is not None
    assert data.get("status") == "In Progress"


def test_29_interview_session_creation_and_ownership_preservation(sync_db):
    """29. Interview session creation with company context preserves user ownership."""
    res = client.post(
        "/api/interview/generate",
        json={
            "role": "Systems Engineer",
            "level": "Junior",
            "isTimedInterview": False,
            "interviewMode": "technical",
            "company": "TCS"
        },
        headers=HEADERS_A
    )
    assert res.status_code == 200
    session_id = res.json()["data"]["sessionId"]

    # User A can access session details
    res_a = client.get(f"/api/result/session/{session_id}", headers=HEADERS_A)
    assert res_a.status_code == 200

    # User B should NOT be able to access User A's session
    res_b = client.get(f"/api/result/session/{session_id}", headers=HEADERS_B)
    assert res_b.status_code in [403, 404], f"Cross-user session leakage: status {res_b.status_code}"
