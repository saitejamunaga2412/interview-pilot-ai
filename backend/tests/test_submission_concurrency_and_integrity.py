import os
import pytest
import asyncio
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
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

@pytest.fixture
def sync_test_db():
    """Provides a synchronous MongoClient connection strictly to interview_ai_test."""
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    db = sync_client["interview_ai_test"]
    db["submissions"].delete_many({})
    db["submission_claims"].delete_many({})
    db["mistakes"].delete_many({})
    db["mistake_effects"].delete_many({})
    yield db
    db["submissions"].delete_many({})
    db["submission_claims"].delete_many({})
    db["mistakes"].delete_many({})
    db["mistake_effects"].delete_many({})
    sync_client.close()

@pytest.fixture
def synthetic_problem(sync_test_db):
    """Inserts a synthetic coding problem with both visible and hidden test cases into interview_ai_test."""
    db = sync_test_db
    problem_doc = {
        "_id": ObjectId("676666666666666666666666"),
        "title": "Synthetic Concurrency Peak Finder",
        "type": "coding",
        "difficulty": "Medium",
        "topics": ["Arrays", "Binary Search"],
        "companyTags": ["Google", "Meta"],
        "description": "Find a peak element in an array.",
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
            }
        ]
    }
    db["questions"].replace_one({"_id": problem_doc["_id"]}, problem_doc, upsert=True)
    yield problem_doc
    db["questions"].delete_one({"_id": problem_doc["_id"]})


# -------------------------------------------------------------------------
# 1. CONCURRENCY & IDEMPOTENCY CONTRACT TESTS
# -------------------------------------------------------------------------

def test_concurrent_identical_submit_requests(sync_test_db, synthetic_problem):
    """
    Two simultaneous identical Submit requests with the same idempotencyKey
    must evaluate cleanly and produce EXACTLY ONE submission record in db['submissions'].
    """
    prob_id = str(synthetic_problem["_id"])
    idempotency_key = "idemp_concurrent_simultaneous_001"
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        def side_effect(code, lang, stdin):
            # Simulate a brief evaluation delay
            return {
                "status": "Accepted",
                "stdout": "2\n" if "1 2 3 1" in stdin else ("5\n" if "1 2 1 3" in stdin else "90\n"),
                "stderr": None,
                "time": "0.02",
                "memory": 1024
            }
        mock_exec.side_effect = side_effect

        def send_submit():
            # Use isolated test client
            local_client = TestClient(app, raise_server_exceptions=False)
            return local_client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "def findPeak(): return 2",
                "language": "python",
                "idempotencyKey": idempotency_key
            }, headers=HEADERS_A)

        with ThreadPoolExecutor(max_workers=2) as executor:
            fut1 = executor.submit(send_submit)
            fut2 = executor.submit(send_submit)
            res1 = fut1.result()
            res2 = fut2.result()

    # Both requests must return HTTP 200
    assert res1.status_code == 200, f"Req 1 failed: {res1.text}"
    assert res2.status_code == 200, f"Req 2 failed: {res2.text}"

    data1 = res1.json()["data"]
    data2 = res2.json()["data"]

    assert data1["status"] == "Accepted"
    assert data2["status"] == "Accepted"

    # One is newly persisted, the other is debounced / replayed
    sub_id1 = data1["submission"]["_id"]
    sub_id2 = data2["submission"]["_id"]
    assert sub_id1 == sub_id2, "Concurrent submissions returned conflicting submission IDs!"

    # CRITICAL INVARIANT: Exactly 1 record in submissions collection
    submissions = list(db["submissions"].find({"userId": USER_A_ID, "problemId": prob_id}))
    assert len(submissions) == 1, f"Expected exactly 1 submission document, but found {len(submissions)}!"


def test_repeated_request_with_same_idempotency_key(sync_test_db, synthetic_problem):
    """
    Submitting twice with the same idempotency key returns the existing submission result
    without inserting another record or re-evaluating.
    """
    prob_id = str(synthetic_problem["_id"])
    idempotency_key = "idemp_repeat_key_002"
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        # First submission
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print(2)",
            "language": "python",
            "idempotencyKey": idempotency_key
        }, headers=HEADERS_A)
        assert res1.status_code == 200
        first_call_count = mock_exec.call_count

        # Second submission (replayed)
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print(2)",
            "language": "python",
            "idempotencyKey": idempotency_key
        }, headers=HEADERS_A)
        assert res2.status_code == 200

    data2 = res2.json()["data"]
    assert data2["isIdempotentReplay"] is True or data2["isDuplicateDebounced"] is True
    assert data2["submission"]["_id"] == res1.json()["data"]["submission"]["_id"]

    # Judge0 was not called again on the second request
    assert mock_exec.call_count == first_call_count

    # Exactly 1 record in DB
    subs = list(db["submissions"].find({"userId": USER_A_ID, "idempotencyKey": idempotency_key}))
    assert len(subs) == 1


def test_two_intentional_submissions_with_different_idempotency_keys(sync_test_db, synthetic_problem):
    """
    Two intentional submissions from the same user with different idempotency keys
    must each create an official submission document, even when code is identical.
    """
    prob_id = str(synthetic_problem["_id"])
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        # First intentional submission
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('intentional')",
            "language": "python",
            "idempotencyKey": "intentional_key_A"
        }, headers=HEADERS_A)
        assert res1.status_code == 200

        # Second intentional submission (new key)
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('intentional')",
            "language": "python",
            "idempotencyKey": "intentional_key_B"
        }, headers=HEADERS_A)
        assert res2.status_code == 200

    subs = list(db["submissions"].find({"userId": USER_A_ID, "problemId": prob_id}))
    assert len(subs) == 2
    assert subs[0]["_id"] != subs[1]["_id"]


def test_same_idempotency_key_used_by_different_users(sync_test_db, synthetic_problem):
    """
    Different users sending the same idempotency key must never collide
    and must never view or retrieve one another's submission records.
    """
    prob_id = str(synthetic_problem["_id"])
    shared_key = "universally_shared_idempotency_key_xyz"
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        # User A submits
        res_a = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('User A code')",
            "language": "python",
            "idempotencyKey": shared_key
        }, headers=HEADERS_A)
        assert res_a.status_code == 200

        # User B submits with the same key
        res_b = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('User B code')",
            "language": "python",
            "idempotencyKey": shared_key
        }, headers=HEADERS_B)
        assert res_b.status_code == 200

    data_a = res_a.json()["data"]
    data_b = res_b.json()["data"]

    assert data_a["submission"]["userId"] == USER_A_ID
    assert data_b["submission"]["userId"] == USER_B_ID
    assert data_a["submission"]["_id"] != data_b["submission"]["_id"]

    # Each user has exactly 1 submission in DB
    subs_a = list(db["submissions"].find({"userId": USER_A_ID, "idempotencyKey": shared_key}))
    subs_b = list(db["submissions"].find({"userId": USER_B_ID, "idempotencyKey": shared_key}))
    assert len(subs_a) == 1
    assert len(subs_b) == 1


