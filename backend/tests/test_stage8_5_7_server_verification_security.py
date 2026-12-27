"""
InterviewPilot AI - Stage 8.5.7 Server-Side Practice Verification & Security Tests

CRITICAL SECURITY REQUIREMENT:
The backend must never trust client-provided payloads like `passed: True` or `score: 100`.
It must independently query and validate actual stored submissions in MongoDB.

Tests:
1. Attack 1: Forged payload rejection (no submissionId -> 400).
2. Attack 2: Unaccepted submission rejection (Wrong Answer / Runtime Error -> 400).
3. Attack 3: Target mismatch rejection (problemId != task.resourceId -> 400).
4. Attack 4: Historical replay rejection (submission.createdAt < task.createdAt -> 400).
5. Attack 5: Cross-tenant attack rejection (User A uses User B submission -> 403).
6. Attack 6: Duplicate reuse rejection (same submissionId used for 2 tasks -> 400).
7. Happy Path: Authentic passing submission -> task completed, mistake resolved, progress updated.
8. REST API Endpoints:
   - GET /api/remediation/platform-intelligence
   - POST /api/remediation/verify-task
   - GET /api/remediation/summary
   - POST /api/simulation/{sim_id}/verify-remediation
"""

import os
import sys
import uuid
import pytest
from datetime import datetime, timedelta
from bson import ObjectId
from httpx import AsyncClient, ASGITransport

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from main import app
from core.database import get_database, to_object_id
from core.security import create_access_token
from services_py.remediation_service import remediation_service


@pytest.mark.asyncio
async def test_forged_payload_and_self_reporting_rejection():
    """
    ATTACK VECTOR 1: Client submits self-reported `passed: True` and `score: 100`
    without providing an authentic submissionId.
    Must be rejected with HTTP 400 Bad Request.
    """
    db = get_database()
    user_id = str(ObjectId())

    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"forge_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True
    })

    # Setup active remediation task
    task_id = "task_forge_1"
    prog_doc = {
        "userId": user_id,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 1,
        "completedTasks": 0,
        "completionPercentage": 0.0,
        "tasks": [{
            "taskId": task_id,
            "round": "coding",
            "domain": "Coding Arena",
            "topic": "Dynamic Programming",
            "resourceId": "prob_kadane_1",
            "status": "pending",
            "createdAt": datetime.utcnow()
        }],
        "createdAt": datetime.utcnow()
    }
    await db["candidate_remediation_progress"].insert_one(prog_doc)

    user_token = create_access_token({"id": user_id})
    headers = {"Authorization": f"Bearer {user_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # Attack payload with self-reported completion
        forged_payload = {
            "taskId": task_id,
            "attemptData": {
                "score": 100,
                "passed": True,
                "evidence": "I solved this locally in my IDE"
            }
        }
        resp = await ac.post("/api/remediation/verify-task", json=forged_payload, headers=headers)
        assert resp.status_code == 400
        assert "submissionid is required" in resp.json()["detail"].lower()

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})


@pytest.mark.asyncio
async def test_unaccepted_submission_rejection():
    """
    ATTACK VECTOR 2: Candidate submits a real submission ID, but the submission
    status is 'Wrong Answer' or has failed test cases.
    Must be rejected with HTTP 400 Bad Request.
    """
    db = get_database()
    user_id = str(ObjectId())

    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"unacc_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True
    })

    task_id = "task_unaccepted_1"
    prog_doc = {
        "userId": user_id,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 1,
        "completedTasks": 0,
        "completionPercentage": 0.0,
        "tasks": [{
            "taskId": task_id,
            "round": "coding",
            "domain": "Coding Arena",
            "topic": "Dynamic Programming",
            "resourceId": "prob_kadane_1",
            "status": "pending",
            "createdAt": datetime.utcnow()
        }],
        "createdAt": datetime.utcnow()
    }
    await db["candidate_remediation_progress"].insert_one(prog_doc)

    # Insert a real, but failed submission
    sub_fail = {
        "userId": user_id,
        "problemId": "prob_kadane_1",
        "code": "def solve(): return 0",
        "status": "Wrong Answer",
        "error": "Failed 3/10 test cases",
        "createdAt": datetime.utcnow()
    }
    sub_res = await db["submissions"].insert_one(sub_fail)
    sub_id = str(sub_res.inserted_id)

    user_token = create_access_token({"id": user_id})
    headers = {"Authorization": f"Bearer {user_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        payload = {
            "taskId": task_id,
            "attemptData": {"submissionId": sub_id}
        }
        resp = await ac.post("/api/remediation/verify-task", json=payload, headers=headers)
        assert resp.status_code == 400
        assert "not accepted" in resp.json()["detail"].lower()

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["submissions"].delete_one({"_id": to_object_id(sub_id)})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})


