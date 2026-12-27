import os
import pytest
from unittest.mock import patch, AsyncMock
from bson import ObjectId
from pymongo import MongoClient
from fastapi.testclient import TestClient

# Ensure test environment
os.environ["ENVIRONMENT"] = "test"
os.environ["ALLOW_TEST_HEADER_BYPASS"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from main import app
from core.security import create_access_token

client = TestClient(app, raise_server_exceptions=False)

TEST_USER_ID = "6a240f93ad13b23e263211aa"
AUTH_TOKEN = create_access_token({"id": TEST_USER_ID})
AUTH_HEADERS = {
    "Authorization": f"Bearer {AUTH_TOKEN}",
    "x-test-client": "interviewpilot-test-runner"
}

@pytest.fixture
def sync_test_db():
    """Provides a synchronous MongoClient connection strictly to interview_ai_test."""
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = sync_client["interview_ai_test"]
    db["submissions"].delete_many({})
    db["mistakes"].delete_many({})
    db["mistake_effects"].delete_many({})
    yield db
    db["submissions"].delete_many({})
    db["mistakes"].delete_many({})
    db["mistake_effects"].delete_many({})
    sync_client.close()

@pytest.fixture
def synthetic_problem_with_hidden(sync_test_db):
    """Inserts a synthetic coding problem with both visible and hidden test cases into test db."""
    db = sync_test_db
    problem_doc = {
        "_id": ObjectId("675555555555555555555555"),
        "title": "Synthetic Array Peak Finder",
        "type": "coding",
        "difficulty": "Medium",
        "topics": ["Arrays", "Binary Search"],
        "companyTags": ["Google", "Amazon"],
        "description": "Find a peak element in an integer array.",
        "testCases": [
            {
                "input": "1 2 3 1",
                "expectedOutput": "2",
                "isHidden": False
            },
            {
                "input": "1 2 1 3 5 6 4",
                "expectedOutput": "5",
                "isHidden": False
            },
            {
                "input": "10 20 15 2 23 90 67",
                "expectedOutput": "90",
                "isHidden": True
            },
            {
                "input": "100 80 60 50 20",
                "expectedOutput": "100",
                "isHidden": True
            }
        ]
    }
    db["questions"].replace_one({"_id": problem_doc["_id"]}, problem_doc, upsert=True)
    yield problem_doc
    db["questions"].delete_one({"_id": problem_doc["_id"]})


# -------------------------------------------------------------------------
# CONTRACT 1: RUN CODE (Temporary Execution)
# -------------------------------------------------------------------------

def test_run_code_evaluates_only_visible_test_cases(synthetic_problem_with_hidden):
    """Run Code must evaluate only visible test cases (isHidden=false) and ignore hidden ones."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    
    # Mock judge0 to return the exact expected output for visible test cases
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        def side_effect(code, lang, stdin):
            out_map = {"1 2 3 1": "2", "1 2 1 3 5 6 4": "5"}
            return {
                "status": "Accepted",
                "stdout": f"{out_map.get(stdin, 'unknown')}\n",
                "stderr": None,
                "time": "0.02",
                "memory": 1024
            }
        mock_exec.side_effect = side_effect

        res = client.post("/api/coding/execute", json={
            "problemId": prob_id,
            "code": "print('solve')",
            "language": "python"
        }, headers=AUTH_HEADERS)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Accepted"
    assert data["isOfficialSubmission"] is False
    # Problem has 2 visible and 2 hidden. Run code should only evaluate 2 visible.
    assert data["visibleTotalCount"] == 2
    assert data["visiblePassedCount"] == 2
    assert len(data["executionResult"]["testResults"]) == 2
    
    # Assert Judge0 was called exactly 2 times (for 2 visible test cases), NOT 4 times
    assert mock_exec.call_count == 2
    for tc_res in data["executionResult"]["testResults"]:
        assert tc_res["isHidden"] is False
        assert tc_res["input"] is not None
        assert tc_res["expected"] is not None


def test_run_code_zero_database_side_effects(sync_test_db, synthetic_problem_with_hidden):
    """Run Code must NEVER insert rows into db['submissions'] or mutate db['mistakes']."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "999\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res = client.post("/api/coding/execute", json={
            "problemId": prob_id,
            "code": "print(999)",
            "language": "python"
        }, headers=AUTH_HEADERS)

    assert res.status_code == 200
    db = sync_test_db
    sub_count = db["submissions"].count_documents({})
    mistake_count = db["mistakes"].count_documents({})
    
    assert sub_count == 0, f"Run Code violated contract by creating {sub_count} submission records!"
    assert mistake_count == 0, f"Run Code violated contract by creating {mistake_count} mistake records!"


# -------------------------------------------------------------------------
# CONTRACT 2: SUBMIT SOLUTION (Official Solution Submission)
# -------------------------------------------------------------------------

def test_submit_code_requires_authentication(synthetic_problem_with_hidden):
    """Submit endpoint must reject unauthenticated requests with 401."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    res = client.post("/api/coding/submit", json={
        "problemId": prob_id,
        "code": "print(1)",
        "language": "python"
    })
    assert res.status_code == 401


def test_submit_code_evaluates_all_test_cases_and_masks_hidden(synthetic_problem_with_hidden):
    """Submit evaluates all 4 test cases (2 visible + 2 hidden) and masks hidden inputs/outputs."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print(2)",
            "language": "python"
        }, headers=AUTH_HEADERS)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["isOfficialSubmission"] is True
    assert data["hasHiddenTests"] is True
    assert data["hiddenTestsNotice"] is None
    
    # Judge0 must have evaluated all 4 test cases
    assert mock_exec.call_count == 4
    test_results = data["executionResult"]["testResults"]
    assert len(test_results) == 4

    # Verify visible test cases reveal inputs & expectations
    assert test_results[0]["isHidden"] is False
    assert test_results[0]["input"] == "1 2 3 1"
    assert test_results[0]["expected"] == "2"

    # Verify hidden test cases mask inputs and expectations
    assert test_results[2]["isHidden"] is True
    assert test_results[2]["input"] is None
    assert test_results[2]["expected"] is None
    assert test_results[2]["actual"] is None

    assert test_results[3]["isHidden"] is True
    assert test_results[3]["input"] is None
    assert test_results[3]["expected"] is None
    assert test_results[3]["actual"] is None


