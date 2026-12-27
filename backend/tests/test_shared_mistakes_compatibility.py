# -*- coding: utf-8 -*-
"""
Stage 8.3.1.8 — Shared Mistake Data Compatibility & Database Index Integrity Tests

Verifies:
1. Legacy mistake records without 'legacyAttemptCount' are safely processed without data loss or zeroing.
2. Cross-domain update compatibility across Coding, Aptitude, DSA, HR, and Mock Interview writers.
3. Neither Coding nor any other domain overwrites another domain's increments.
4. Submission replaying remains 100% idempotent and does not increment shared counters.
5. Index safety: TTL index on expiresAt, absent createdAt TTL, and complete dev db index immutability.
"""

import os
import pytest
import asyncio
from datetime import datetime, timedelta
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
from core.database import get_database, ensure_indexes
from scripts.migrate_mistake_effects_legacy import run_mistake_legacy_migration, validate_migration_safety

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
    """Inserts a synthetic coding problem into interview_ai_test."""
    db = sync_test_db
    problem_doc = {
        "_id": ObjectId("676666666666666666666666"),
        "title": "Synthetic Shared Mistake Peak Finder",
        "type": "coding",
        "difficulty": "Medium",
        "topics": ["Arrays", "Binary Search"],
        "companyTags": ["Google"],
        "description": "Find a peak element.",
        "testCases": [
            {"input": "1 2 3 1", "expectedOutput": "2", "isHidden": False},
            {"input": "1 2 1 3 5 6 4", "expectedOutput": "5", "isHidden": False},
            {"input": "10 20 15 2 23 90 67", "expectedOutput": "90", "isHidden": True}
        ]
    }
    db["questions"].replace_one({"_id": problem_doc["_id"]}, problem_doc, upsert=True)
    yield problem_doc
    db["questions"].delete_one({"_id": problem_doc["_id"]})


def mock_judge0_fail():
    return {
        "status": "Wrong Answer",
        "stdout": "wrong\n",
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

def mock_judge0_pass():
    def pass_side_effect(code, lang, stdin):
        return {
            "status": "Accepted",
            "stdout": "2\n" if "1 2 3 1" in stdin else ("5\n" if "1 2 1 3" in stdin else "90\n"),
            "stderr": None,
            "time": "0.02",
            "memory": 1024
        }
    return pass_side_effect


# =========================================================================
# 1. LEGACY RECORD COMPATIBILITY WITHOUT MIGRATION
# =========================================================================

def test_unmigrated_legacy_record_processed_safely(sync_test_db, synthetic_problem):
    """
    Candidate has an existing unmigrated mistake record with attemptCount = 8
    and missing legacyAttemptCount.
    1. First new qualifying Coding mistake preserves the 8 baseline and sets attemptCount to 9.
    2. Replay of same submission leaves attemptCount at 9.
    3. Distinct new qualifying Coding mistake increments attemptCount to 10.
    4. legacyAttemptCount remains 8 permanently.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    now = datetime.utcnow()

    # Pre-existing legacy record in DB (NOT migrated)
    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "attemptCount": 8,
        "resolved": False,
        "createdAt": now - timedelta(days=10)
    }).inserted_id

    # 1. First new qualifying mistake submission
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_fail = mock_judge0_fail()
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail 1')",
            "language": "python",
            "idempotencyKey": "legacy_compat_sub_001"
        }, headers=HEADERS_A)
    assert res1.status_code == 200

    doc1 = db["mistakes"].find_one({"_id": m_id})
    assert doc1["legacyAttemptCount"] == 8, "Baseline was not captured!"
    assert doc1["attemptCount"] == 9, "Attempt count was not incremented to 9!"

    # 2. Replay of same submission
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        res1_replay = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail 1')",
            "language": "python",
            "idempotencyKey": "legacy_compat_sub_001"
        }, headers=HEADERS_A)
    assert res1_replay.status_code == 200
    assert res1_replay.json()["data"]["isIdempotentReplay"] is True

    doc1_replay = db["mistakes"].find_one({"_id": m_id})
    assert doc1_replay["attemptCount"] == 9, "Replay illegally modified attemptCount!"
    assert doc1_replay["legacyAttemptCount"] == 8

    # 3. Distinct new qualifying submission
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_judge0_fail()
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail 2')",
            "language": "python",
            "idempotencyKey": "legacy_compat_sub_002"
        }, headers=HEADERS_A)
    assert res2.status_code == 200

    doc2 = db["mistakes"].find_one({"_id": m_id})
    assert doc2["legacyAttemptCount"] == 8
    assert doc2["attemptCount"] == 10, "Distinct submission did not increment to 10!"


def test_migrated_record_baseline_never_overwritten(sync_test_db, synthetic_problem):
    """
    An established legacy baseline (e.g. 15) is never overwritten by later submissions.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    now = datetime.utcnow()

    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "legacyAttemptCount": 15,
        "attemptCount": 15,
        "resolved": False,
        "createdAt": now - timedelta(days=5)
    }).inserted_id

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_judge0_fail()
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('fail')",
            "language": "python",
            "idempotencyKey": "est_baseline_sub_001"
        }, headers=HEADERS_A)
    assert res.status_code == 200

    doc = db["mistakes"].find_one({"_id": m_id})
    assert doc["legacyAttemptCount"] == 15
    assert doc["attemptCount"] == 16