@pytest.mark.asyncio
async def test_target_problem_mismatch_rejection():
    """
    ATTACK VECTOR 3: Candidate submits an accepted submission, but for a completely
    different problem than the assigned remediation task.
    Must be rejected with HTTP 400 Bad Request.
    """
    db = get_database()
    user_id = str(ObjectId())

    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"mismatch_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True
    })

    task_id = "task_mismatch_1"
    prog_doc = {
        "userId": user_id,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 1,
        "completedTasks": 0,
        "completionPercentage": 0.0,
        "tasks": [{
            "taskId": task_id,
            "round": "coding",
            "domain": "Coding Arena",
            "topic": "Dynamic Programming",
            "resourceId": "prob_target_dp_42",
            "status": "pending",
            "createdAt": datetime.utcnow()
        }],
        "createdAt": datetime.utcnow()
    }
    await db["candidate_remediation_progress"].insert_one(prog_doc)

    # Insert accepted submission for an entirely different problem
    sub_diff = {
        "userId": user_id,
        "problemId": "prob_completely_different_99",
        "status": "Accepted",
        "createdAt": datetime.utcnow()
    }
    sub_res = await db["submissions"].insert_one(sub_diff)
    sub_id = str(sub_res.inserted_id)

    user_token = create_access_token({"id": user_id})
    headers = {"Authorization": f"Bearer {user_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        payload = {
            "taskId": task_id,
            "attemptData": {"submissionId": sub_id}
        }
        resp = await ac.post("/api/remediation/verify-task", json=payload, headers=headers)
        assert resp.status_code == 400
        assert "does not match task target" in resp.json()["detail"].lower()

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["submissions"].delete_one({"_id": to_object_id(sub_id)})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})


@pytest.mark.asyncio
async def test_historical_submission_replay_rejection():
    """
    ATTACK VECTOR 4: Candidate attempts to verify a newly assigned remediation task
    using an old submission created before the task was diagnosed.
    Must be rejected with HTTP 400 Bad Request.
    """
    db = get_database()
    user_id = str(ObjectId())

    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"replay_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True
    })

    # Task created today
    task_id = "task_replay_1"
    task_time = datetime.utcnow()
    prog_doc = {
        "userId": user_id,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 1,
        "completedTasks": 0,
        "completionPercentage": 0.0,
        "tasks": [{
            "taskId": task_id,
            "round": "coding",
            "domain": "Coding Arena",
            "topic": "Arrays",
            "resourceId": "prob_arrays_1",
            "status": "pending",
            "createdAt": task_time
        }],
        "createdAt": task_time
    }
    await db["candidate_remediation_progress"].insert_one(prog_doc)

    # Historical submission created 3 days earlier
    old_sub = {
        "userId": user_id,
        "problemId": "prob_arrays_1",
        "status": "Accepted",
        "createdAt": task_time - timedelta(days=3)
    }
    sub_res = await db["submissions"].insert_one(old_sub)
    sub_id = str(sub_res.inserted_id)

    user_token = create_access_token({"id": user_id})
    headers = {"Authorization": f"Bearer {user_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        payload = {
            "taskId": task_id,
            "attemptData": {"submissionId": sub_id}
        }
        resp = await ac.post("/api/remediation/verify-task", json=payload, headers=headers)
        assert resp.status_code == 400
        assert "replay rejected" in resp.json()["detail"].lower()

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["submissions"].delete_one({"_id": to_object_id(sub_id)})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})


