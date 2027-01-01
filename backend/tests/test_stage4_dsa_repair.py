import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from unittest.mock import AsyncMock, patch
from starlette.testclient import TestClient
from pymongo import MongoClient
from bson import ObjectId
from main import app
from core.config import settings
from core.security import create_access_token
from services_py.coding_service import coding_service
from services_py.judge0_service import judge0_service

ID_SLIDING_WINDOW = "6a8b006899920ee9b17f74b7"
ID_TWO_POINTERS = "6a8b006899920ee9b17f74bc"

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

# 1. Question retrieval by ID
def test_dsa_question_retrieval_by_id(client):
    for qid, expected_title in [
        (ID_SLIDING_WINDOW, "Maximum Sum Subarray of Size K"),
        (ID_TWO_POINTERS, "Two Sum Target Pair")
    ]:
        resp = client.get(f"/api/coding/problems/{qid}")
        assert resp.status_code == 200, f"Failed to retrieve problem {qid}: {resp.text}"
        data = resp.json()
        assert data.get("success") is True
        problem = data.get("data")
        assert problem is not None
        assert problem["_id"] == qid
        assert problem["title"] == expected_title

# 2. Correct question categorization and metadata integrity
def test_dsa_question_category_and_metadata(client):
    for qid in [ID_SLIDING_WINDOW, ID_TWO_POINTERS]:
        resp = client.get(f"/api/coding/problems/{qid}")
        problem = resp.json()["data"]

        # Category and Type
        assert problem.get("category") == "DSA", f"Problem {qid} category is {problem.get('category')}, expected 'DSA'"
        assert problem.get("type", "").lower() == "coding"
        assert problem.get("difficulty") == "Easy"
        assert problem.get("estimatedTimeSeconds") == 900

        # Constraints
        assert "constraints" in problem
        if isinstance(problem["constraints"], list):
            assert len(problem["constraints"]) > 0
            assert all(isinstance(c, str) and len(c.strip()) > 0 for c in problem["constraints"])
        else:
            assert isinstance(problem["constraints"], str) and len(problem["constraints"].strip()) > 0

        # Examples
        assert "examples" in problem
        assert isinstance(problem["examples"], list)
        assert len(problem["examples"]) >= 2
        for ex in problem["examples"]:
            assert "input" in ex
            assert "output" in ex
            assert "explanation" in ex

        # Solution fields for frontend Solution tab
        assert "optimalSolution" in problem
        assert "bruteForce" in problem
        assert "code" in problem["optimalSolution"]
        assert "timeComplexity" in problem["optimalSolution"]
        assert "spaceComplexity" in problem["optimalSolution"]
        assert "code" in problem["bruteForce"]

# 3. Absence of behavioral interview contamination
def test_elimination_of_behavioral_contamination(sync_db):
    for qid_str in [ID_SLIDING_WINDOW, ID_TWO_POINTERS]:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        assert doc is not None

        # Behavioral MCQ artifact must be unset
        assert "correctAnswer" not in doc, f"Defective field 'correctAnswer' still present in {qid_str}!"

        # Explanation must be algorithmic, not behavioral STAR methodology
        exp = doc.get("explanation", "")
        assert "STAR methodology" not in exp, f"Contaminated STAR explanation in {qid_str}"
        assert "Behavioral interview response" not in exp, f"Contaminated behavioral explanation in {qid_str}"
        assert len(exp) > 20, f"Missing detailed algorithmic explanation in {qid_str}"

        # Options array should not exist or be empty
        assert len(doc.get("options", [])) == 0

# 4. Starter code presence for all supported languages
def test_starter_code_all_supported_languages(client):
    supported_langs = ["python", "javascript", "java", "cpp"]

    for qid, sig_tokens in [
        (ID_SLIDING_WINDOW, ["max_sub_array_of_size_k", "maxSubArrayOfSizeK"]),
        (ID_TWO_POINTERS, ["has_target_pair", "hasTargetPair"])
    ]:
        resp = client.get(f"/api/coding/problems/{qid}")
        problem = resp.json()["data"]
        starter_code = problem.get("starterCode", {})

        for lang in supported_langs:
            assert lang in starter_code, f"Missing starter code for '{lang}' in {qid}"
            code_text = starter_code[lang]
            assert isinstance(code_text, str) and len(code_text.strip()) > 0
            # Check function signature presence
            has_sig = any(sig in code_text for sig in sig_tokens)
            assert has_sig, f"Starter code for '{lang}' in {qid} missing expected function signature {sig_tokens}"

# 5. Test cases structure and parsing
def test_test_cases_structure_and_validity(sync_db):
    for qid_str, expected_min_cases in [
        (ID_SLIDING_WINDOW, 4),
        (ID_TWO_POINTERS, 3)
    ]:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        test_cases = doc.get("testCases", [])
        assert len(test_cases) >= expected_min_cases

        for idx, tc in enumerate(test_cases):
            assert "input" in tc, f"Test case {idx} in {qid_str} missing input"
            assert "expectedOutput" in tc, f"Test case {idx} in {qid_str} missing expectedOutput"
            assert len(tc["input"].strip()) > 0
            assert len(tc["expectedOutput"].strip()) > 0