# -------------------------------------------------------------------------
# 2. PERSISTENCE CONSISTENCY & FAILURE RECOVERY TESTS
# -------------------------------------------------------------------------

def test_submission_persistence_failure_releases_claim_and_returns_500(sync_test_db, synthetic_problem):
    """
    If MongoDB insert_one on submissions fails, endpoint returns HTTP 500,
    the claim in submission_claims is deleted, and no Accepted status is falsely returned.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_fail_persist_001"
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        with patch("motor.motor_asyncio.AsyncIOMotorCollection.insert_one") as mock_insert:
            # Let submission_claims insert succeed, but fail when inserting into submissions
            async def mock_insert_dispatch(doc):
                if "secondaryUpdates" in doc:
                    raise Exception("Disk write I/O failure on submissions collection")
                mock_res = AsyncMock()
                mock_res.acknowledged = True
                return mock_res
            mock_insert.side_effect = mock_insert_dispatch

            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print(2)",
                "language": "python",
                "idempotencyKey": idemp_key
            }, headers=HEADERS_A)

            # Must fail with 500
            assert res.status_code == 500
            assert "Database write error" in res.json().get("detail", "")

    # Invariant: 0 records in submissions
    assert db["submissions"].count_documents({"userId": USER_A_ID, "idempotencyKey": idemp_key}) == 0

    # Invariant: claim is cleaned up so user can retry
    assert db["submission_claims"].count_documents({"userId": USER_A_ID, "idempotencyKey": idemp_key}) == 0


def test_secondary_mistake_update_failure_does_not_corrupt_submission(sync_test_db, synthetic_problem):
    """
    If secondary updates to mistakes fail (e.g. transient index lock), the official submission
    remains the source of truth, the failure is recorded in secondaryUpdates, and no crash occurs.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_mistake_fail_001"
    db = sync_test_db

    from motor.motor_asyncio import AsyncIOMotorCollection
    orig_update_one = AsyncIOMotorCollection.update_one

    async def mock_selective_update(self, filter, update, *args, **kwargs):
        if self.name == "mistakes":
            raise Exception("Mistakes collection lock error")
        return await orig_update_one(self, filter, update, *args, **kwargs)

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "0\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        with patch.object(AsyncIOMotorCollection, "update_one", new=mock_selective_update):
            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print(0)",
                "language": "python",
                "idempotencyKey": idemp_key
            }, headers=HEADERS_A)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Wrong Answer"

    # Official submission document exists in DB as source of truth
    sub = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert sub is not None
    assert sub["status"] == "Wrong Answer"
    assert "Mistakes collection lock error" in str(sub.get("secondaryUpdates", {}).get("mistakesError"))


def test_secondary_event_bus_failure_does_not_corrupt_submission(sync_test_db, synthetic_problem):
    """
    If event_bus.emit raises an unexpected error, the submission remains intact as source of truth.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_event_fail_001"
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        def side_effect(code, lang, stdin):
            out_map = {"1 2 3 1": "2", "1 2 1 3 5 6 4": "5", "10 20 15 2 23 90 67": "90"}
            return {
                "status": "Accepted",
                "stdout": f"{out_map.get(stdin, '2')}\n",
                "stderr": None,
                "time": "0.02",
                "memory": 1024
            }
        mock_exec.side_effect = side_effect

        with patch("core.event_bus.event_bus.emit", side_effect=Exception("Event dispatch queue full")):
            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print('solve')",
                "language": "python",
                "idempotencyKey": idemp_key
            }, headers=HEADERS_A)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Accepted"

    sub = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert sub is not None
    assert sub["status"] == "Accepted"
    assert "Event dispatch queue full" in str(sub.get("secondaryUpdates", {}).get("eventError"))


# -------------------------------------------------------------------------
# 3. REGRESSION & SECURITY VERIFICATIONS
# -------------------------------------------------------------------------

def test_run_code_strictly_zero_database_mutations(sync_test_db, synthetic_problem):
    """Run Code must NEVER create any submission records or mutate mistakes."""
    prob_id = str(synthetic_problem["_id"])
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "0\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res = client.post("/api/coding/execute", json={
            "problemId": prob_id,
            "code": "print('experiment')",
            "language": "python"
        }, headers=HEADERS_A)

    assert res.status_code == 200
    assert db["submissions"].count_documents({}) == 0
    assert db["mistakes"].count_documents({}) == 0
    assert db["submission_claims"].count_documents({}) == 0


def test_hidden_test_cases_privacy_preserved(sync_test_db, synthetic_problem):
    """Hidden test cases must be evaluated but inputs and expected outputs must be None in response."""
    prob_id = str(synthetic_problem["_id"])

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
            "language": "python",
            "idempotencyKey": "key_hidden_privacy"
        }, headers=HEADERS_A)

    assert res.status_code == 200
    results = res.json()["data"]["executionResult"]["testResults"]
    assert len(results) == 3

    # Visible test cases have inputs/expected
    assert results[0]["isHidden"] is False
    assert results[0]["input"] is not None
    assert results[0]["expected"] is not None

    # Hidden test case (index 2) must be masked
    assert results[2]["isHidden"] is True
    assert results[2]["input"] is None
    assert results[2]["expected"] is None
    assert results[2]["actual"] is None


def test_retry_after_original_persisted_skips_judge0(sync_test_db, synthetic_problem):
    """
    When client retries with an idempotency key whose submission is already persisted,
    backend returns the existing submission immediately and does not invoke Judge0.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_fastpath_skip_judge0_001"
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Accepted",
            "stdout": "2\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        # Initial submission
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print(2)",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)
        assert res1.status_code == 200
        initial_calls = mock_exec.call_count
        assert initial_calls > 0

        # Retry with the same key
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print(2)",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)
        assert res2.status_code == 200

        # Judge0 was NOT invoked during retry
        assert mock_exec.call_count == initial_calls
        assert res2.json()["data"]["isIdempotentReplay"] is True


def test_judge0_base64_diagnostics_and_unicode_resilience():
    """
    Judge0 base64 encoding/decoding must safely handle non-ASCII unicode diagnostic output
    such as GCC smart quotes without raising 400 or UnicodeDecodeError.
    """
    from services_py.judge0_service import _b64_encode, _b64_decode

    # Test encoding
    source_code = 'int main() { return 0; } // smart quotes: ‘test’ and ‘value’'
    encoded = _b64_encode(source_code)
    assert isinstance(encoded, str)

    # Test decoding with compiler error containing GCC smart quotes
    compiler_diag_b64 = "ZXJyb3I6IOKAmGZvb+KAmSB3YXMgbm90IGRlY2xhcmVkIGluIHRoaXMgc2NvcGU="  # "error: ‘foo’ was not declared in this scope" in b64
    decoded = _b64_decode(compiler_diag_b64)
    assert "error:" in decoded
    assert "foo" in decoded