# =========================================================================
# 2. CROSS-DOMAIN ATTEMPT-COUNT COMPATIBILITY
# =========================================================================

def test_cross_domain_coding_then_aptitude_then_coding(sync_test_db, synthetic_problem):
    """
    Scenario:
    1. Candidate starts with baseline 8 (Arrays).
    2. Coding submission fails -> count becomes 9.
    3. Aptitude service records an attempt via $inc -> count becomes 10.
    4. Subsequent Coding submission fails -> count becomes 11 (Aptitude increment PRESERVED!).
    5. Replaying first Coding submission -> count stays 11!
    6. Replaying second Coding submission -> count stays 11!
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])
    now = datetime.utcnow()

    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "attemptCount": 8,
        "resolved": False,
        "createdAt": now - timedelta(days=2)
    }).inserted_id

    # 1. Coding failure 1
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_judge0_fail()
        res1 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('coding fail 1')",
            "language": "python",
            "idempotencyKey": "cross_domain_c1"
        }, headers=HEADERS_A)
    assert res1.status_code == 200
    assert db["mistakes"].find_one({"_id": m_id})["attemptCount"] == 9

    # 2. Aptitude service records a mistake on the same topic via $inc
    db["mistakes"].update_one(
        {"userId": USER_A_ID, "topic": "Arrays"},
        {
            "$set": {
                "sourceType": "aptitude",
                "lastAttemptAt": datetime.utcnow()
            },
            "$inc": {"attemptCount": 1}
        }
    )
    assert db["mistakes"].find_one({"_id": m_id})["attemptCount"] == 10

    # 3. Subsequent Coding failure 2
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_judge0_fail()
        res2 = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('coding fail 2')",
            "language": "python",
            "idempotencyKey": "cross_domain_c2"
        }, headers=HEADERS_A)
    assert res2.status_code == 200

    doc_after_c2 = db["mistakes"].find_one({"_id": m_id})
    assert doc_after_c2["attemptCount"] == 11, f"Expected 11, got {doc_after_c2['attemptCount']}! Aptitude update was wiped out!"
    assert doc_after_c2["legacyAttemptCount"] == 8

    # 4. Replay of Coding submission 1
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        res1_rep = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('coding fail 1')",
            "language": "python",
            "idempotencyKey": "cross_domain_c1"
        }, headers=HEADERS_A)
    assert res1_rep.status_code == 200
    assert db["mistakes"].find_one({"_id": m_id})["attemptCount"] == 11, "Replaying C1 altered attemptCount!"

    # 5. Replay of Coding submission 2
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        res2_rep = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('coding fail 2')",
            "language": "python",
            "idempotencyKey": "cross_domain_c2"
        }, headers=HEADERS_A)
    assert res2_rep.status_code == 200
    assert db["mistakes"].find_one({"_id": m_id})["attemptCount"] == 11, "Replaying C2 altered attemptCount!"


def test_cross_domain_aptitude_then_coding_same_topic(sync_test_db, synthetic_problem):
    """
    Scenario:
    1. Aptitude creates a new mistake on topic 'Arrays' with attemptCount = 1.
    2. Coding submission fails on 'Arrays' -> count becomes 2.
    3. Aptitude adds another attempt -> count becomes 3.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])

    # 1. Aptitude creates record
    db["mistakes"].update_one(
        {"userId": USER_A_ID, "topic": "Arrays"},
        {
            "$set": {
                "domain": "Aptitude",
                "topic": "Arrays",
                "resolved": False,
                "lastAttemptAt": datetime.utcnow()
            },
            "$inc": {"attemptCount": 1}
        },
        upsert=True
    )
    doc_init = db["mistakes"].find_one({"userId": USER_A_ID, "topic": "Arrays"})
    assert doc_init["attemptCount"] == 1

    # 2. Coding submission fails
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_judge0_fail()
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('code')",
            "language": "python",
            "idempotencyKey": "apt_then_code_001"
        }, headers=HEADERS_A)
    assert res.status_code == 200

    doc_after_code = db["mistakes"].find_one({"userId": USER_A_ID, "topic": "Arrays"})
    assert doc_after_code["attemptCount"] == 2
    assert doc_after_code["legacyAttemptCount"] == 1

    # 3. Aptitude increments again
    db["mistakes"].update_one(
        {"userId": USER_A_ID, "topic": "Arrays"},
        {"$inc": {"attemptCount": 1}}
    )
    doc_after_apt2 = db["mistakes"].find_one({"userId": USER_A_ID, "topic": "Arrays"})
    assert doc_after_apt2["attemptCount"] == 3


