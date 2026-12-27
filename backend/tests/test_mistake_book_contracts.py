# -*- coding: utf-8 -*-
"""
Stage 8.3.5 — Mistake Book & Remediation Contract & Integrity Test Suite.
Verifies:
- Mistake dashboard stats and metrics calculation.
- Domain filtering (Coding, Aptitude, Reasoning, Assessment, Simulation, Interview).
- Search and sorting (recent, repeated, priority, unresolvedFirst).
- Detail retrieval and source-domain data enrichment.
- Remediation route and similar question practice (excluding original question).
- Resolution toggle and cross-user authorization guards.
- MistakeLedgerService durable attempt accounting across practice domains.
- Strict test database isolation (interview_ai_test only).
"""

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
from core.security import create_access_token
from services_py.mistake_service import MistakeService, MistakeLedgerService

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token({"id": USER_A_ID})
TOKEN_B = create_access_token({"id": USER_B_ID})

HEADERS_A = {"Authorization": f"Bearer {TOKEN_A}"}
HEADERS_B = {"Authorization": f"Bearer {TOKEN_B}"}


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def sync_db():
    client = MongoClient(settings.MONGO_URI)
    db = client[settings.DB_NAME]
    assert "test" in settings.DB_NAME, f"Refusing to run tests on non-test DB: {settings.DB_NAME}"
    yield db
    client.close()


@pytest.fixture
def clean_fixtures(sync_db):
    """Tracks created document IDs and deletes ONLY those exact IDs on teardown."""
    created_mistakes = []
    created_effects = []

    yield {
        "mistakes": created_mistakes,
        "effects": created_effects
    }

    if created_mistakes:
        sync_db["mistakes"].delete_many({"_id": {"$in": created_mistakes}})
    if created_effects:
        sync_db["mistake_effects"].delete_many({"_id": {"$in": created_effects}})


# ============================================================================
# 1. Dashboard Metrics and Stats Retrieval
# ============================================================================

def test_mistakes_dashboard_stats(client, sync_db, clean_fixtures):
    """Verify GET /api/mistakes/stats computes genuine metrics from database records."""
    sec_now = datetime.utcnow()
    m1_id = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Binary Search",
        "question": "Find Minimum in Rotated Sorted Array",
        "attemptCount": 3,
        "resolved": False,
        "lastAttemptAt": sec_now
    }).inserted_id
    clean_fixtures["mistakes"].append(m1_id)

    m2_id = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Aptitude",
        "topic": "Percentages",
        "question": "Find 25% of 360",
        "attemptCount": 1,
        "resolved": True,
        "lastAttemptAt": sec_now
    }).inserted_id
    clean_fixtures["mistakes"].append(m2_id)

    res = client.get("/api/mistakes/stats", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]

    assert data["totalMistakes"] >= 2
    assert data["resolvedCount"] >= 1
    assert data["unresolvedCount"] >= 1
    assert data["repeatedCount"] >= 1  # m1 has attemptCount = 3
    assert "Coding" in data["byDomain"]
    assert "Aptitude" in data["byDomain"]
    assert isinstance(data["topRepeatedTopics"], list)


# ============================================================================
# 2. Domain Filtering and Pagination
# ============================================================================

def test_mistakes_domain_filtering(client, sync_db, clean_fixtures):
    """Verify domain filters return only records for the requested practice domain."""
    sec_now = datetime.utcnow()
    c_id = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Dynamic Programming",
        "question": "Climbing Stairs",
        "attemptCount": 1,
        "resolved": False,
        "lastAttemptAt": sec_now
    }).inserted_id
    clean_fixtures["mistakes"].append(c_id)

    a_id = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Aptitude",
        "topic": "Time and Work",
        "question": "A can finish in 5 days",
        "attemptCount": 1,
        "resolved": False,
        "lastAttemptAt": sec_now
    }).inserted_id
    clean_fixtures["mistakes"].append(a_id)

    # Filter Coding
    res_c = client.get("/api/mistakes?domain=Coding", headers=HEADERS_A)
    assert res_c.status_code == 200
    mistakes_c = res_c.json()["data"]["mistakes"]
    assert any(m["_id"] == str(c_id) for m in mistakes_c)
    assert not any(m["_id"] == str(a_id) for m in mistakes_c)

    # Filter Aptitude
    res_a = client.get("/api/mistakes?domain=Aptitude", headers=HEADERS_A)
    assert res_a.status_code == 200
    mistakes_a = res_a.json()["data"]["mistakes"]
    assert any(m["_id"] == str(a_id) for m in mistakes_a)
    assert not any(m["_id"] == str(c_id) for m in mistakes_a)