@pytest.mark.asyncio
async def test_cross_tenant_submission_attack_rejection():
    """
    ATTACK VECTOR 5: Candidate A attempts to verify their task using an accepted
    submission that belongs to Candidate B.
    Must be rejected with HTTP 403 Forbidden.
    """
    db = get_database()
    user_a = str(ObjectId())
    user_b = str(ObjectId())

    await db["users"].insert_many([
        {"_id": to_object_id(user_a), "email": "usera_test@test.com", "role": "student", "isActive": True},
        {"_id": to_object_id(user_b), "email": "userb_test@test.com", "role": "student", "isActive": True}
    ])

    task_id = "task_tenant_1"
    prog_doc = {
        "userId": user_a,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 1,
        "completedTasks": 0,
        "completionPercentage": 0.0,
        "tasks": [{
            "taskId": task_id,
            "round": "coding",
            "domain": "Coding Arena",
            "topic": "Graphs",
            "resourceId": "prob_graphs_1",
            "status": "pending",
            "createdAt": datetime.utcnow()
        }],
        "createdAt": datetime.utcnow()
    }
    await db["candidate_remediation_progress"].insert_one(prog_doc)

    # Candidate B solved the problem
    sub_user_b = {
        "userId": user_b,
        "problemId": "prob_graphs_1",
        "status": "Accepted",
        "createdAt": datetime.utcnow()
    }
    sub_res = await db["submissions"].insert_one(sub_user_b)
    sub_b_id = str(sub_res.inserted_id)

    # Candidate A attempts to use Candidate B's submission
    user_a_token = create_access_token({"id": user_a})
    headers = {"Authorization": f"Bearer {user_a_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        payload = {
            "taskId": task_id,
            "attemptData": {"submissionId": sub_b_id}
        }
        resp = await ac.post("/api/remediation/verify-task", json=payload, headers=headers)
        assert resp.status_code == 403
        assert "forbidden" in resp.json()["detail"].lower()

    # Clean up
    await db["users"].delete_many({"_id": {"$in": [to_object_id(user_a), to_object_id(user_b)]}})
    await db["submissions"].delete_one({"_id": to_object_id(sub_b_id)})
    await db["candidate_remediation_progress"].delete_many({"userId": user_a})


@pytest.mark.asyncio
async def test_duplicate_submission_reuse_rejection():
    """
    ATTACK VECTOR 6: Candidate attempts to consume the exact same submission ID
    to verify multiple different remediation tasks.
    First task verification succeeds; second task verification must fail with 400.
    """
    db = get_database()
    user_id = str(ObjectId())

    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"reuse_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True
    })

    task_1 = "task_reuse_1"
    task_2 = "task_reuse_2"
    task_time = datetime.utcnow() - timedelta(minutes=5)

    prog_doc = {
        "userId": user_id,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 2,
        "completedTasks": 0,
        "completionPercentage": 0.0,
        "tasks": [
            {
                "taskId": task_1,
                "round": "coding",
                "domain": "Coding Arena",
                "topic": "Strings",
                "resourceId": "prob_str_1",
                "status": "pending",
                "createdAt": task_time
            },
            {
                "taskId": task_2,
                "round": "coding",
                "domain": "Coding Arena",
                "topic": "Strings",
                "resourceId": "prob_str_1",
                "status": "pending",
                "createdAt": task_time
            }
        ],
        "createdAt": task_time
    }
    await db["candidate_remediation_progress"].insert_one(prog_doc)

    # Valid accepted submission
    sub = {
        "userId": user_id,
        "problemId": "prob_str_1",
        "status": "Accepted",
        "createdAt": datetime.utcnow()
    }
    sub_res = await db["submissions"].insert_one(sub)
    sub_id = str(sub_res.inserted_id)

    user_token = create_access_token({"id": user_id})
    headers = {"Authorization": f"Bearer {user_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # First verification succeeds
        resp1 = await ac.post("/api/remediation/verify-task", json={
            "taskId": task_1,
            "attemptData": {"submissionId": sub_id}
        }, headers=headers)
        assert resp1.status_code == 200
        assert resp1.json()["data"]["status"] == "completed"

        # Second verification with same submissionId must fail
        resp2 = await ac.post("/api/remediation/verify-task", json={
            "taskId": task_2,
            "attemptData": {"submissionId": sub_id}
        }, headers=headers)
        assert resp2.status_code == 400
        assert "duplicate reuse is rejected" in resp2.json()["detail"].lower()

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["submissions"].delete_one({"_id": to_object_id(sub_id)})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})
    await db["remediation_verified_submissions"].delete_many({"submissionId": sub_id})