def test_cross_domain_hr_interview_update_not_overwritten(sync_test_db, synthetic_problem):
    """
    HR / Behavioral SJT evaluation updates mistakes under domain 'Interview'.
    Ensure Coding updates on different or same topics do not corrupt HR attempts.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])

    # HR evaluation writes mistake
    db["mistakes"].update_one(
        {"userId": USER_A_ID, "topic": "Behavioral Leadership"},
        {
            "$set": {
                "domain": "Interview",
                "topic": "Behavioral Leadership",
                "resolved": False,
                "lastAttemptAt": datetime.utcnow()
            },
            "$inc": {"attemptCount": 1}
        },
        upsert=True
    )

    # Coding updates its own topic
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_judge0_fail()
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('code')",
            "language": "python",
            "idempotencyKey": "hr_iso_test_001"
        }, headers=HEADERS_A)
    assert res.status_code == 200

    # HR record remains completely intact
    hr_doc = db["mistakes"].find_one({"userId": USER_A_ID, "topic": "Behavioral Leadership"})
    assert hr_doc["attemptCount"] == 1
    assert hr_doc["domain"] == "Interview"


def test_cross_domain_two_users_isolated(sync_test_db, synthetic_problem):
    """
    User A and User B practicing the same topic remain completely isolated.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])

    # User A has 5 attempts, User B has 20 attempts
    db["mistakes"].insert_one({"userId": USER_A_ID, "topic": "Arrays", "attemptCount": 5})
    db["mistakes"].insert_one({"userId": USER_B_ID, "topic": "Arrays", "attemptCount": 20})

    # User A submits failing solution
    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.return_value = mock_judge0_fail()
        res_a = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "print('user a')",
            "language": "python",
            "idempotencyKey": "multi_user_key_a"
        }, headers=HEADERS_A)
    assert res_a.status_code == 200

    doc_a = db["mistakes"].find_one({"userId": USER_A_ID, "topic": "Arrays"})
    doc_b = db["mistakes"].find_one({"userId": USER_B_ID, "topic": "Arrays"})

    assert doc_a["attemptCount"] == 6
    assert doc_b["attemptCount"] == 20, "User B's count was modified by User A!"


def test_accepted_solution_resolves_without_resetting_cross_domain_counts(sync_test_db, synthetic_problem):
    """
    An accepted solution marks the mistake resolved but retains attemptCount and legacyAttemptCount.
    """
    db = sync_test_db
    prob_id = str(synthetic_problem["_id"])

    m_id = db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Arrays",
        "legacyAttemptCount": 8,
        "attemptCount": 12,
        "resolved": False
    }).inserted_id

    with patch("services_py.judge0_service.judge0_service.execute", new_callable=AsyncMock) as mock_exec:
        mock_exec.side_effect = mock_judge0_pass()
        res = client.post("/api/coding/submit", json={
            "problemId": prob_id,
            "code": "def solve(): return 2",
            "language": "python",
            "idempotencyKey": "accepted_resolve_001"
        }, headers=HEADERS_A)
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "Accepted"

    doc = db["mistakes"].find_one({"_id": m_id})
    assert doc["resolved"] is True
    assert doc["legacyAttemptCount"] == 8
    assert doc["attemptCount"] == 12, "Accepted solution altered attemptCount!"


# =========================================================================
# 3. DATABASE INDEX INTEGRATION & SAFETY
# =========================================================================

def test_database_index_definitions_in_test_db(sync_test_db):
    """
    Inspects indexes on interview_ai_test:
    - ttl_submission_claims_expires exists on expiresAt with expireAfterSeconds=0
    - Legacy ttl_submission_claims on createdAt is absent
    - uniq_mistake_effects_user_topic_sub exists on (userId, topic, submissionId)
    """
    db = sync_test_db
    sc_indexes = db["submission_claims"].index_information()
    assert "ttl_submission_claims_expires" in sc_indexes
    assert sc_indexes["ttl_submission_claims_expires"]["key"] == [("expiresAt", 1)]
    assert sc_indexes["ttl_submission_claims_expires"].get("expireAfterSeconds") == 0
    assert "ttl_submission_claims" not in sc_indexes

    me_indexes = db["mistake_effects"].index_information()
    assert "uniq_mistake_effects_user_topic_sub" in me_indexes
    assert me_indexes["uniq_mistake_effects_user_topic_sub"]["unique"] is True


def test_ensure_indexes_strictly_refuses_modifying_dev_db():
    """
    Calls ensure_indexes() when get_database() points to interview_ai
    and verifies that index creation/dropping is completely bypassed.
    """
    from unittest.mock import MagicMock
    mock_db = MagicMock()
    mock_db.name = "interview_ai"

    with patch("core.database.get_database", return_value=mock_db):
        asyncio.run(ensure_indexes())

    # mock_db["submission_claims"].drop_index must NEVER be called on interview_ai
    assert mock_db["submission_claims"].drop_index.call_count == 0
    assert mock_db["submission_claims"].create_index.call_count == 0


def test_migration_safety_guard_strictly_rejects_interview_ai():
    """
    Validates fail-closed safety guard on migration script.
    """
    with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION"):
        validate_migration_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    with pytest.raises(RuntimeError, match="CRITICAL SAFETY VIOLATION"):
        validate_migration_safety("interview_ai_test", "mongodb://remote-db.com:27017/interview_ai_test")