# 6. Judge0 language mapping resolution
def test_judge0_language_resolution():
    assert judge0_service.resolve_language_id("python") == 71
    assert judge0_service.resolve_language_id("python3") == 71
    assert judge0_service.resolve_language_id("py") == 71
    assert judge0_service.resolve_language_id("javascript") == 63
    assert judge0_service.resolve_language_id("js") == 63
    assert judge0_service.resolve_language_id("java") == 62
    assert judge0_service.resolve_language_id("cpp") == 54
    assert judge0_service.resolve_language_id("c++") == 54
    assert judge0_service.resolve_language_id(71) == 71

    with pytest.raises(ValueError):
        judge0_service.resolve_language_id("unsupported_language_xyz")

# 7. Code execution logic and status evaluation (Mocked for deterministic testing)
@pytest.mark.asyncio
async def test_code_execution_evaluation_logic():
    # Test all-passed scenario
    mock_tc_accepted = {
        "status": "Accepted",
        "stdout": "9\n",
        "stderr": None,
        "time": "0.02",
        "memory": 1024
    }

    # Custom mock that matches expectedOutput for Sliding Window test cases
    async def mock_exec_all_pass(source_code, language, stdin):
        # Sliding Window test outputs: "3 2 1 5 1 3 2" -> "9", "2 2 3 4 1 5" -> "7", "1 5" -> "5", "3 1 2 3" -> "6"
        expected_map = {
            "3 2 1 5 1 3 2": "9",
            "2 2 3 4 1 5": "7",
            "1 10 20 30": "30",
            "4 1 2 3 4": "10"
        }
        return {
            "status": "Accepted",
            "stdout": expected_map.get(stdin.strip(), "9"),
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }

    with patch.object(judge0_service, "execute", side_effect=mock_exec_all_pass):
        res = await coding_service.execute_code(
            user_id=None,
            payload={
                "problemId": ID_SLIDING_WINDOW,
                "language": "python",
                "code": "print('dummy solution')"
            }
        )
        assert res["status"] == "Accepted"
        exec_res = res["executionResult"]
        assert exec_res["passedCount"] == 4
        assert exec_res["failedCount"] == 0
        assert exec_res["totalTests"] == 4

    # Test single-failure scenario (Wrong Answer)
    async def mock_exec_wrong_answer(source_code, language, stdin):
        return {
            "status": "Accepted",
            "stdout": "999",  # wrong output
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }

    with patch.object(judge0_service, "execute", side_effect=mock_exec_wrong_answer):
        res = await coding_service.execute_code(
            user_id=None,
            payload={
                "problemId": ID_SLIDING_WINDOW,
                "language": "python",
                "code": "print('wrong answer')"
            }
        )
        assert res["status"] == "Wrong Answer"
        exec_res = res["executionResult"]
        assert exec_res["passedCount"] == 0
        assert exec_res["failedCount"] == 4

# 8. Code execution API endpoint
def test_code_execution_api_endpoint(client, user_tokens):
    async def mock_exec(source_code, language, stdin):
        return {
            "status": "Accepted",
            "stdout": "1",
            "stderr": None,
            "time": "0.01",
            "memory": 512
        }

    with patch.object(judge0_service, "execute", side_effect=mock_exec):
        payload = {
            "problemId": ID_TWO_POINTERS,
            "language": "python",
            "code": "print(1)"
        }
        resp = client.post("/api/coding/execute", json=payload, headers=user_tokens["headers_a"])
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "executionResult" in data["data"]
        assert "testResults" in data["data"]["executionResult"]