@pytest.mark.asyncio
async def test_happy_path_practice_verification_and_mistake_resolution():
    """
    HAPPY PATH:
    1. Candidate practices and submits accepted solution.
    2. Verification succeeds via REST endpoint.
    3. Task status transitions to 'completed'.
    4. Post-practice score (100%) recorded.
    5. Linked mistake in db['mistakes'] marked resolved.
    6. Candidate progress percentage recomputed accurately.
    """
    db = get_database()
    user_id = str(ObjectId())

    await db["users"].insert_one({
        "_id": to_object_id(user_id),
        "email": f"happy_test_{uuid.uuid4().hex[:6]}@test.com",
        "role": "student",
        "isActive": True
    })

    # Insert an unresolved mistake
    await db["mistakes"].insert_one({
        "userId": user_id,
        "domain": "Coding Arena",
        "topic": "Sliding Window",
        "question": "Longest Substring Without Repeating Characters",
        "resolved": False,
        "attemptCount": 2,
        "createdAt": datetime.utcnow()
    })

    task_id = "task_happy_1"
    task_time = datetime.utcnow() - timedelta(minutes=10)

    prog_doc = {
        "userId": user_id,
        "simulationId": "platform",
        "status": "in_progress",
        "totalTasks": 2,
        "completedTasks": 0,
        "completionPercentage": 0.0,
        "tasks": [
            {
                "taskId": task_id,
                "round": "coding",
                "domain": "Coding Arena",
                "topic": "Sliding Window",
                "resourceId": "prob_sw_1",
                "status": "pending",
                "createdAt": task_time
            },
            {
                "taskId": "task_happy_2",
                "round": "aptitude",
                "domain": "Aptitude Practice",
                "topic": "Time and Work",
                "status": "pending",
                "createdAt": task_time
            }
        ],
        "createdAt": task_time
    }
    await db["candidate_remediation_progress"].insert_one(prog_doc)

    # Valid accepted submission
    sub = {
        "userId": user_id,
        "problemId": "prob_sw_1",
        "status": "Accepted",
        "createdAt": datetime.utcnow()
    }
    sub_res = await db["submissions"].insert_one(sub)
    sub_id = str(sub_res.inserted_id)

    user_token = create_access_token({"id": user_id})
    headers = {"Authorization": f"Bearer {user_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.post("/api/remediation/verify-task", json={
            "taskId": task_id,
            "attemptData": {"submissionId": sub_id}
        }, headers=headers)
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["status"] == "completed"
        assert data["verifiedScore"] == 100.0
        assert data["completedTasks"] == 1
        assert data["totalTasks"] == 2
        assert data["completionPercentage"] == 50.0

        # Query summary endpoint
        summary_resp = await ac.get("/api/remediation/summary", headers=headers)
        assert summary_resp.status_code == 200
        sum_data = summary_resp.json()["data"]
        assert sum_data["completedTasks"] >= 1

    # Verify linked mistake in db["mistakes"] is resolved
    m_resolved = await db["mistakes"].find_one({"userId": user_id, "topic": "Sliding Window"})
    assert m_resolved is not None
    assert m_resolved["resolved"] is True

    # Clean up
    await db["users"].delete_one({"_id": to_object_id(user_id)})
    await db["submissions"].delete_one({"_id": to_object_id(sub_id)})
    await db["mistakes"].delete_many({"userId": user_id})
    await db["candidate_remediation_progress"].delete_many({"userId": user_id})
    await db["remediation_verified_submissions"].delete_many({"submissionId": sub_id})