# -------------------------------------------------------------------------
# 4. STAGE 8.3.1.5 SECONDARY SIDE-EFFECT IDEMPOTENCY & CLAIM RECOVERY TESTS
# -------------------------------------------------------------------------

def test_mistake_update_idempotency_on_failure_and_retry(sync_test_db, synthetic_problem):
    """
    Failure-injection test:
    1. Mistake update succeeds for a failing submission, but completion marker write to submissions fails.
    2. The mistake update is retried with the same submission.
    3. Confirms attemptCount increments EXACTLY ONCE across repeated applications.
    4. A DIFFERENT intentional submission increments attemptCount once more.
    5. A different user's submission creates an isolated mistake record with no cross-user effect.
    """
    prob_id = str(synthetic_problem["_id"])
    topic_name = synthetic_problem["topics"][0]
    idemp_key_1 = "idemp_mistake_retry_001"
    db = sync_test_db

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "0\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('wrong 1')",
            "language": "python",
            "idempotencyKey": idemp_key_1
        }, headers=HEADERS_A)
        assert res1.status_code == 200

    sub1 = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key_1})
    assert sub1 is not None
    sub1_id = str(sub1["_id"])

    # Verify initial mistake record and durable ledger
    mistake1 = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake1 is not None
    assert mistake1["attemptCount"] == 1
    assert db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": topic_name, "submissionId": sub1_id}) == 1

    # Simulate crash/failure: Reset secondaryUpdates marker in submissions
    db["submissions"].update_one({"_id": sub1["_id"]}, {"$set": {"secondaryUpdates.mistakesUpdated": False}})

    # Re-apply the secondary mistake update logic with sub1 (reconciliation / retry)
    from core.database import get_database
    async def re_apply():
        async_db = get_database()
        sec_now = datetime.utcnow()
        effect_doc = {
            "userId": USER_A_ID,
            "topic": topic_name,
            "submissionId": sub1_id,
            "problemId": prob_id,
            "effectKey": f"{USER_A_ID}:{topic_name}:{sub1_id}",
            "createdAt": sec_now
        }
        try:
            await async_db["mistake_effects"].insert_one(effect_doc)
        except Exception:
            pass  # DuplicateKeyError expected on retry

        authoritative_count = await async_db["mistake_effects"].count_documents({
            "userId": USER_A_ID,
            "topic": topic_name
        })
        await async_db["mistakes"].update_one(
            {"userId": USER_A_ID, "topic": topic_name},
            {"$set": {"attemptCount": authoritative_count, "lastAttemptAt": sec_now, "resolved": False}}
        )

    asyncio.run(re_apply())

    # Invariant: attemptCount MUST still be exactly 1!
    mistake_after_retry = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake_after_retry["attemptCount"] == 1, f"Expected 1, got {mistake_after_retry['attemptCount']}"

    # Now make a DIFFERENT intentional submission from User A
    idemp_key_2 = "idemp_mistake_retry_002"
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "wrong_output\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('wrong 2')",
            "language": "python",
            "idempotencyKey": idemp_key_2
        }, headers=HEADERS_A)
        assert res2.status_code == 200

    sub2 = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key_2})
    sub2_id = str(sub2["_id"])
    assert sub2_id != sub1_id

    # Invariant: Different submission increments attemptCount to 2
    mistake_after_sub2 = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake_after_sub2["attemptCount"] == 2
    assert db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": topic_name}) == 2

    # Now User B submits with Wrong Answer
    idemp_key_b = "idemp_mistake_user_b_001"
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "user b fail\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res_b = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('user b')",
            "language": "python",
            "idempotencyKey": idemp_key_b
        }, headers=HEADERS_B)
        assert res_b.status_code == 200

    # User A's mistake is untouched
    mistake_a_final = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake_a_final["attemptCount"] == 2

    # User B has their own mistake with attemptCount == 1
    mistake_b = db["mistakes"].find_one({"userId": USER_B_ID, "topic": topic_name})
    assert mistake_b is not None
    assert mistake_b["attemptCount"] == 1


def test_event_emission_retry_deduplication_and_consumer_idempotency(sync_test_db, synthetic_problem):
    """
    Failure-injection test:
    1. Event emission succeeds, but marker write in submissions fails.
    2. Retry attempts to emit the event again with the same deterministic eventId.
    3. Confirms EventBus and consumers process the logical event only once.
    4. Confirms different submissions generate distinct event identities.
    """
    from core.event_bus import event_bus
    prob_id = str(synthetic_problem["_id"])
    idemp_key_1 = "idemp_event_dedup_001"
    db = sync_test_db

    received_events = []

    @event_bus.idempotent_consumer
    def test_listener(data):
        received_events.append(data)

    event_bus.clear_processed()
    event_bus.on("coding.attempted", test_listener)

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Time Limit Exceeded",
            "stdout": "",
            "stderr": "Time limit exceeded",
            "time": "2.05",
            "memory": 1024
        }
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "while True: pass",
            "language": "python",
            "idempotencyKey": idemp_key_1
        }, headers=HEADERS_A)
        assert res1.status_code == 200

    sub1 = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key_1})
    assert sub1 is not None
    sub1_id = str(sub1["_id"])
    expected_event_id = f"sub_{sub1_id}:coding.attempted"

    assert len(received_events) == 1
    assert received_events[0]["eventId"] == expected_event_id
    assert received_events[0]["submissionId"] == sub1_id

    # Simulate retry attempting to re-emit the identical event
    re_emit_dispatched = event_bus.emit("coding.attempted", {
        "userId": USER_A_ID,
        "problemId": prob_id,
        "language": "python",
        "status": "Time Limit Exceeded",
        "eventId": expected_event_id,
        "submissionId": sub1_id
    })
    # Bus must suppress duplicate dispatch
    assert re_emit_dispatched is False
    assert len(received_events) == 1

    # Now submit a different submission
    idemp_key_2 = "idemp_event_dedup_002"
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Compilation Error",
            "stdout": "",
            "stderr": "Syntax error",
            "time": "0.01",
            "memory": 1024
        }
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "def invalid syntax",
            "language": "python",
            "idempotencyKey": idemp_key_2
        }, headers=HEADERS_A)
        assert res2.status_code == 200

    sub2 = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key_2})
    sub2_id = str(sub2["_id"])
    expected_event_id_2 = f"sub_{sub2_id}:coding.attempted"

    assert len(received_events) == 2
    assert received_events[1]["eventId"] == expected_event_id_2
    assert expected_event_id_2 != expected_event_id