def test_submit_code_creates_official_submission_record(sync_test_db, synthetic_problem_with_hidden):
    """Submit must persist exactly 1 submission document in db['submissions']."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print(2)",
            "language": "python"
        }, headers=AUTH_HEADERS)

    assert res.status_code == 200
    db = sync_test_db
    submissions = list(db["submissions"].find({"userId": TEST_USER_ID, "problemId": prob_id}))
    assert len(submissions) == 1
    sub = submissions[0]
    assert sub["userId"] == TEST_USER_ID
    assert sub["problemId"] == prob_id
    assert sub["totalTests"] == 4
    assert sub["hasHiddenTests"] is True


def test_submit_code_disclosure_on_visible_only_problems(sync_test_db):
    """If a problem has no hidden test cases, Submit must truthfully disclose this in hiddenTestsNotice."""
    db = sync_test_db
    # Find one of the existing catalog questions
    problem = db["questions"].find_one({"type": {"$in": ["coding", "Coding"]}})
    assert problem is not None
    prob_id = str(problem["_id"])

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "9\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print(9)",
            "language": "python"
        }, headers=AUTH_HEADERS)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["hasHiddenTests"] is False
    assert "Acceptance is currently based on the available visible test cases. Hidden test cases are not configured for this problem." in data["hiddenTestsNotice"]


def test_submit_code_updates_mistakes_on_failure_and_success(sync_test_db, synthetic_problem_with_hidden):
    """Submit must record a mistake on failure, and mark it resolved on subsequent Accepted submission."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    db = sync_test_db

    # 1. Failing submission
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "wrong\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res_fail = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('wrong')",
            "language": "python"
        }, headers=AUTH_HEADERS)

    assert res_fail.status_code == 200
    assert res_fail.json()["data"]["status"] == "Wrong Answer"
    
    # Check mistakes collection
    mistake = db["mistakes"].find_one({"userId": TEST_USER_ID, "topic": "Arrays"})
    assert mistake is not None
    assert mistake["resolved"] is False
    assert mistake["attemptCount"] == 1

    # 2. Passing submission
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        def side_effect(code, lang, stdin):
            expected_map = {
                "1 2 3 1": "2",
                "1 2 1 3 5 6 4": "5",
                "10 20 15 2 23 90 67": "90",
                "100 80 60 50 20": "100"
            }
            out = expected_map.get(stdin, "2")
            return {
                "status": "Accepted",
                "stdout": f"{out}\n",
                "stderr": None,
                "time": "0.01",
                "memory": 1024
            }
        mock_exec.side_effect = side_effect
        
        # Avoid 2-second debounce by modifying code slightly
        res_pass = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "def solve(): return 'peak'",
            "language": "python"
        }, headers=AUTH_HEADERS)

    assert res_pass.status_code == 200
    assert res_pass.json()["data"]["status"] == "Accepted"
    
    # Check mistake marked resolved
    resolved_mistake = db["mistakes"].find_one({"userId": TEST_USER_ID, "topic": "Arrays"})
    assert resolved_mistake is not None
    assert resolved_mistake["resolved"] is True


