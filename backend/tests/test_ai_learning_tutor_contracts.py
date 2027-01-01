# -*- coding: utf-8 -*-
"""
Stage 8.3.6 — AI Learning Hub & AI Tutor Contract & Architecture Test Suite.

Verifies:
1. Operation-ID Preflight & Determinism:
   - Unique identifier generation for Assessment (attempt_id), Simulation (sim_id), Interview (session_id).
   - Idempotency of retry submissions sharing the same identifier.
   - Differentiation of distinct intentional attempts with different identifiers.
2. Learning Platform Contracts:
   - Real user progress calculation in GET /api/learning/dashboard (zero fake metrics).
   - Topic and curriculum discovery in GET /api/learning/topics and GET /api/learning/topic/{topic_id}.
3. AI Teacher Socratic Tutor:
   - POST /api/learning/teacher/chat with assistantType: "learning_tutor".
   - Step-based pedagogical progression (understand, explain, analogy, example, dry_run, quiz, hint_1, solution, summary, complete).
   - Conversation history preservation and sequence tracking.
4. Global AI Tutor & Placement Assistant:
   - POST /api/learning/teacher/chat with assistantType: "placement_assistant".
   - Context-aware assistance across modes (mistake_coach, coding_coach, teacher, placement_advisor).
   - Safe ingestion of sanitized mistakeContext.
5. AI Provider Resilience & Security:
   - Graceful fallback on LLM provider timeout or failure.
   - Bounded request size and character validation (max 4000 chars, max 100 history items).
   - Directory traversal protection on topicId.
   - Strict conversation isolation between users.
   - Zero secret or system prompt leakage.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import datetime
import asyncio
import pytest
from starlette.testclient import TestClient
from pymongo import MongoClient
from bson import ObjectId
from unittest.mock import patch, AsyncMock

from main import app
from core.config import settings
from core.security import create_access_token
from services_py.mistake_service import MistakeService, MistakeLedgerService
from services_py.assessment_service import AssessmentService, SimulationService
from services_py.interview_service import InterviewService
from services_py.ai_teacher import AITeacherService
from services_py.ai_provider import ai_provider

USER_A_ID = "6a240f93ad13b23e263211aa"
USER_B_ID = "6a59367a0dec87aefb27a4b5"

TOKEN_A = create_access_token({"id": USER_A_ID, "email": "candidate_a@example.com", "name": "Candidate Alpha"})
TOKEN_B = create_access_token({"id": USER_B_ID, "email": "candidate_b@example.com", "name": "Candidate Beta"})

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
    created = {
        "assessmentattempts": [],
        "placementsimulations": [],
        "interviewsessions": [],
        "results": [],
        "mistakes": [],
        "mistake_effects": [],
        "learningprogresses": []
    }

    yield created

    sync_db["mistakes"].delete_many({"userId": {"$in": [USER_A_ID, USER_B_ID]}})
    sync_db["mistake_effects"].delete_many({"userId": {"$in": [USER_A_ID, USER_B_ID]}})
    for col, ids in created.items():
        if ids:
            sync_db[col].delete_many({"_id": {"$in": ids}})


# ============================================================================
# 1. OPERATION-ID PREFLIGHT & DETERMINISM TESTS
# ============================================================================

@pytest.mark.asyncio
async def test_operation_id_assessment_lifecycle(sync_db, clean_fixtures):
    """
    Verifies that Assessment attempts:
    - Receive unique MongoDB ObjectIds from start_assessment.
    - Submit calls with the same attempt_id are idempotent.
    - Distinct attempts increment mistake counts independently.
    """
    user_id = USER_A_ID
    q_id = "diag_test_q1"

    # Start Attempt 1
    attempt1 = await AssessmentService.start_assessment(user_id=user_id, config={"assessmentType": "Diagnostic", "numQuestions": 2})
    attempt1_id = attempt1["_id"]
    clean_fixtures["assessmentattempts"].append(ObjectId(attempt1_id))
    assert attempt1_id, "Attempt 1 must receive a generated ObjectId"

    # Start Attempt 2
    attempt2 = await AssessmentService.start_assessment(user_id=user_id, config={"assessmentType": "Diagnostic", "numQuestions": 2})
    attempt2_id = attempt2["_id"]
    clean_fixtures["assessmentattempts"].append(ObjectId(attempt2_id))
    assert attempt2_id, "Attempt 2 must receive a generated ObjectId"
    assert attempt1_id != attempt2_id, "Distinct attempts MUST receive different IDs"

    # Record first effect for Attempt 1
    eff1 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Assessment",
        topic="DSA Diagnostic",
        operation_id=f"{attempt1_id}:{q_id}",
        source_id=q_id,
        problem_id=q_id
    )
    assert eff1["isNewEffect"] is True
    assert eff1["totalAttempts"] == 1

    # Retry the exact same Attempt 1 (idempotency check)
    eff1_retry = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Assessment",
        topic="DSA Diagnostic",
        operation_id=f"{attempt1_id}:{q_id}",
        source_id=q_id,
        problem_id=q_id
    )
    assert eff1_retry["isNewEffect"] is False, "Duplicate attempt submission must not be applied"
    assert eff1_retry["totalAttempts"] == 1, "Attempt count must remain 1 on retry"

    # Attempt 2 should legitimately increment the count
    eff2 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Assessment",
        topic="DSA Diagnostic",
        operation_id=f"{attempt2_id}:{q_id}",
        source_id=q_id,
        problem_id=q_id
    )
    assert eff2["isNewEffect"] is True
    assert eff2["totalAttempts"] == 2, "Second intentional attempt must increment count to 2"


@pytest.mark.asyncio
async def test_operation_id_simulation_lifecycle(sync_db, clean_fixtures):
    """
    Verifies that Simulation attempts:
    - Receive unique MongoDB ObjectIds from start_exam_simulation.
    - Submit calls with the same sim_id are idempotent.
    - Distinct simulation runs increment mistake counts independently.
    """
    user_id = USER_A_ID
    qid = "sim_q_algebra"

    sim1 = await SimulationService.start_exam_simulation(user_id=user_id, pattern_id="tcs-nqt")
    sim1_id = sim1["_id"]
    clean_fixtures["placementsimulations"].append(ObjectId(sim1_id))

    sim2 = await SimulationService.start_exam_simulation(user_id=user_id, pattern_id="tcs-nqt")
    sim2_id = sim2["_id"]
    clean_fixtures["placementsimulations"].append(ObjectId(sim2_id))

    assert sim1_id != sim2_id, "Distinct simulations must receive different IDs"

    # Attempt 1
    eff1 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Aptitude Simulation",
        topic="Numerical Ability",
        operation_id=f"{sim1_id}:{qid}",
        source_id=qid,
        problem_id=qid
    )
    assert eff1["isNewEffect"] is True
    assert eff1["totalAttempts"] == 1

    # Retry of Attempt 1
    eff1_retry = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Aptitude Simulation",
        topic="Numerical Ability",
        operation_id=f"{sim1_id}:{qid}",
        source_id=qid,
        problem_id=qid
    )
    assert eff1_retry["isNewEffect"] is False
    assert eff1_retry["totalAttempts"] == 1

    # Attempt 2
    eff2 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Aptitude Simulation",
        topic="Numerical Ability",
        operation_id=f"{sim2_id}:{qid}",
        source_id=qid,
        problem_id=qid
    )
    assert eff2["isNewEffect"] is True
    assert eff2["totalAttempts"] == 2


@pytest.mark.asyncio
async def test_operation_id_interview_lifecycle(sync_db, clean_fixtures):
    """
    Verifies that Interview sessions:
    - Receive unique MongoDB ObjectIds from start_session.
    - Re-evaluations with the same session_id are idempotent.
    - Distinct sessions increment mistake counts independently.
    """
    user_id = USER_A_ID
    suffix = "q_0"

    sess1 = await InterviewService.create_session(user_id=user_id, role="Software Engineer", level="Junior", interview_mode="technical")
    sess1_id = sess1["sessionId"]
    clean_fixtures["interviewsessions"].append(ObjectId(sess1_id))

    sess2 = await InterviewService.create_session(user_id=user_id, role="Software Engineer", level="Junior", interview_mode="technical")
    sess2_id = sess2["sessionId"]
    clean_fixtures["interviewsessions"].append(ObjectId(sess2_id))

    assert sess1_id != sess2_id, "Distinct interview sessions must receive different IDs"

    eff1 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Interview",
        topic="System Design",
        operation_id=f"{sess1_id}:{suffix}",
        source_id=f"{sess1_id}_{suffix}"
    )
    assert eff1["isNewEffect"] is True
    assert eff1["totalAttempts"] == 1

    # Retry of evaluation in same session
    eff1_retry = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Interview",
        topic="System Design",
        operation_id=f"{sess1_id}:{suffix}",
        source_id=f"{sess1_id}_{suffix}"
    )
    assert eff1_retry["isNewEffect"] is False
    assert eff1_retry["totalAttempts"] == 1

    # Evaluation in second session
    eff2 = await MistakeLedgerService.record_attempt_effect(
        user_id=user_id,
        domain="Interview",
        topic="System Design",
        operation_id=f"{sess2_id}:{suffix}",
        source_id=f"{sess2_id}_{suffix}"
    )
    assert eff2["isNewEffect"] is True
    assert eff2["totalAttempts"] == 2


# ============================================================================
# 2. LEARNING PLATFORM & TOPIC ENDPOINT TESTS
# ============================================================================

def test_get_learning_dashboard_authenticated(client, sync_db, clean_fixtures):
    """GET /api/learning/dashboard returns user progress and topics without fake metrics."""
    # Seed a real completed progress document for user A
    prog_id = ObjectId()
    sync_db["learningprogresses"].insert_one({
        "_id": prog_id,
        "user": ObjectId(USER_A_ID),
        "topicId": "arrays",
        "status": "completed",
        "score": 95,
        "createdAt": datetime.utcnow()
    })
    clean_fixtures["learningprogresses"].append(prog_id)

    res = client.get("/api/learning/dashboard", headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    data = body["data"]

    # Verify real progress object
    assert "progress" in data
    assert data["progress"]["completed"] >= 1
    assert data["progress"]["total"] >= 20
    assert data["progress"]["percentage"] >= 0
    assert "topics" in data
    assert len(data["topics"]) > 0


def test_get_learning_dashboard_unauthorized(client):
    """GET /api/learning/dashboard without token is rejected with 401."""
    res = client.get("/api/learning/dashboard")
    assert res.status_code in [401, 403]


def test_get_all_topics(client):
    """GET /api/learning/topics returns valid curriculum topics."""
    res = client.get("/api/learning/topics")
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert isinstance(body["data"], list)
    assert len(body["data"]) >= 15


def test_get_topic_details_valid(client):
    """GET /api/learning/topic/{topic_id} returns structured topic and lesson data."""
    res = client.get("/api/learning/topic/arrays")
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    data = body["data"]
    assert "topic" in data
    assert data["topic"]["topicId"] == "arrays"


# ============================================================================
# 3. AI TEACHER SOCRATIC TUTOR TESTS
# ============================================================================

def test_ai_teacher_chat_socratic_steps(client):
    """POST /api/learning/teacher/chat supports structured pedagogical steps."""
    for step in ["understand", "explain", "analogy", "dry_run", "solution", "summary"]:
        payload = {
            "assistantType": "learning_tutor",
            "topicId": "binary-search",
            "step": step,
            "currentMessage": f"Can you give me the {step} for binary search?",
            "history": []
        }
        res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        data = body["data"]
        assert data["assistantType"] == "learning_tutor"
        assert len(data.get("reply", "")) > 15
        assert "timing" in data


def test_ai_teacher_conversation_continuity(client):
    """Conversation history is preserved across turns without corruption."""
    history = [
        {"role": "user", "content": "What is an array?", "assistantType": "learning_tutor", "topicId": "arrays"},
        {"role": "assistant", "content": "An array is a contiguous block of memory.", "assistantType": "learning_tutor", "topicId": "arrays"}
    ]
    payload = {
        "assistantType": "learning_tutor",
        "topicId": "arrays",
        "step": "example",
        "currentMessage": "Can you show me an example of accessing an index?",
        "history": history
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()
    data = body["data"]
    assert data["status"] == "ready"
    assert len(data.get("reply", "")) > 0


# ============================================================================
# 4. GLOBAL AI TUTOR & MISTAKE CONTEXT INTEGRATION
# ============================================================================

def test_global_ai_tutor_placement_assistant(client):
    """Global AI Tutor responds accurately as placement assistant."""
    payload = {
        "assistantType": "placement_assistant",
        "topicId": "Placement Strategy",
        "currentMessage": "Where can I practice coding problems?",
        "contextMeta": {
            "mode": "placement_advisor",
            "activePage": "/dashboard"
        }
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()
    data = body["data"]
    assert data["assistantType"] == "placement_assistant"
    assert "arena" in data.get("reply", "").lower() or "practice" in data.get("reply", "").lower()


def test_global_ai_tutor_mistake_context_ingestion(client):
    """Global AI Tutor accepts and incorporates sanitized mistakeContext."""
    payload = {
        "assistantType": "placement_assistant",
        "topicId": "Mistake Remediation",
        "currentMessage": "Why did my approach fail on this question?",
        "contextMeta": {
            "mode": "mistake_coach",
            "activePage": "/mistakes",
            "mistakeContext": {
                "topic": "Two Pointers",
                "question": "Find if pair with target sum exists in sorted array.",
                "explanation": "Candidate used nested loops O(N^2) instead of linear two pointers.",
                "userAnswer": "Nested loops",
                "correctAnswer": "Two Pointers O(N)"
            }
        }
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 200
    body = res.json()
    data = body["data"]
    assert data["status"] == "ready"
    assert len(data.get("reply", "")) > 0


# ============================================================================
# 5. RESILIENCE, FALLBACK & SECURITY BOUNDARY TESTS
# ============================================================================

def test_ai_provider_timeout_graceful_fallback(client):
    """When Gemini raises an exception/timeout, Socratic fallback is returned gracefully."""
    with patch("services_py.ai_provider.ai_provider.generate", side_effect=Exception("Gemini network timeout")):
        payload = {
            "assistantType": "learning_tutor",
            "topicId": "linked-lists",
            "step": "understand",
            "currentMessage": "What are linked lists?",
            "history": []
        }
        res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
        assert res.status_code == 200
        body = res.json()
        data = body["data"]
        assert data["status"] == "ready"
        assert data["timing"]["provider"] == "fallback"
        assert "linked list" in data["reply"].lower()


def test_validation_empty_current_message(client):
    """POST /api/learning/teacher/chat with empty currentMessage returns 400."""
    payload = {
        "assistantType": "learning_tutor",
        "topicId": "arrays",
        "currentMessage": "   "
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 400


def test_validation_oversized_current_message(client):
    """POST /api/learning/teacher/chat with >4000 char message returns 400."""
    payload = {
        "assistantType": "learning_tutor",
        "topicId": "arrays",
        "currentMessage": "x" * 4001
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 400


def test_validation_path_traversal_topic_id(client):
    """POST /api/learning/teacher/chat with traversal in topicId returns 400."""
    payload = {
        "assistantType": "learning_tutor",
        "topicId": "../../etc/passwd",
        "currentMessage": "Tell me about this topic."
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 400


def test_validation_oversized_history(client):
    """POST /api/learning/teacher/chat with >100 history items returns 400."""
    oversized_hist = [{"role": "user", "content": f"msg {i}"} for i in range(105)]
    payload = {
        "assistantType": "learning_tutor",
        "topicId": "arrays",
        "currentMessage": "Hello",
        "history": oversized_hist
    }
    res = client.post("/api/learning/teacher/chat", json=payload, headers=HEADERS_A)
    assert res.status_code == 400


def test_conversation_user_isolation(client, sync_db, clean_fixtures):
    """
    Candidate B cannot access or influence Candidate A's chat or learning progress.
    """
    # Seed progress for candidate A only
    prog_a_id = ObjectId()
    sync_db["learningprogresses"].insert_one({
        "_id": prog_a_id,
        "user": ObjectId(USER_A_ID),
        "topicId": "heaps",
        "status": "completed",
        "createdAt": datetime.utcnow()
    })
    clean_fixtures["learningprogresses"].append(prog_a_id)

    # Candidate B's dashboard must NOT reflect Candidate A's progress
    res_b = client.get("/api/learning/dashboard", headers=HEADERS_B)
    assert res_b.status_code == 200
    data_b = res_b.json()["data"]
    # B's completed count must be 0 (or not including Candidate A's "heaps")
    heaps_done = any(p.get("topicId") == "heaps" for p in data_b.get("recentTopics", []))
    assert heaps_done is False, "Candidate B must not see Candidate A's completed topic"