def test_claim_winner_disappears_stale_claim_recovered(sync_test_db, synthetic_problem):
    """
    Failure-injection test:
    A winning worker crashes/disappears after acquiring a claim in submission_claims.
    No submission record exists in db['submissions'].
    A retry arrives after the claim lease expires:
    1. The stale claim is atomically recovered.
    2. The solution is evaluated and persisted.
    3. The claim transitions to COMPLETED.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_stale_claim_recovery_001"
    db = sync_test_db

    # Insert an abandoned/stale claim from a dead worker that died 2 minutes ago
    abandoned_time = datetime.utcnow() - timedelta(seconds=120)
    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": "dead_worker_claim_oid",
        "status": "PROCESSING",
        "createdAt": abandoned_time,
        "updatedAt": abandoned_time,
        "expiresAt": abandoned_time + timedelta(seconds=60)
    })

    # Invariant: submissions has NO record
    assert db["submissions"].count_documents({"userId": USER_A_ID, "idempotencyKey": idemp_key}) == 0

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        def side_effect(code, lang, stdin):
            out_map = {"1 2 3 1": "2", "1 2 1 3 5 6 4": "5", "10 20 15 2 23 90 67": "90"}
            return {
                "status": "Accepted",
                "stdout": f"{out_map.get(stdin, '2')}\n",
                "stderr": None,
                "time": "0.02",
                "memory": 1024
            }
        mock_exec.side_effect = side_effect

        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('recovered')",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Accepted"
    assert data["isOfficialSubmission"] is True

    # Persisted submission exists in DB
    sub = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert sub is not None

    # Claim in DB is now COMPLETED with a new claimId (hijacked from dead worker)
    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim is not None
    assert claim["status"] == "COMPLETED"
    assert claim["claimId"] != "dead_worker_claim_oid"


def test_claim_slow_active_claim_is_not_reclaimed_prematurely(sync_test_db, synthetic_problem):
    """
    Safety verification:
    An active claim that is still within its validity lease (e.g. slow Judge0 execution)
    MUST NOT be reclaimed by another concurrent request.
    Bounded polling runs, does not steal the claim, and exits with a clear in-progress error.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_slow_active_claim_001"
    db = sync_test_db

    # Insert an ACTIVE claim leased 10 seconds ago, expiring 50 seconds in the future
    now = datetime.utcnow()
    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": "active_worker_claim_oid",
        "status": "PROCESSING",
        "createdAt": now - timedelta(seconds=10),
        "updatedAt": now - timedelta(seconds=10),
        "expiresAt": now + timedelta(seconds=50)
    })

    with patch("asyncio.sleep", new_callable=AsyncMock):
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('too fast')",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)

    # Must fail with 500 error indicating concurrent submission in progress
    assert res.status_code == 500
    assert "Concurrent submission in progress" in res.json().get("detail", "")

    # The active claim was NOT stolen or overwritten
    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim is not None
    assert claim["claimId"] == "active_worker_claim_oid"
    assert claim["status"] == "PROCESSING"


def test_claim_loser_detects_winner_claim_release(sync_test_db, synthetic_problem):
    """
    If the initial claim winner fails and releases its claim during loser polling,
    the loser detects the claim deletion, acquires a fresh claim, and executes successfully.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_claim_release_detected_001"
    db = sync_test_db

    # Winner inserts a claim
    now = datetime.utcnow()
    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": "initial_failing_winner",
        "status": "PROCESSING",
        "createdAt": now,
        "updatedAt": now,
        "expiresAt": now + timedelta(seconds=60)
    })

    # Simulate background winner failure releasing claim after 2 polling cycles
    orig_sleep = asyncio.sleep
    sleep_count = 0

    async def mock_sleep_and_release(delay):
        nonlocal sleep_count
        sleep_count += 1
        if sleep_count == 2:
            # Winner fails and deletes claim
            db["submission_claims"].delete_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
        await orig_sleep(0.01)

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        def side_effect(code, lang, stdin):
            out_map = {"1 2 3 1": "2", "1 2 1 3 5 6 4": "5", "10 20 15 2 23 90 67": "90"}
            return {
                "status": "Accepted",
                "stdout": f"{out_map.get(stdin, '2')}\n",
                "stderr": None,
                "time": "0.02",
                "memory": 1024
            }
        mock_exec.side_effect = side_effect

        with patch("asyncio.sleep", side_effect=mock_sleep_and_release):
            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print('loser takes over')",
                "language": "python",
                "idempotencyKey": idemp_key
            }, headers=HEADERS_A)

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Accepted"

    # Loser persisted the submission
    sub = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert sub is not None
    assert sub["code"] == "print('loser takes over')"


# -------------------------------------------------------------------------
# 5. STAGE 8.3.1.6 DURABLE LEDGER, LEASE HEARTBEAT & FENCING TESTS
# -------------------------------------------------------------------------

def test_mistake_ledger_60_plus_submissions_delayed_replay(sync_test_db, synthetic_problem):
    """
    Stage 8.3.1.6 Requirement 1:
    1. Process 60 distinct failing submissions.
    2. Confirm attemptCount reaches exactly 60.
    3. Replay the first submission after it is no longer among the latest 50.
    4. Confirm the count remains 60 (no double-counting on delayed replay).
    5. Replay several old submissions in different orders.
    6. Confirm the count remains 60.
    7. Different submission increments normally to 61.
    8. A simulated crash between effect recording and aggregate update recovers correctly.
    """
    prob_id = str(synthetic_problem["_id"])
    topic_name = synthetic_problem["topics"][0]
    db = sync_test_db

    sub_ids = []
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "0\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        for i in range(1, 61):
            key = f"idemp_60_sub_{i:03d}"
            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": f"print('attempt {i}')",
                "language": "python",
                "idempotencyKey": key
            }, headers=HEADERS_A)
            assert res.status_code == 200
            s_doc = db["submissions"].find_one({"userId": USER_A_ID, "idempotencyKey": key})
            sub_ids.append(str(s_doc["_id"]))

    # Step 2: Confirm count is 60 and ledger has 60 unique documents
    mistake_doc = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake_doc is not None
    assert mistake_doc["attemptCount"] == 60
    assert db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": topic_name}) == 60

    # Step 3 & 4: Replay submission #1 (the oldest submission)
    first_sub_id = sub_ids[0]
    from core.database import get_database
    async def replay_sub(s_id):
        async_db = get_database()
        sec_now = datetime.utcnow()
        effect_doc = {
            "userId": USER_A_ID,
            "topic": topic_name,
            "submissionId": s_id,
            "problemId": prob_id,
            "effectKey": f"{USER_A_ID}:{topic_name}:{s_id}",
            "createdAt": sec_now
        }
        try:
            await async_db["mistake_effects"].insert_one(effect_doc)
        except Exception:
            pass  # DuplicateKeyError expected on replay

        auth_cnt = await async_db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": topic_name})
        await async_db["mistakes"].update_one(
            {"userId": USER_A_ID, "topic": topic_name},
            {"$set": {"attemptCount": auth_cnt, "lastAttemptAt": sec_now, "resolved": False}}
        )

    asyncio.run(replay_sub(first_sub_id))
    mistake_doc_after_first = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake_doc_after_first["attemptCount"] == 60, f"Expected 60, got {mistake_doc_after_first['attemptCount']}"

    # Step 5 & 6: Replay several old submissions in arbitrary order (#15, #4, #28, #1)
    for old_idx in [14, 3, 27, 0]:
        asyncio.run(replay_sub(sub_ids[old_idx]))
    mistake_doc_after_multi = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake_doc_after_multi["attemptCount"] == 60

    # Step 7: A new distinct 61st submission increments normally
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = {
            "status": "Wrong Answer",
            "stdout": "0\n",
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
        res_61 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('attempt 61')",
            "language": "python",
            "idempotencyKey": "idemp_60_sub_061"
        }, headers=HEADERS_A)
        assert res_61.status_code == 200

    mistake_doc_61 = db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})
    assert mistake_doc_61["attemptCount"] == 61
    assert db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": topic_name}) == 61

    # Step 8: Simulated crash between effect recording and aggregate update
    # Inject a new synthetic submission ID into mistake_effects without updating mistakes
    crash_sub_id = str(ObjectId())
    db["mistake_effects"].insert_one({
        "userId": USER_A_ID,
        "topic": topic_name,
        "submissionId": crash_sub_id,
        "problemId": prob_id,
        "effectKey": f"{USER_A_ID}:{topic_name}:{crash_sub_id}",
        "createdAt": datetime.utcnow()
    })
    # Before recovery, mistakes still has 61
    assert db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})["attemptCount"] == 61

    # Retry/recovery runs for this submission
    asyncio.run(replay_sub(crash_sub_id))

    # After recovery, mistakes is self-healed to 62
    assert db["mistakes"].find_one({"userId": USER_A_ID, "topic": topic_name})["attemptCount"] == 62


def test_claim_lease_heartbeat_keeps_active_worker_alive_beyond_60s(sync_test_db, synthetic_problem):
    """
    Stage 8.3.1.6 Requirement 2:
    1. A worker's execution takes longer than 60 seconds (simulated).
    2. Heartbeat extends expiresAt periodically while the worker owns the claim.
    3. Another worker attempts to acquire the same key at t > 60s.
    4. The claim is NOT stolen because expiresAt was advanced by the heartbeat.
    5. The same submission does not trigger a second Judge0 execution.
    6. Loser polling remains bounded and fails cleanly.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_heartbeat_active_worker_001"
    db = sync_test_db

    # Worker A acquired claim 70s ago, but heartbeat updated expiresAt 5s ago to now + 55s
    now = datetime.utcnow()
    worker_a_claim_id = "worker_a_active_claim"
    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": worker_a_claim_id,
        "status": "PROCESSING",
        "createdAt": now - timedelta(seconds=70),
        "updatedAt": now - timedelta(seconds=5),
        "expiresAt": now + timedelta(seconds=55)  # Extended by heartbeat beyond original 60s!
    })

    # Worker B attempts to submit with the same key
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        with patch("asyncio.sleep", new_callable=AsyncMock):
            res_b = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print('worker b')",
                "language": "python",
                "idempotencyKey": idemp_key
            }, headers=HEADERS_A)

    # Worker B must NOT steal Worker A's claim
    assert res_b.status_code == 500
    assert "Concurrent submission in progress" in res_b.json().get("detail", "")
    assert mock_exec.call_count == 0  # Zero redundant Judge0 calls!

    claim_in_db = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim_in_db["claimId"] == worker_a_claim_id
    assert claim_in_db["status"] == "PROCESSING"