def test_submit_code_debounce_prevents_duplicate_records(sync_test_db, synthetic_problem_with_hidden):
    """Submitting the exact same code twice within 2 seconds should be debounced and not create duplicate records."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('debounce_test')",
            "language": "python"
        }, headers=AUTH_HEADERS)
        assert res1.status_code == 200

        # Rapid duplicate submission
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('debounce_test')",
            "language": "python"
        }, headers=AUTH_HEADERS)
        assert res2.status_code == 200
        data2 = res2.json()["data"]
        assert data2.get("isDuplicateDebounced") is True

    # Check that exactly 1 submission was persisted
    submissions = list(db["submissions"].find({"userId": TEST_USER_ID, "problemId": prob_id}))
    assert len(submissions) == 1


# -------------------------------------------------------------------------
# CONTRACT 3: ERROR HANDLING & PERSISTENCE SAFETY
# -------------------------------------------------------------------------

def test_submit_code_persistence_failure_raises_error(synthetic_problem_with_hidden):
    """If database write fails, the endpoint must return 500 and not falsely report success."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        with patch("motor.motor_asyncio.AsyncIOMotorCollection.insert_one", side_effect=Exception("Database Write Blocked")):
            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print('persist_fail')",
                "language": "python"
            }, headers=AUTH_HEADERS)
            assert res.status_code == 500


def test_empty_source_code_rejected():
    """Empty or whitespace-only source code must return 400 Bad Request."""
    res_run = client.post("/api/coding/execute", json={
        "code": "   ",
        "language": "python"
    }, headers=AUTH_HEADERS)
    assert res_run.status_code == 400
    assert "Source code is required" in res_run.json().get("detail", "")


def test_judge0_unavailable_graceful_handling(synthetic_problem_with_hidden):
    """When Judge0 returns 'Execution Unavailable', both Run and Submit must communicate this clearly."""
    prob_id = str(synthetic_problem_with_hidden["_id"])
    
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Execution Unavailable",
            "stdout": None,
            "stderr": "Service unconfigured",
            "time": "0.00",
            "memory": 0
        }
        res_run = client.post("/api/coding/execute", json={
            "problemId": prob_id,
            "code": "print(1)",
            "language": "python"
        }, headers=AUTH_HEADERS)
        assert res_run.status_code == 200
        data_run = res_run.json()["data"]
        assert data_run["status"] == "Execution Unavailable"
        assert "Judge0 code execution service is not configured" in data_run["message"]
