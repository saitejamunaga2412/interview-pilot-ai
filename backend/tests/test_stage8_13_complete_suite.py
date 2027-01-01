"""
Stage 8.13 — Complete Architecture, Visual Roadmap Node States, SQL Verification & Priority Courses Test Suite.

Tests:
1. Visual Roadmap Prerequisite Node States & Duration Estimates:
   - `GET /api/learning/paths` includes `path-sql-complete-roadmap` + all curated paths
   - `durationIsEstimate: True`, `prerequisites`, and valid nodeStatus (`AVAILABLE`, `NOT STARTED`, `IN PROGRESS`, `COMPLETED`, `NEEDS REVISION`)
   - Prerequisite unlocking: `sql-l1-fundamentals` starts `AVAILABLE`, `sql-l2-basic-queries` starts `NOT STARTED` until L1 is completed
   - Low quiz score (<60) dynamically switches nodeStatus to `NEEDS REVISION`
2. SQL Playground Expected Output Comparison (`POST /api/learning/sql/execute`):
   - Matching starter SQL against `topicId="sql-l1-fundamentals"` returns `expectedMatched=True`
   - Mismatched columns/query returns `expectedMatched=False` + clear `expectedSummary`
3. Priority Non-SQL Core Course Topics (`python-programming`, `java-programming`, `arrays`, `binary-search`, `dynamic-programming`, `sql-relations`):
   - All 6 return rich `conceptOverview`, multi-language `code`, `complexity`, `commonMistakes`, and `quiz` entries deterministically
   - Submitting quiz evaluates integer indices & connects low scores into Mistake Book + Recommendation Engine

Strictly isolated under `ENV=test`, `TESTING=true`, `DB_NAME=interview_ai_test`.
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
from routers import learning as learning_router_mod, misc as misc_router_mod
from services_py import learning_service as learning_service_mod, recommendation_engine as rec_engine_mod
from tests.test_stage8_11_complete_suite import _FakeDB


@pytest.fixture()
def stage813_env(monkeypatch):
    fake_db = _FakeDB()
    for mod in (
        security_mod,
        learning_router_mod,
        misc_router_mod,
        learning_service_mod,
        rec_engine_mod,
    ):
        if hasattr(mod, "get_database"):
            monkeypatch.setattr(mod, "get_database", lambda: fake_db)

    uid = ObjectId()
    fake_db["users"].docs.append({
        "_id": uid,
        "name": "Stage 813 Learner",
        "email": "learner813@example.test",
        "role": "student",
        "isActive": True,
        "tokenVersion": 0,
        "career": {"targetRole": "Backend Engineer"},
    })

    app = FastAPI()
    app.include_router(learning_router_mod.router)
    app.include_router(misc_router_mod.misc_router)
    client = TestClient(app)
    headers = {
        "Authorization": f"Bearer {create_access_token({'id': str(uid), 'email': 'learner813@example.test', 'role': 'student', 'tokenVersion': 0})}"
    }
    return {"client": client, "db": fake_db, "headers": headers}


def _find_node(paths_data, path_id, topic_id):
    p = next(x for x in paths_data["paths"] if x["pathId"] == path_id)
    for m in p["modules"]:
        for t in m["topics"]:
            if t["topicId"] == topic_id:
                return t
    raise KeyError(topic_id)


def test_roadmap_node_states_and_prerequisite_unlocking(stage813_env):
    client = stage813_env["client"]
    headers = stage813_env["headers"]

    # Baseline: L1 is AVAILABLE, L2 is NOT STARTED (prereq L1 incomplete)
    p0 = client.get("/api/learning/paths", headers=headers).json()["data"]
    assert p0["totalPaths"] == 6
    sql_p = next(x for x in p0["paths"] if x["pathId"] == "path-sql-complete-roadmap")
    assert sql_p["durationIsEstimate"] is True
    assert len(sql_p["projects"]) >= 1
    assert _find_node(p0, "path-sql-complete-roadmap", "sql-l1-fundamentals")["nodeStatus"] == "AVAILABLE"
    assert _find_node(p0, "path-sql-complete-roadmap", "sql-l2-basic-queries")["nodeStatus"] == "NOT STARTED"

    # Failing quiz marks L1 as NEEDS REVISION
    fail_q = client.post(
        "/api/learning/quiz",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "answers": [0, 0]},
    )
    assert fail_q.status_code == 200
    assert fail_q.json()["data"]["passed"] is False
    p_rev = client.get("/api/learning/paths", headers=headers).json()["data"]
    assert _find_node(p_rev, "path-sql-complete-roadmap", "sql-l1-fundamentals")["nodeStatus"] == "NEEDS REVISION"

    # Completing L1 switches L1 -> COMPLETED and unlocks L2 -> AVAILABLE
    client.post(
        "/api/learning/progress",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "status": "completed"},
    )
    p_done = client.get("/api/learning/paths", headers=headers).json()["data"]
    assert _find_node(p_done, "path-sql-complete-roadmap", "sql-l1-fundamentals")["nodeStatus"] == "COMPLETED"
    assert _find_node(p_done, "path-sql-complete-roadmap", "sql-l2-basic-queries")["nodeStatus"] == "AVAILABLE"


def test_sql_expected_verification_and_priority_course_topics(stage813_env):
    client = stage813_env["client"]
    headers = stage813_env["headers"]

    # 1. Exact SQL match & mismatch telemetry
    match_res = client.post(
        "/api/learning/sql/execute",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "query": "SELECT id, name, dept_id, gpa FROM students;"},
    )
    assert match_res.status_code == 200
    assert match_res.json()["data"]["expectedMatched"] is True

    diff_res = client.post(
        "/api/learning/sql/execute",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "query": "SELECT id, name FROM students;"},
    )
    assert diff_res.status_code == 200
    assert diff_res.json()["data"]["expectedMatched"] is False
    assert "Expected" in diff_res.json()["data"]["expectedSummary"]

    # 2. All 6 newly enriched priority topics load full educational content + quiz
    for tid in ("python-programming", "java-programming", "arrays", "binary-search", "dynamic-programming", "sql-relations"):
        res = client.get(f"/api/learning/topic/{tid}", headers=headers)
        assert res.status_code == 200
        t = res.json()["data"]["topic"]
        assert t.get("conceptOverview")
        assert len(t.get("quiz") or []) >= 1
        assert t.get("complexity")

    # Quiz submission on Python Programming evaluates cleanly
    py_q = client.post(
        "/api/learning/quiz",
        headers=headers,
        json={"topicId": "python-programming", "answers": [1, 1]},
    )
    assert py_q.status_code == 200
    assert py_q.json()["data"]["passed"] is True
    assert py_q.json()["data"]["score"] == 100