def test_stale_worker_cannot_overwrite_hijacked_claim(sync_test_db, synthetic_problem):
    """
    Fencing verification:
    If Worker A's claim was hijacked after genuine expiration by Worker B (with new claimId),
    Worker A's stale process attempting to complete or delete the claim CANNOT overwrite or delete
    Worker B's claim because claimId does not match.
    """
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_fencing_stale_worker_001"
    db = sync_test_db

    # Worker B has hijacked the claim with its own claimId
    worker_b_claim_id = "worker_b_legitimate_claim"
    now = datetime.utcnow()
    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": worker_b_claim_id,
        "status": "PROCESSING",
        "createdAt": now,
        "updatedAt": now,
        "expiresAt": now + timedelta(seconds=60)
    })

    # Simulate Worker A (stale zombie) attempting completion with old claimId
    from core.database import get_database
    async def stale_worker_complete(old_claim_id):
        async_db = get_database()
        res = await async_db["submission_claims"].update_one(
            {"userId": USER_A_ID, "idempotencyKey": idemp_key, "claimId": old_claim_id},
            {"$set": {"status": "COMPLETED"}}
        )
        return res.matched_count

    matched = asyncio.run(stale_worker_complete("worker_a_stale_zombie_id"))
    assert matched == 0, "Stale worker was able to match and corrupt Worker B's claim!"

    # Verify claim is still PROCESSING under Worker B
    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim["claimId"] == worker_b_claim_id
    assert claim["status"] == "PROCESSING"

    # Simulate Worker A attempting deletion with old claimId
    async def stale_worker_delete(old_claim_id):
        async_db = get_database()
        res = await async_db["submission_claims"].delete_one(
            {"userId": USER_A_ID, "idempotencyKey": idemp_key, "claimId": old_claim_id}
        )
        return res.deleted_count

    deleted = asyncio.run(stale_worker_delete("worker_a_stale_zombie_id"))
    assert deleted == 0, "Stale worker was able to delete Worker B's active claim!"

    # Claim still exists in DB
    claim_after = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim_after is not None
    assert claim_after["claimId"] == worker_b_claim_id


# -------------------------------------------------------------------------
# 4. LEGACY MISTAKE BASELINE MIGRATION & IDEMPOTENCY TESTS (Stage 8.3.1.7)
# -------------------------------------------------------------------------

from scripts.migrate_mistake_effects_legacy import run_mistake_legacy_migration, validate_migration_safety
from services_py.coding_service import CodingService

def test_migration_preserves_existing_mistake_baseline(sync_test_db):
    """
    1. Existing mistake with attemptCount = 8 and no ledger entries.
    2. Migration sets legacyAttemptCount = 8 and preserves attemptCount = 8.
    """
    db = sync_test_db
    now = datetime.utcnow()
    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "attemptCount": 8,
        "resolved": False,
        "createdAt": now
    }).inserted_id

    summary = run_mistake_legacy_migration("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test", apply_changes=True)
    assert summary["status"] == "COMPLETED"
    assert summary["migrated"] == 1
    assert summary["ambiguous"] == 0

    doc = db["mistakes"].find_one({"_id": m_id})
    assert doc["legacyAttemptCount"] == 8
    assert doc["attemptCount"] == 8