# 9. User submission recording and isolation
def test_submission_and_user_isolation(client, user_tokens, sync_db):
    user_a = user_tokens["user_a_id"]
    user_b = user_tokens["user_b_id"]

    # Clear prior submissions and idempotency claims for these test users
    sync_db["submissions"].delete_many({"userId": {"$in": [user_a, user_b]}})
    sync_db["submission_claims"].delete_many({"userId": {"$in": [user_a, user_b]}})

    prob_a = sync_db["questions"].find_one({"_id": ObjectId(ID_SLIDING_WINDOW)}) or {}
    expected_map_a = {
        (tc.get("input") or ""): (tc.get("expectedOutput") or "")
        for tc in (prob_a.get("testCases") or [])
    }

    async def mock_exec_accept(source_code, language, stdin):
        return {
            "status": "Accepted",
            "stdout": expected_map_a.get(stdin, ""),
            "stderr": None,
            "time": "0.01",
            "memory": 512,
        }

    async def mock_exec_wrong(source_code, language, stdin):
        return {
            "status": "Accepted",
            "stdout": "__WRONG_OUTPUT__",
            "stderr": None,
            "time": "0.01",
            "memory": 512,
        }

    # User A submits (evaluated authoritatively to Accepted via mocked Judge0)
    sub_payload_a = {
        "problemId": ID_SLIDING_WINDOW,
        "code": "def maxSubArrayOfSizeK(): return 9",
        "language": "python"
    }
    with patch.object(judge0_service, "execute", side_effect=mock_exec_accept):
        resp_a = client.post("/api/coding/submissions", json=sub_payload_a, headers=user_tokens["headers_a"])
    assert resp_a.status_code == 200
    assert resp_a.json()["success"] is True

    # User B submits (evaluated authoritatively to Wrong Answer via mocked Judge0)
    sub_payload_b = {
        "problemId": ID_TWO_POINTERS,
        "code": "def hasTargetPair(): return 0",
        "language": "python"
    }
    with patch.object(judge0_service, "execute", side_effect=mock_exec_wrong):
        resp_b = client.post("/api/coding/submissions", json=sub_payload_b, headers=user_tokens["headers_b"])
    assert resp_b.status_code == 200
    assert resp_b.json()["success"] is True

    # Verify database isolation
    subs_a = list(sync_db["submissions"].find({"userId": user_a}))
    subs_b = list(sync_db["submissions"].find({"userId": user_b}))

    assert len(subs_a) == 1
    assert subs_a[0]["problemId"] == ID_SLIDING_WINDOW
    assert subs_a[0]["status"] == "Accepted"

    assert len(subs_b) == 1
    assert subs_b[0]["problemId"] == ID_TWO_POINTERS
    assert subs_b[0]["status"] == "Wrong Answer"

    # Cross-user query must yield 0 records
    assert sync_db["submissions"].count_documents({"userId": user_a, "problemId": ID_TWO_POINTERS}) == 0
    assert sync_db["submissions"].count_documents({"userId": user_b, "problemId": ID_SLIDING_WINDOW}) == 0

# 10. Aptitude practice route strictly excludes DSA coding questions
def test_aptitude_exclusion_of_dsa_questions(client):
    for topic_id in ["sliding-window", "two-pointers"]:
        resp = client.get(f"/api/aptitude/topics/{topic_id}/practice")
        # Since sliding-window and two-pointers are purely coding DSA questions,
        # the aptitude MCQ practice endpoint should either 404 or return 0 questions
        if resp.status_code == 200:
            data = resp.json()
            questions = data.get("data", {}).get("questions", [])
            for q in questions:
                assert q.get("type") != "coding"
                assert q.get("category") != "DSA"
        else:
            assert resp.status_code in [404, 400]

# 11. Problem list retrieval and filtering
def test_dsa_problems_listing_and_filtering(client):
    # Fetch all problems
    resp = client.get("/api/coding/problems")
    assert resp.status_code == 200
    all_problems = resp.json()["data"]
    prob_ids = [p["_id"] for p in all_problems]
    assert ID_SLIDING_WINDOW in prob_ids
    assert ID_TWO_POINTERS in prob_ids

    # Filter by difficulty
    resp_diff = client.get("/api/coding/problems?difficulty=Easy")
    assert resp_diff.status_code == 200
    easy_ids = [p["_id"] for p in resp_diff.json()["data"]]
    assert ID_SLIDING_WINDOW in easy_ids
    assert ID_TWO_POINTERS in easy_ids

    # Filter by company tag
    resp_comp = client.get("/api/coding/problems?company=Google")
    assert resp_comp.status_code == 200
    comp_ids = [p["_id"] for p in resp_comp.json()["data"]]
    assert ID_SLIDING_WINDOW in comp_ids
    assert ID_TWO_POINTERS in comp_ids

# 12. Algorithm assumptions and edge-case behavior
def test_algorithm_assumptions_and_edge_cases():
    # A. Sliding Window:
    # 1. k equals array length
    def max_sub_array(k, arr):
        max_sum = window_sum = window_start = 0
        for window_end in range(len(arr)):
            window_sum += arr[window_end]
            if window_end >= k - 1:
                max_sum = max(max_sum, window_sum)
                window_sum -= arr[window_start]
                window_start += 1
        return max_sum

    assert max_sub_array(3, [2, 3, 4]) == 9
    # 2. k = 1 (single element window)
    assert max_sub_array(1, [5]) == 5
    # 3. Repeated values
    assert max_sub_array(2, [4, 4, 4, 4]) == 8

    # B. Two Sum Target Pair (Two-Pointer on sorted array):
    def has_target_pair(target, arr):
        left, right = 0, len(arr) - 1
        while left < right:
            curr = arr[left] + arr[right]
            if curr == target: return 1
            elif curr < target: left += 1
            else: right -= 1
        return 0

    # 1. No valid pair
    assert has_target_pair(100, [1, 2, 3]) == 0
    # 2. Duplicate elements
    assert has_target_pair(6, [1, 3, 3, 4]) == 1
    # 3. Negative values in sorted array
    assert has_target_pair(0, [-3, -1, 0, 1, 3]) == 1
    # 4. Smallest permitted size (len == 2)
    assert has_target_pair(9, [2, 7]) == 1