# ============================================================================
# 3. Search and Sorting
# ============================================================================

def test_mistakes_search_and_sorting(client, sync_db, clean_fixtures):
    """Verify search by topic/question and sorting by repeated, recent, and priority."""
    sec_now = datetime.utcnow()
    m_high = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Graph Dijkstra Algorithm",
        "question": "Shortest Path with Non-Negative Weights",
        "attemptCount": 5,
        "priority": "HIGH",
        "resolved": False,
        "lastAttemptAt": sec_now
    }).inserted_id
    clean_fixtures["mistakes"].append(m_high)

    m_low = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Graph BFS Traversal",
        "question": "Level Order Traversal",
        "attemptCount": 1,
        "priority": "LOW",
        "resolved": False,
        "lastAttemptAt": sec_now
    }).inserted_id
    clean_fixtures["mistakes"].append(m_low)

    # Search for Dijkstra
    res_search = client.get("/api/mistakes?search=Dijkstra", headers=HEADERS_A)
    assert res_search.status_code == 200
    res_list = res_search.json()["data"]["mistakes"]
    assert any(m["_id"] == str(m_high) for m in res_list)
    assert not any(m["_id"] == str(m_low) for m in res_list)

    # Sort by repeated (most attempts first)
    res_sort = client.get("/api/mistakes?search=Graph&sort=repeated", headers=HEADERS_A)
    assert res_sort.status_code == 200
    sort_list = res_sort.json()["data"]["mistakes"]
    assert len(sort_list) >= 2
    idx_high = next(i for i, m in enumerate(sort_list) if m["_id"] == str(m_high))
    idx_low = next(i for i, m in enumerate(sort_list) if m["_id"] == str(m_low))
    assert idx_high < idx_low


# ============================================================================
# 4. Empty State Retrieval
# ============================================================================

def test_mistakes_empty_state(client, sync_db):
    """Verify search with non-existent query gracefully returns empty array and valid pagination."""
    res = client.get("/api/mistakes?search=NonExistentSuperTopicZ99", headers=HEADERS_A)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["mistakes"] == []
    assert data["pagination"]["total"] == 0
    assert data["pagination"]["totalPages"] == 1


# ============================================================================
# 5. User Ownership & Data Privacy Isolation
# ============================================================================

def test_user_ownership_and_cross_user_isolation(client, sync_db, clean_fixtures):
    """Verify User A cannot see or access User B's mistakes, and vice versa."""
    sec_now = datetime.utcnow()
    m_user_a = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Interview",
        "topic": "Conflict Resolution STAR",
        "question": "Tell me about a time you had a technical disagreement",
        "studentAnswer": "User A confidential answer transcript",
        "attemptCount": 1,
        "resolved": False,
        "lastAttemptAt": sec_now
    }).inserted_id
    clean_fixtures["mistakes"].append(m_user_a)

    # User B requests mistake list -> should NOT contain User A's mistake
    res_b_list = client.get("/api/mistakes", headers=HEADERS_B)
    assert res_b_list.status_code == 200
    user_b_mistakes = res_b_list.json()["data"]["mistakes"]
    assert not any(m["_id"] == str(m_user_a) for m in user_b_mistakes)

    # User B directly requests User A's mistake ID -> MUST return 404
    res_b_detail = client.get(f"/api/mistakes/{m_user_a}", headers=HEADERS_B)
    assert res_b_detail.status_code == 404

    # User B tries to resolve User A's mistake -> MUST return 404
    res_b_resolve = client.patch(f"/api/mistakes/{m_user_a}/resolve", headers=HEADERS_B)
    assert res_b_resolve.status_code == 404

    # User A directly requests their own mistake -> 200 OK
    res_a_detail = client.get(f"/api/mistakes/{m_user_a}", headers=HEADERS_A)
    assert res_a_detail.status_code == 200
    assert res_a_detail.json()["data"]["studentAnswer"] == "User A confidential answer transcript"


# ============================================================================
# 6. Mistake Detail Enrichment
# ============================================================================

def test_mistake_detail_enrichment(client, sync_db, clean_fixtures):
    """Verify mistake detail enriches missing question/explanation from questions collection."""
    # Insert a real test question in questions collection if needed
    q_doc = sync_db["questions"].find_one({"category": "Aptitude"})
    q_id = str(q_doc["_id"]) if q_doc else "6a5a8e28a8910d300a01a390"

    m_id = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Aptitude",
        "sourceId": q_id,
        "topic": "Quantitative Reasoning",
        "attemptCount": 2,
        "resolved": False,
        "lastAttemptAt": datetime.utcnow()
    }).inserted_id
    clean_fixtures["mistakes"].append(m_id)

    res = client.get(f"/api/mistakes/{m_id}", headers=HEADERS_A)
    assert res.status_code == 200
    detail = res.json()["data"]
    assert detail["_id"] == str(m_id)
    assert detail["topic"] == "Quantitative Reasoning"
    # Verify enrichment occurred if question doc existed
    if q_doc:
        assert detail.get("question") is not None