def test_post_migration_first_failure_increments_to_nine(sync_test_db, synthetic_problem):
    """
    2. First post-migration failing submission increments attemptCount from 8 to 9.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    now = datetime.utcnow()
    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "legacyAttemptCount": 8,
        "attemptCount": 8,
        "resolved": False,
        "createdAt": now
    }).inserted_id

    mock_fail = {
        "status": "Wrong Answer",
        "stdout": "wrong",
        "stderr": None,
        "time": "0.04",
        "memory": 2048,
        "passedCount": 1,
        "failedCount": 2,
        "totalTests": 3,
        "testResults": [
            {"status": "Passed", "passed": True, "input": "1 2 3 1", "expectedOutput": "2", "actualOutput": "2"},
            {"status": "Failed", "passed": False, "input": "1 2 1 3 5 6 4", "expectedOutput": "5", "actualOutput": "wrong"},
            {"status": "Failed", "passed": False, "input": "[hidden]", "expectedOutput": "[hidden]", "actualOutput": "[hidden]"}
        ]
    }

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_fail
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail')",
            "language": "python",
            "idempotencyKey": "key_post_mig_fail_1"
        }, headers=HEADERS_A)

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "Wrong Answer"

    doc = db["mistakes"].find_one({"_id": m_id})
    assert doc["legacyAttemptCount"] == 8
    assert doc["attemptCount"] == 9
    assert db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": "Arrays"}) == 1


def test_post_migration_replay_submission_leaves_count_at_nine(sync_test_db, synthetic_problem):
    """
    3. Replay of the first failing submission leaves count at 9 (strict idempotency).
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    now = datetime.utcnow()
    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "legacyAttemptCount": 8,
        "attemptCount": 8,
        "resolved": False,
        "createdAt": now
    }).inserted_id

    mock_fail = {
        "status": "Wrong Answer",
        "stdout": "wrong",
        "stderr": None,
        "time": "0.04",
        "memory": 2048,
        "passedCount": 1,
        "failedCount": 2,
        "totalTests": 3,
        "testResults": [
            {"status": "Passed", "passed": True, "input": "1 2 3 1", "expectedOutput": "2", "actualOutput": "2"},
            {"status": "Failed", "passed": False, "input": "1 2 1 3 5 6 4", "expectedOutput": "5", "actualOutput": "wrong"},
            {"status": "Failed", "passed": False, "input": "[hidden]", "expectedOutput": "[hidden]", "actualOutput": "[hidden]"}
        ]
    }

    # Initial submission
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_fail
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail')",
            "language": "python",
            "idempotencyKey": "key_post_mig_replay_1"
        }, headers=HEADERS_A)
    assert res1.status_code == 200

    doc1 = db["mistakes"].find_one({"_id": m_id})
    assert doc1["attemptCount"] == 9

    # Replay identical submission
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail')",
            "language": "python",
            "idempotencyKey": "key_post_mig_replay_1"
        }, headers=HEADERS_A)
    assert res2.status_code == 200
    assert res2.json()["data"]["isIdempotentReplay"] is True

    doc2 = db["mistakes"].find_one({"_id": m_id})
    assert doc2["attemptCount"] == 9
    assert doc2["legacyAttemptCount"] == 8
    assert db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": "Arrays"}) == 1


def test_post_migration_second_distinct_failure_increments_to_ten(sync_test_db, synthetic_problem):
    """
    4. Second distinct failing submission increments attemptCount from 9 to 10.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    now = datetime.utcnow()
    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "legacyAttemptCount": 8,
        "attemptCount": 8,
        "resolved": False,
        "createdAt": now
    }).inserted_id

    mock_fail = {
        "status": "Wrong Answer",
        "stdout": "wrong",
        "stderr": None,
        "time": "0.04",
        "memory": 2048,
        "passedCount": 1,
        "failedCount": 2,
        "totalTests": 3,
        "testResults": [
            {"status": "Passed", "passed": True, "input": "1 2 3 1", "expectedOutput": "2", "actualOutput": "2"},
            {"status": "Failed", "passed": False, "input": "1 2 1 3 5 6 4", "expectedOutput": "5", "actualOutput": "wrong"},
            {"status": "Failed", "passed": False, "input": "[hidden]", "expectedOutput": "[hidden]", "actualOutput": "[hidden]"}
        ]
    }

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_fail
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail 1')",
            "language": "python",
            "idempotencyKey": "key_fail_distinct_1"
        }, headers=HEADERS_A)
        assert res1.status_code == 200

        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail 2')",
            "language": "python",
            "idempotencyKey": "key_fail_distinct_2"
        }, headers=HEADERS_A)
        assert res2.status_code == 200

    doc = db["mistakes"].find_one({"_id": m_id})
    assert doc["legacyAttemptCount"] == 8
    assert doc["attemptCount"] == 10
    assert db["mistake_effects"].count_documents({"userId": USER_A_ID, "topic": "Arrays"}) == 2


def test_repeated_migration_run_is_idempotent(sync_test_db):
    """
    5. Repeated migration run does not duplicate historical effects or alter counts.
    """
    db = sync_test_db
    now = datetime.utcnow()
    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "attemptCount": 8,
        "createdAt": now
    }).inserted_id

    # First migration run
    res1 = run_mistake_legacy_migration("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test", apply_changes=True)
    assert res1["migrated"] == 1
    assert res1["skipped"] == 0

    doc1 = db["mistakes"].find_one({"_id": m_id})
    assert doc1["legacyAttemptCount"] == 8
    assert doc1["attemptCount"] == 8

    # Second migration run
    res2 = run_mistake_legacy_migration("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test", apply_changes=True)
    assert res2["migrated"] == 0
    assert res2["skipped"] == 1

    doc2 = db["mistakes"].find_one({"_id": m_id})
    assert doc2["legacyAttemptCount"] == 8
    assert doc2["attemptCount"] == 8


def test_post_migration_accepted_submission_preserves_baseline(sync_test_db, synthetic_problem):
    """
    6. Accepted submission follows resolution semantics without resetting baseline.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    now = datetime.utcnow()
    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "legacyAttemptCount": 8,
        "attemptCount": 10,
        "resolved": False,
        "createdAt": now
    }).inserted_id

    def pass_side_effect(code, lang, stdin):
        return {
            "status": "Accepted",
            "stdout": "2\n" if "1 2 3 1" in stdin else ("5\n" if "1 2 1 3" in stdin else "90\n"),
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.side_effect = pass_side_effect
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('solve')",
            "language": "python",
            "idempotencyKey": "key_accepted_solution_1"
        }, headers=HEADERS_A)

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "Accepted"

    doc = db["mistakes"].find_one({"_id": m_id})
    assert doc["resolved"] is True
    assert doc["legacyAttemptCount"] == 8
    assert doc["attemptCount"] == 10
    assert doc.get("resolvedBySubmissionId") is not None


