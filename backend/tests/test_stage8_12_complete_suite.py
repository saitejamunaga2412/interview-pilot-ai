"""
Stage 8.12 — SQLite Authorizer/CPU Guard, Multi-Domain Course Navigation, Enrollment, Progress & AI Tutor Verification Suite.

Tests:
1. SQLite Sandbox C-Authorizer & Progress Handler Safety:
   - Default `mode="readonly"` executes SELECT cleanly and rejects INSERT/DELETE/UPDATE/CREATE/PRAGMA/ATTACH
   - Controlled `mode="dml"` allows disposable DML writes and discards state completely after execution (zero cross-request leakage)
   - Infinite recursive CTE hits opcode progress limit cleanly (HTTP 400 timeout/abort guard)
2. Reusable 7-Domain Learning Engine & Course Enrollment:
   - Canonical contentStatus flags (`COMPLETE`, `STARTER CONTENT`, `IN PROGRESS`) across all 7 domains
   - `POST /api/learning/enroll` persists course enrollment into `users.enrolledCourses` -> reflected in `/api/learning/domains` and `/api/dashboard/global`
3. Course IDE Sidebar, Prev/Next Lesson Navigation & Multi-Domain Exercise Modes:
   - `sql-l1-fundamentals` -> `exerciseMode="sql"`, `sqlSandboxMode="readonly"`, `prevTopic=None`, `nextTopic="sql-l2-basic-queries"`, 5 schema tables
   - `sql-l3-dml` -> `sqlSandboxMode="dml"`, `prevTopic="sql-l2-basic-queries"`, `nextTopic="sql-l4-functions"`
   - `react-architecture` -> `exerciseMode="web_preview"`
   - `arrays` -> `exerciseMode="coding_arena"`
   - `genai-rag-systems` -> `exerciseMode="conceptual_lab"`
4. AI Tutor `currentExercise` + 6-Part Concept Structure Prompt Injection

Strictly isolated to `_FakeDB` with `ENV=test`, `TESTING=true`, `DB_NAME=interview_ai_test`.
"""
import os
import sys
from pathlib import Path

import pytest
from bson import ObjectId
from fastapi import FastAPI
from fastapi.testclient import TestClient

os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["DB_NAME"] = "interview_ai_test"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core import security as security_mod
from core.security import create_access_token
from routers import dashboard as dashboard_router_mod, learning as learning_router_mod
from services_py import (
    ai_teacher as ai_teacher_mod,
    dashboard_service as dashboard_service_mod,
    learning_service as learning_service_mod,
    recommendation_engine as rec_engine_mod,
    remediation_service as rem_service_mod,
)
from tests.test_stage8_11_complete_suite import _FakeDB


@pytest.fixture()
def stage812_env(monkeypatch):
    fake_db = _FakeDB()
    for mod in (
        security_mod,
        dashboard_router_mod,
        learning_router_mod,
        dashboard_service_mod,
        learning_service_mod,
        rec_engine_mod,
        rem_service_mod,
        ai_teacher_mod,
    ):
        if hasattr(mod, "get_database"):
            monkeypatch.setattr(mod, "get_database", lambda: fake_db)

    async def _offline(*args, **kwargs):
        raise RuntimeError("Offline deterministic test")

    monkeypatch.setattr(dashboard_service_mod.ai_provider, "generate_json", _offline)

    uid = ObjectId()
    fake_db["users"].docs.append({
        "_id": uid,
        "name": "Stage 812 Student",
        "email": "student812@example.test",
        "role": "student",
        "isActive": True,
        "tokenVersion": 0,
        "streak": 1,
        "career": {"targetRole": "Software Engineer"},
    })

    app = FastAPI()
    app.include_router(dashboard_router_mod.router)
    app.include_router(learning_router_mod.router)
    client = TestClient(app)
    headers = {
        "Authorization": f"Bearer {create_access_token({'id': str(uid), 'email': 'student812@example.test', 'role': 'student', 'tokenVersion': 0})}"
    }
    return {"client": client, "db": fake_db, "headers": headers}


def test_sqlite_authorizer_readonly_dml_and_cpu_guard(stage812_env):
    client = stage812_env["client"]
    headers = stage812_env["headers"]

    # 1. Read-only mode executes SELECT cleanly
    r_sel = client.post(
        "/api/learning/sql/execute",
        headers=headers,
        json={"query": "SELECT id, name FROM students ORDER BY id;"},
    )
    assert r_sel.status_code == 200
    data = r_sel.json()["data"]
    assert data["mode"] == "readonly"
    assert data["rowCount"] == 5

    # 2. Read-only mode rejects mutations even though table is :memory:
    for blocked in (
        "INSERT INTO students VALUES (99, 'Hack', 1, 9.0, 2026, 'h@u.edu');",
        "DELETE FROM students WHERE id = 1;",
        "UPDATE students SET gpa = 10.0;",
        "CREATE TABLE evil (x INT);",
        "PRAGMA database_list;",
        "ATTACH DATABASE ':memory:' AS extra;",
        "SELECT load_extension('evil.so');",
    ):
        r_bad = client.post("/api/learning/sql/execute", headers=headers, json={"query": blocked})
        assert r_bad.status_code == 400

    # 3. Disposable DML mode allows mutation inside ephemeral DB & leaves next call untouched
    r_dml = client.post(
        "/api/learning/sql/execute",
        headers=headers,
        json={
            "mode": "dml",
            "query": "INSERT INTO students VALUES (99, 'Temp Student', 1, 9.1, 2026, 'temp@u.edu'); SELECT name FROM students WHERE id = 99;",
        },
    )
    assert r_dml.status_code == 200
    assert r_dml.json()["data"]["rows"] == [["Temp Student"]]

    r_after = client.post(
        "/api/learning/sql/execute",
        headers=headers,
        json={"query": "SELECT id FROM students WHERE id = 99;"},
    )
    assert r_after.status_code == 200
    assert r_after.json()["data"]["rowCount"] == 0

    # 4. Infinite recursive CTE with aggregation hits SQLite VM opcode step cap cleanly
    r_loop = client.post(
        "/api/learning/sql/execute",
        headers=headers,
        json={"query": "WITH RECURSIVE cnt(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM cnt) SELECT COUNT(*) FROM cnt;"},
    )
    assert r_loop.status_code == 400
    assert "step limit" in r_loop.json()["detail"]["message"].lower()


