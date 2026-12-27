"""
Stage 8.5.4 Test Suite: Admin Observability Authorization & Cross-Candidate Tenant Isolation
Verifies:
- 401 Unauthorized for unauthenticated requests
- 403 Forbidden for non-admin users attempting to access /admin/shadow-observability
- 200 OK for admin users on /admin/shadow-observability
- Reviewer role permissions for /reviewer/queue
- Tenant isolation: Candidate B cannot inspect Candidate A's shadow evaluation
- Privacy: Observability metrics disclose zero candidate answers, personal data, or credentials
"""
import os
import sys
import time
import pytest
from bson import ObjectId
from httpx import AsyncClient, ASGITransport

os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"
os.environ["DB_NAME"] = "interview_ai_test"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from main import app
from core.database import get_database, to_object_id
from core.security import create_access_token
from services_py.shadow_job_service import shadow_job_service


@pytest.fixture
async def setup_users():
    db = get_database()
    assert "test" in getattr(db, "name", "").lower(), "Must use test database"
    ts = int(time.time() * 1000)

    # 1. Student / Ordinary Candidate User
    student_id = str(ObjectId())
    await db["users"].insert_one({
        "_id": to_object_id(student_id),
        "email": f"student_{ts}@example.com",
        "name": "Candidate One",
        "role": "student",
        "isActive": True
    })
    student_token = create_access_token({"id": student_id, "role": "student"})

    # 2. Second Candidate User (for cross-tenant checks)
    student2_id = str(ObjectId())
    await db["users"].insert_one({
        "_id": to_object_id(student2_id),
        "email": f"student2_{ts}@example.com",
        "name": "Candidate Two",
        "role": "student",
        "isActive": True
    })
    student2_token = create_access_token({"id": student2_id, "role": "student"})

    # 3. Reviewer User
    reviewer_id = str(ObjectId())
    await db["users"].insert_one({
        "_id": to_object_id(reviewer_id),
        "email": f"reviewer_{ts}@example.com",
        "name": "Human Reviewer",
        "role": "reviewer",
        "isActive": True
    })
    reviewer_token = create_access_token({"id": reviewer_id, "role": "reviewer"})

    # 4. Administrator User
    admin_id = str(ObjectId())
    await db["users"].insert_one({
        "_id": to_object_id(admin_id),
        "email": f"admin_{ts}@example.com",
        "name": "System Administrator",
        "role": "admin",
        "isActive": True
    })
    admin_token = create_access_token({"id": admin_id, "role": "admin"})

    yield {
        "student": {"id": student_id, "token": student_token},
        "student2": {"id": student2_id, "token": student2_token},
        "reviewer": {"id": reviewer_id, "token": reviewer_token},
        "admin": {"id": admin_id, "token": admin_token}
    }

    # Teardown
    await db["users"].delete_many({"_id": {"$in": [
        to_object_id(student_id),
        to_object_id(student2_id),
        to_object_id(reviewer_id),
        to_object_id(admin_id)
    ]}})