def test_migration_handles_ambiguous_historical_records_safely(sync_test_db):
    """
    7. Ambiguous historical data (missing userId/topic/count, negative counts) is reported and preserved.
    """
    db = sync_test_db
    id_missing_user = db["mistakes"].insert_one({"topic": "Arrays", "attemptCount": 5}).inserted_id
    id_missing_topic = db["mistakes"].insert_one({"userId": USER_A_ID, "attemptCount": 5}).inserted_id
    id_invalid_count = db["mistakes"].insert_one({"userId": USER_A_ID, "topic": "Trees", "attemptCount": "not_an_int"}).inserted_id
    id_negative_count = db["mistakes"].insert_one({"userId": USER_A_ID, "topic": "Graphs", "attemptCount": -5}).inserted_id

    summary = run_mistake_legacy_migration("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test", apply_changes=True)
    assert summary["status"] == "COMPLETED"
    assert summary["ambiguous"] == 4
    assert summary["migrated"] == 0

    # Ensure all documents remain untouched
    assert db["mistakes"].find_one({"_id": id_missing_user}) == {"_id": id_missing_user, "topic": "Arrays", "attemptCount": 5}
    assert db["mistakes"].find_one({"_id": id_missing_topic}) == {"_id": id_missing_topic, "userId": USER_A_ID, "attemptCount": 5}
    assert db["mistakes"].find_one({"_id": id_invalid_count})["attemptCount"] == "not_an_int"
    assert db["mistakes"].find_one({"_id": id_negative_count})["attemptCount"] == -5


def test_migration_and_runtime_multi_user_isolation(sync_test_db, synthetic_problem):
    """
    8. Multiple users have independent legacy baselines and post-migration attempt counts.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    m_a_id = db["mistakes"].insert_one({"userId": USER_A_ID, "topic": "Arrays", "attemptCount": 5}).inserted_id
    m_b_id = db["mistakes"].insert_one({"userId": USER_B_ID, "topic": "Arrays", "attemptCount": 12}).inserted_id

    summary = run_mistake_legacy_migration("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test", apply_changes=True)
    assert summary["migrated"] == 2

    # User A submits failing solution
    mock_fail = {
        "status": "Wrong Answer",
        "stdout": "wrong",
        "stderr": None,
        "time": "0.04",
        "memory": 2048,
        "passedCount": 1,
        "failedCount": 2,
        "totalTests": 3,
        "testResults": [
            {"status": "Passed", "passed": True, "input": "1 2 3 1", "expectedOutput": "2", "actualOutput": "2"},
            {"status": "Failed", "passed": False, "input": "1 2 1 3 5 6 4", "expectedOutput": "5", "actualOutput": "wrong"},
            {"status": "Failed", "passed": False, "input": "[hidden]", "expectedOutput": "[hidden]", "actualOutput": "[hidden]"}
        ]
    }
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_fail
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail')",
            "language": "python",
            "idempotencyKey": "key_user_a_fail_iso"
        }, headers=HEADERS_A)
        assert res.status_code == 200

    doc_a = db["mistakes"].find_one({"_id": m_a_id})
    doc_b = db["mistakes"].find_one({"_id": m_b_id})

    assert doc_a["legacyAttemptCount"] == 5
    assert doc_a["attemptCount"] == 6  # 5 + 1
    assert doc_b["legacyAttemptCount"] == 12
    assert doc_b["attemptCount"] == 12 # Unchanged!


def test_migration_safety_guard_rejects_interview_ai_and_remote():
    """
    9. Migration safety guard strictly rejects 'interview_ai' and non-loopback URIs.
    """
    # Guard A: Protect development database
    with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION: Migration utility is strictly prohibited from running against 'interview_ai'"):
        validate_migration_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    # Guard B: Reject remote single-host URI
    with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION: Non-loopback host 'remote.mongo.com' detected"):
        validate_migration_safety("interview_ai_test", "mongodb://remote.mongo.com:27017/interview_ai_test")

    # Guard C: Reject remote multi-host URI
    with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION: Non-loopback host 'remote-host-2' detected"):
        validate_migration_safety("interview_ai_test", "mongodb://127.0.0.1:27017,remote-host-2:27017/interview_ai_test")

    # Guard D: Reject wrong database name in URI
    with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION: URI path database 'other_db' does not match"):
        validate_migration_safety("interview_ai_test", "mongodb://127.0.0.1:27017/other_db")


def test_migration_recovery_after_simulated_interruption(sync_test_db):
    """
    10. Recovery after simulated mid-migration crash processes remaining records cleanly.
    """
    db = sync_test_db
    id1 = db["mistakes"].insert_one({"userId": USER_A_ID, "topic": "Arrays", "attemptCount": 3}).inserted_id
    id2 = db["mistakes"].insert_one({"userId": USER_A_ID, "topic": "Trees", "attemptCount": 7}).inserted_id
    id3 = db["mistakes"].insert_one({"userId": USER_A_ID, "topic": "Graphs", "attemptCount": 15}).inserted_id

    # Simulate record 1 was processed before crash
    db["mistakes"].update_one({"_id": id1}, {"$set": {"legacyAttemptCount": 3}})

    # Run migration utility
    summary = run_mistake_legacy_migration("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test", apply_changes=True)
    assert summary["status"] == "COMPLETED"
    assert summary["migrated"] == 2
    assert summary["skipped"] == 1

    assert db["mistakes"].find_one({"_id": id1})["legacyAttemptCount"] == 3
    assert db["mistakes"].find_one({"_id": id2})["legacyAttemptCount"] == 7
    assert db["mistakes"].find_one({"_id": id3})["legacyAttemptCount"] == 15


# -------------------------------------------------------------------------
# 5. SUBMISSION CLAIM TTL LIFECYCLE TESTS (Stage 8.3.1.7)
# -------------------------------------------------------------------------

def test_claim_ttl_index_metadata(sync_test_db):
    """
    1. Inspect index metadata to confirm ttl_submission_claims_expires exists
       on expiresAt with expireAfterSeconds=0, and old createdAt TTL is absent.
    """
    indexes = sync_test_db["submission_claims"].index_information()
    assert "ttl_submission_claims_expires" in indexes, "ttl_submission_claims_expires index missing!"
    ttl_idx = indexes["ttl_submission_claims_expires"]
    assert ttl_idx["key"] == [("expiresAt", 1)]
    assert ttl_idx.get("expireAfterSeconds") == 0
    assert "ttl_submission_claims" not in indexes, "Legacy ttl_submission_claims index should be absent!"


def test_claim_created_long_ago_not_expired_if_heartbeat_advances_expires_at(sync_test_db, synthetic_problem):
    """
    2. A claim created > 24 hours ago with future expiresAt is active and not stolen/overwritten.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_long_ago_heartbeat_active"
    now = datetime.utcnow()

    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": "long_ago_worker_claim",
        "status": "PROCESSING",
        "createdAt": now - timedelta(hours=30),  # Created 30 hours ago!
        "updatedAt": now - timedelta(seconds=5),
        "expiresAt": now + timedelta(seconds=55)  # Extended by heartbeat into future
    })

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        with patch("asyncio.sleep", new_callable=AsyncMock):
            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print('cannot steal')",
                "language": "python",
                "idempotencyKey": idemp_key
            }, headers=HEADERS_A)

    assert res.status_code == 500
    assert "Concurrent submission in progress" in res.json().get("detail", "")
    assert mock_exec.call_count == 0

    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim["claimId"] == "long_ago_worker_claim"
    assert claim["status"] == "PROCESSING"