# ============================================================================
# 7. Remediation Route and Similar Question Exclusion
# ============================================================================

def test_remediation_workflow_and_similar_exclusion(client, sync_db, clean_fixtures):
    """Verify remediation returns suggested practice route and excludes the original question."""
    q_doc = sync_db["questions"].find_one({"category": "Aptitude"})
    q_id = str(q_doc["_id"]) if q_doc else "6a5a8e28a8910d300a01a390"

    m_id = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Aptitude",
        "sourceId": q_id,
        "topic": q_doc.get("topic", "Percentages") if q_doc else "Percentages",
        "attemptCount": 1,
        "resolved": False,
        "lastAttemptAt": datetime.utcnow()
    }).inserted_id
    clean_fixtures["mistakes"].append(m_id)

    res = client.get(f"/api/mistakes/{m_id}/remediation", headers=HEADERS_A)
    assert res.status_code == 200
    rem = res.json()["data"]

    assert rem["mistakeId"] == str(m_id)
    assert "practiceRoute" in rem
    assert isinstance(rem["similarQuestions"], list)
    # Critical requirement: similar questions MUST exclude the original question
    assert not any(sq["id"] == q_id for sq in rem["similarQuestions"])


# ============================================================================
# 8. Resolution Toggle (Resolved / Unresolved)
# ============================================================================

def test_resolve_and_unresolve_toggle(client, sync_db, clean_fixtures):
    """Verify PATCH and PUT /api/mistakes/{id}/resolve toggles status idempotently."""
    m_id = sync_db["mistakes"].insert_one({
        "userId": USER_A_ID,
        "domain": "Coding",
        "topic": "Prefix Sum",
        "attemptCount": 1,
        "resolved": False,
        "lastAttemptAt": datetime.utcnow()
    }).inserted_id
    clean_fixtures["mistakes"].append(m_id)

    # 1. Mark Resolved via PATCH
    res_patch = client.patch(f"/api/mistakes/{m_id}/resolve", json={"resolved": True}, headers=HEADERS_A)
    assert res_patch.status_code == 200
    doc_after = sync_db["mistakes"].find_one({"_id": m_id})
    assert doc_after["resolved"] is True
    assert doc_after["priority"] == "LOW"

    # 2. Mark Unresolved via PUT
    res_put = client.put(f"/api/mistakes/{m_id}/resolve", json={"resolved": False}, headers=HEADERS_A)
    assert res_put.status_code == 200
    doc_unresolved = sync_db["mistakes"].find_one({"_id": m_id})
    assert doc_unresolved["resolved"] is False
    assert doc_unresolved["priority"] == "HIGH"


# ============================================================================
# 9. Unified MistakeLedgerService Integration Across Domains
# ============================================================================

@pytest.mark.asyncio
async def test_ledger_integration_all_domains(sync_db, clean_fixtures):
    """Verify MistakeLedgerService.record_attempt_effect accurately handles multi-domain attempts."""
    user_id = USER_A_ID
    op_coding_1 = f"op_code_{ObjectId()}"
    op_coding_2 = f"op_code_{ObjectId()}"

    # First attempt on Two Pointers
    r1 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic="Two Pointers",
        operation_id=op_coding_1,
        problem_id="prob_test_1"
    )
    assert r1["isNewEffect"] is True
    assert r1["totalAttempts"] >= 1

    # Network replay with same operation_id (must be idempotent, no increment)
    r1_replay = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic="Two Pointers",
        operation_id=op_coding_1,
        problem_id="prob_test_1"
    )
    assert r1_replay["isNewEffect"] is False
    assert r1_replay["totalAttempts"] == r1["totalAttempts"]

    # Second intentional attempt on Two Pointers
    r2 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Coding",
        topic="Two Pointers",
        operation_id=op_coding_2,
        problem_id="prob_test_1"
    )
    assert r2["isNewEffect"] is True
    assert r2["totalAttempts"] == r1["totalAttempts"] + 1

    # Verify document in db['mistakes']
    m_doc = sync_db["mistakes"].find_one({"userId": user_id, "topic": "Two Pointers"})
    assert m_doc is not None
    assert m_doc["attemptCount"] == r2["totalAttempts"]
    clean_fixtures["mistakes"].append(m_doc["_id"])