def test_course_enrollment_ide_sidebar_prev_next_and_domain_modes(stage812_env, monkeypatch):
    client = stage812_env["client"]
    headers = stage812_env["headers"]

    # 1. Initial domains list shows honest statuses & zero fake enrollment/progress
    dom0 = client.get("/api/learning/domains", headers=headers).json()["data"]
    assert len(dom0["domains"]) == 7
    assert dom0["enrolledCourses"] == []
    sql_c = [c for d in dom0["domains"] for c in d["courses"] if c["courseId"] == "sql-complete"][0]
    assert sql_c["contentStatus"] == "COMPLETE"
    assert sql_c["completionPercentage"] == 0

    # 2. Course enrollment persists into /api/learning/domains & /api/dashboard/global
    enr = client.post("/api/learning/enroll", headers=headers, json={"courseId": "sql-complete"})
    assert enr.status_code == 200
    assert "sql-complete" in enr.json()["data"]["enrolledCourses"]

    dom1 = client.get("/api/learning/domains", headers=headers).json()["data"]
    assert "sql-complete" in dom1["enrolledCourses"]
    dash = client.get("/api/dashboard/global", headers=headers).json()["data"]
    assert "sql-complete" in dash["learningStats"]["enrolledCourses"]

    # 3. Topic IDE Course Context & Prev/Next Links & Domain Exercise Modes
    sql1 = client.get("/api/learning/topic/sql-l1-fundamentals", headers=headers).json()["data"]
    ctx1 = sql1["courseContext"]
    assert ctx1["courseId"] == "sql-complete"
    assert ctx1["prevTopic"] is None
    assert ctx1["nextTopic"]["topicId"] == "sql-l2-basic-queries"
    assert ctx1["exerciseMode"] == "sql"
    assert ctx1["sqlSandboxMode"] == "readonly"
    assert len(ctx1["sqlSchema"]) == 5

    sql3 = client.get("/api/learning/topic/sql-l3-dml", headers=headers).json()["data"]
    assert sql3["courseContext"]["sqlSandboxMode"] == "dml"
    assert sql3["courseContext"]["prevTopic"]["topicId"] == "sql-l2-basic-queries"
    assert sql3["courseContext"]["nextTopic"]["topicId"] == "sql-l4-functions"

    assert client.get("/api/learning/topic/react-architecture", headers=headers).json()["data"]["courseContext"]["exerciseMode"] == "web_preview"
    assert client.get("/api/learning/topic/arrays", headers=headers).json()["data"]["courseContext"]["exerciseMode"] == "coding_arena"
    assert client.get("/api/learning/topic/genai-rag-systems", headers=headers).json()["data"]["courseContext"]["exerciseMode"] == "conceptual_lab"

    # 4. Mark Complete persists progress cleanly & updates course sidebar + Dashboard
    done_res = client.post(
        "/api/learning/progress",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "status": "completed", "courseId": "sql-complete"},
    )
    assert done_res.status_code == 200
    sql1_after = client.get("/api/learning/topic/sql-l1-fundamentals", headers=headers).json()["data"]
    assert sql1_after["progress"]["status"] == "completed"
    assert sql1_after["courseContext"]["completedTopics"] == 1

    # 5. AI Tutor receives currentExercise + 6-part teaching prompt structure
    prompts = []

    async def _cap(prompt, system_instruction="", history=None, **kwargs):
        prompts.append(system_instruction)
        return "Structured response."

    monkeypatch.setattr(ai_teacher_mod.ai_provider, "generate", _cap)
    chat_res = client.post(
        "/api/learning/teacher/chat",
        headers=headers,
        json={
            "assistantType": "learning_tutor",
            "topicId": "sql-l1-fundamentals",
            "currentMessage": "Explain this concept",
            "step": "explain",
            "contextMeta": {
                "courseContext": {
                    "domainTitle": "Databases",
                    "courseTitle": "Complete SQL Mastery (Levels 1-10)",
                    "topicTitle": "Databases, Tables & Keys",
                    "explanationLevel": "beginner",
                    "currentExercise": "SELECT id, name, gpa FROM students;",
                }
            },
        },
    )
    assert chat_res.status_code == 200
    assert prompts
    assert "Current Practice Exercise:" in prompts[0]
    assert "TEACHING STRUCTURE FOR CONCEPT QUESTIONS:" in prompts[0]