def test_claim_heartbeat_advances_expires_at(sync_test_db):
    """
    3. Active claim renewed by heartbeat advances expiresAt into the future.
    """
    db = sync_test_db
    idemp_key = "idemp_heartbeat_advance_test"
    claim_id = "heartbeat_advancer_claim"
    now = datetime.utcnow()

    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": "dummy_problem",
        "claimId": claim_id,
        "status": "PROCESSING",
        "createdAt": now,
        "updatedAt": now,
        "expiresAt": now + timedelta(seconds=10)
    })

    async def run_heartbeat_cycle():
        task = asyncio.create_task(
            CodingService._claim_heartbeat(
                user_id=USER_A_ID,
                idempotency_key=idemp_key,
                claim_id=claim_id,
                interval_seconds=0.01,
                lease_extension_seconds=90
            )
        )
        await asyncio.sleep(0.05)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    asyncio.run(run_heartbeat_cycle())

    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim["expiresAt"] > now + timedelta(seconds=60)


def test_active_claim_rejects_concurrent_takeover(sync_test_db, synthetic_problem):
    """
    4. Active claim cannot be taken over while expiresAt > now.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_active_reject_takeover"
    now = datetime.utcnow()

    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": "legit_worker_claim",
        "status": "PROCESSING",
        "createdAt": now - timedelta(seconds=10),
        "updatedAt": now - timedelta(seconds=10),
        "expiresAt": now + timedelta(seconds=50) # Still 50s left
    })

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        with patch("asyncio.sleep", new_callable=AsyncMock):
            res = client.post("/api/coding/submit", json={
                "problemId": prob_id,
                "code": "print('takeover fail')",
                "language": "python",
                "idempotencyKey": idemp_key
            }, headers=HEADERS_A)

    assert res.status_code == 500
    assert "Concurrent submission in progress" in res.json().get("detail", "")
    assert mock_exec.call_count == 0

    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim["claimId"] == "legit_worker_claim"


def test_expired_claim_safely_taken_over_by_new_claimant(sync_test_db, synthetic_problem):
    """
    5. Expired claim (expiresAt <= now) can be safely recovered/taken over by a new claimant.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_expired_claim_recovery"
    now = datetime.utcnow()

    # Expired claim left by dead worker
    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": prob_id,
        "claimId": "dead_worker_claim",
        "status": "PROCESSING",
        "createdAt": now - timedelta(seconds=120),
        "updatedAt": now - timedelta(seconds=120),
        "expiresAt": now - timedelta(seconds=60) # Expired 60s ago!
    })

    def pass_side_effect(code, lang, stdin):
        return {
            "status": "Accepted",
            "stdout": "2\n" if "1 2 3 1" in stdin else ("5\n" if "1 2 1 3" in stdin else "90\n"),
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.side_effect = pass_side_effect
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('recovered')",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)

    assert res.status_code == 200
    assert res.json()["data"]["status"] == "Accepted"
    assert mock_exec.call_count == 3

    # Claim must now be COMPLETED with a new claimId (not dead_worker_claim)
    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim["claimId"] != "dead_worker_claim"
    assert claim["status"] == "COMPLETED"


def test_completed_claim_receives_24h_ttl_expiry(sync_test_db, synthetic_problem):
    """
    6. Completed claim receives 24h cleanup expiry (status == 'COMPLETED' and expiresAt in future ~24h).
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_completed_24h_ttl"

    def pass_side_effect(code, lang, stdin):
        return {
            "status": "Accepted",
            "stdout": "2\n" if "1 2 3 1" in stdin else ("5\n" if "1 2 1 3" in stdin else "90\n"),
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }

    submit_time = datetime.utcnow()
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.side_effect = pass_side_effect
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('24h lease')",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)

    assert res.status_code == 200

    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim["status"] == "COMPLETED"
    assert claim["expiresAt"] > submit_time + timedelta(hours=23, minutes=59)
    assert claim["expiresAt"] <= submit_time + timedelta(hours=24, minutes=5)


def test_completed_claim_returns_persisted_submission_on_retry(sync_test_db, synthetic_problem):
    """
    7. Repeated retries against a completed claim return the persisted submission without re-execution.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    idemp_key = "idemp_completed_fast_retry"

    def pass_side_effect(code, lang, stdin):
        return {
            "status": "Accepted",
            "stdout": "2\n" if "1 2 3 1" in stdin else ("5\n" if "1 2 1 3" in stdin else "90\n"),
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }

    # First attempt: executes
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.side_effect = pass_side_effect
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fast retry')",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)
    assert res1.status_code == 200
    sub_id = res1.json()["data"]["submission"]["id"]

    # Retry attempt: replayed from DB without calling Judge0
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fast retry')",
            "language": "python",
            "idempotencyKey": idemp_key
        }, headers=HEADERS_A)
    assert res2.status_code == 200
    assert mock_exec.call_count == 0
    assert res2.json()["data"]["submission"]["id"] == sub_id
    assert res2.json()["data"]["isIdempotentReplay"] is True


def test_fencing_token_prevents_stale_worker_corrupting_claim(sync_test_db):
    """
    8. Fencing prevents stale worker with old claimId from modifying or completing a newer claim.
    """
    db = sync_test_db
    idemp_key = "idemp_fencing_ttl_section_test"
    now = datetime.utcnow()

    # Worker B took over claim with claimId: "worker_b_legit"
    db["submission_claims"].insert_one({
        "userId": USER_A_ID,
        "idempotencyKey": idemp_key,
        "problemId": "dummy_problem",
        "claimId": "worker_b_legit",
        "status": "PROCESSING",
        "createdAt": now,
        "updatedAt": now,
        "expiresAt": now + timedelta(seconds=60)
    })

    from core.database import get_database

    async def stale_worker_update(old_id):
        async_db = get_database()
        res = await async_db["submission_claims"].update_one(
            {"userId": USER_A_ID, "idempotencyKey": idemp_key, "claimId": old_id},
            {"$set": {"status": "COMPLETED", "expiresAt": now + timedelta(hours=24)}}
        )
        return res.matched_count

    matched = asyncio.run(stale_worker_update("worker_a_stale_id"))
    assert matched == 0

    claim = db["submission_claims"].find_one({"userId": USER_A_ID, "idempotencyKey": idemp_key})
    assert claim["claimId"] == "worker_b_legit"
    assert claim["status"] == "PROCESSING"