@pytest.mark.asyncio
async def test_unauthenticated_requests_receive_401():
    """Unauthenticated requests must be rejected with 401."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Admin observability without token
        r1 = await client.get("/api/simulation/admin/shadow-observability")
        assert r1.status_code == 401

        # Reviewer queue without token
        r2 = await client.get("/api/simulation/reviewer/queue")
        assert r2.status_code == 401

        # Shadow status without token
        r3 = await client.get(f"/api/simulation/{str(ObjectId())}/shadow-status")
        assert r3.status_code == 401


@pytest.mark.asyncio
async def test_ordinary_user_receives_403_on_admin_and_reviewer_endpoints(setup_users):
    """Ordinary authenticated students must receive 403 Forbidden on administrative endpoints."""
    student_token = setup_users["student"]["token"]
    headers = {"Authorization": f"Bearer {student_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Student attempting to access admin observability
        r1 = await client.get("/api/simulation/admin/shadow-observability", headers=headers)
        assert r1.status_code == 403
        assert "Administrator privileges required" in r1.json().get("detail", {}).get("message", "")

        # Student attempting to access admin calibration metrics
        r2 = await client.get("/api/simulation/admin/calibration-metrics", headers=headers)
        assert r2.status_code == 403

        # Student attempting to access reviewer queue
        r3 = await client.get("/api/simulation/reviewer/queue", headers=headers)
        assert r3.status_code == 403
        assert "Reviewer or Administrator privileges required" in r3.json().get("detail", {}).get("message", "")


@pytest.mark.asyncio
async def test_admin_user_can_access_observability_and_calibration(setup_users):
    """Admin users must receive 200 OK on admin observability and calibration."""
    admin_token = setup_users["admin"]["token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Admin observability
        r1 = await client.get("/api/simulation/admin/shadow-observability", headers=headers)
        assert r1.status_code == 200
        data1 = r1.json()["data"]
        assert "total_jobs" in data1
        assert "evaluation_type_counts" in data1
        assert "latency" in data1

        # Admin calibration metrics
        r2 = await client.get("/api/simulation/admin/calibration-metrics", headers=headers)
        assert r2.status_code == 200
        data2 = r2.json()["data"]
        assert "error_analysis" in data2
        assert "inter_rater_reliability" in data2


@pytest.mark.asyncio
async def test_reviewer_permissions(setup_users):
    """Reviewers can access reviewer queue, but are forbidden from admin-only observability."""
    reviewer_token = setup_users["reviewer"]["token"]
    headers = {"Authorization": f"Bearer {reviewer_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # Reviewer can view review queue
        r_queue = await client.get("/api/simulation/reviewer/queue", headers=headers)
        assert r_queue.status_code == 200
        assert isinstance(r_queue.json()["data"], list)

        # Reviewer cannot access admin observability
        r_admin = await client.get("/api/simulation/admin/shadow-observability", headers=headers)
        assert r_admin.status_code == 403


@pytest.mark.asyncio
async def test_cross_candidate_tenant_isolation(setup_users):
    """Candidate B cannot inspect Candidate A's simulation shadow evaluation."""
    db = get_database()
    student1 = setup_users["student"]
    student2 = setup_users["student2"]

    sim_id = str(ObjectId())
    # Create simulation owned by Student 1
    await db["placementsimulations"].insert_one({
        "_id": to_object_id(sim_id),
        "userId": student1["id"],
        "status": "Completed"
    })
    # Enqueue and complete job for Student 1
    await shadow_job_service.enqueue_job(
        simulation_id=sim_id,
        user_id=student1["id"],
        payload={"authoritative_overall_score": 85},
        evaluation_type="automated_test"
    )

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Student 2 attempts to view Student 1's shadow evaluation: Must receive 404/unauthorized
        headers_student2 = {"Authorization": f"Bearer {student2['token']}"}
        r_unauth = await client.get(f"/api/simulation/{sim_id}/shadow-status", headers=headers_student2)
        assert r_unauth.status_code == 404, "Student 2 should not be able to find or observe Student 1's job"

        # 2. Student 1 accesses their own simulation: Must receive 200 OK
        headers_student1 = {"Authorization": f"Bearer {student1['token']}"}
        r_auth = await client.get(f"/api/simulation/{sim_id}/shadow-status", headers=headers_student1)
        assert r_auth.status_code == 200
        assert r_auth.json()["data"]["simulationId"] == sim_id
        # Raw prompt payload must NOT be exposed to candidate
        assert "payload" not in r_auth.json()["data"]

    # Cleanup
    await db["shadow_evaluation_jobs"].delete_one({"simulationId": sim_id})
    await db["placementsimulations"].delete_one({"_id": to_object_id(sim_id)})


@pytest.mark.asyncio
async def test_observability_metrics_privacy_guarantee(setup_users):
    """Aggregated metrics must NEVER disclose candidate answers, personal identifiers or API keys."""
    admin_token = setup_users["admin"]["token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        r = await client.get("/api/simulation/admin/shadow-observability", headers=headers)
        assert r.status_code == 200
        content_str = r.text.lower()

        # Check for forbidden sensitive leaks
        assert "password" not in content_str
        assert "gemini_api_key" not in content_str
        assert "ai_token" not in content_str
        assert "jwt_secret" not in content_str
        assert "candidateanswers" not in content_str
        assert "answer_text" not in content_str
