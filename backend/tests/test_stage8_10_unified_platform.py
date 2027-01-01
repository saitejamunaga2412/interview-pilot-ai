"""
Stage 8.10 — Unified Placement Platform Cross-Module Integration Suite.

Tests connected student flows across:
- New user Dashboard baseline & zero fabricated stats
- Learning progress excluding completed lessons from recommendations
- Coding/Aptitude Mistake Book -> Learning Hub slug & explainable recommendations
- Assessment weakness & updated Dashboard telemetry + Daily 3-Step Triad
- Resume upload/analysis -> skill-gap Learning recommendations -> versioned update
- Company Preparation -> mapped Learning Hub lessons
- Auth & cross-user/admin/reviewer role protections

Uses strictly synthetic fixtures and isolated in-memory collections (ENV=test, TESTING=true, DB_NAME=interview_ai_test).
"""
import io
import os
import sys
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import pytest
from bson import ObjectId
from fastapi import FastAPI
from fastapi.testclient import TestClient
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas as rl_canvas

os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["DB_NAME"] = "interview_ai_test"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core import config as config_mod
from core import security as security_mod
from core.security import create_access_token
from routers import (
    company as company_router_mod,
    dashboard as dashboard_router_mod,
    learning as learning_router_mod,
    misc as misc_router_mod,
    resume as resume_router_mod,
)
from services_py import (
    ai_teacher as ai_teacher_mod,
    ats_service as ats_service_mod,
    company_service as company_service_mod,
    dashboard_service as dashboard_service_mod,
    learning_service as learning_service_mod,
    recommendation_engine as rec_engine_mod,
    remediation_service as rem_service_mod,
    resume_improvement_service as rimp_mod,
    resume_service as resume_service_mod,
)


class _FakeCursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = list(docs)

    def sort(self, key: Any, direction: int = -1):
        if isinstance(key, list):
            key, direction = key[0]
        self._docs.sort(key=lambda d: str(d.get(key, "")), reverse=(direction < 0))
        return self

    def limit(self, n: int):
        self._docs = self._docs[:n]
        return self

    async def to_list(self, limit: int = 100):
        return [deepcopy(d) for d in self._docs[:limit]]


class _FakeInsertResult:
    def __init__(self, inserted_id: ObjectId):
        self.inserted_id = inserted_id


class _FakeCollection:
    def __init__(self):
        self.docs: List[Dict[str, Any]] = []

    @staticmethod
    def _matches(doc: Dict[str, Any], filt: Dict[str, Any]) -> bool:
        if not filt:
            return True
        for k, v in filt.items():
            if k == "$or":
                if not any(_FakeCollection._matches(doc, sub) for sub in v):
                    return False
            elif isinstance(v, dict):
                if "$in" in v:
                    if doc.get(k) not in v["$in"] and not (isinstance(doc.get(k), list) and any(x in v["$in"] for x in doc.get(k))):
                        return False
                elif "$regex" in v:
                    import re
                    pat = v["$regex"]
                    flags = re.IGNORECASE if "i" in v.get("$options", "") else 0
                    if not re.search(pat, str(doc.get(k, "")), flags):
                        return False
            elif doc.get(k) != v:
                return False
        return True

    async def find_one(self, filt: Dict[str, Any], projection: Dict[str, Any] | None = None, sort: List[Any] | None = None):
        matched = [d for d in self.docs if self._matches(d, filt)]
        if sort and matched:
            k, direction = sort[0]
            matched.sort(key=lambda d: str(d.get(k, "")), reverse=(direction < 0))
        return deepcopy(matched[0]) if matched else None

    def find(self, filt: Dict[str, Any] | None = None, projection: Dict[str, Any] | None = None):
        matched = [d for d in self.docs if self._matches(d, filt or {})]
        return _FakeCursor(matched)

    async def count_documents(self, filt: Dict[str, Any] | None = None):
        return sum(1 for d in self.docs if self._matches(d, filt or {}))

    async def insert_one(self, doc: Dict[str, Any]):
        new_doc = deepcopy(doc)
        if "_id" not in new_doc:
            new_doc["_id"] = ObjectId()
        self.docs.append(new_doc)
        return _FakeInsertResult(new_doc["_id"])

    async def update_one(self, filt: Dict[str, Any], update: Dict[str, Any], upsert: bool = False):
        target = None
        for d in self.docs:
            if self._matches(d, filt):
                target = d
                break
        if target is None and upsert:
            target = {"_id": ObjectId(), **{k: v for k, v in filt.items() if k != "$or"}}
            self.docs.append(target)
        if target is not None and "$set" in update:
            for k, v in update["$set"].items():
                if "." in k:
                    top, sub = k.split(".", 1)
                    target.setdefault(top, {})
                    if isinstance(target[top], dict):
                        target[top][sub] = deepcopy(v)
                else:
                    target[k] = deepcopy(v)


class _FakeDB:
    def __init__(self):
        self._cols: Dict[str, _FakeCollection] = {}

    def __getitem__(self, name: str) -> _FakeCollection:
        if name not in self._cols:
            self._cols[name] = _FakeCollection()
        return self._cols[name]


def _make_resume_pdf() -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=letter)
    lines = [
        "Unified Test Student",
        "student.u@example.test | +1-555-0177 | github.com/u-student",
        "SUMMARY",
        "Backend engineer building Python FastAPI APIs.",
        "SKILLS",
        "Python, FastAPI, Git, RAG",
        "PROJECTS",
        "Placement Tracker - Built FastAPI telemetry service.",
        "EDUCATION",
        "B.Tech Computer Science (2022 - 2026)",
    ]
    y = 740
    for line in lines:
        c.drawString(45, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


@pytest.fixture()
def unified_env(monkeypatch, tmp_path):
    fake_db = _FakeDB()
    for mod in (
        security_mod,
        dashboard_router_mod,
        company_router_mod,
        misc_router_mod,
        resume_router_mod,
        learning_router_mod,
        dashboard_service_mod,
        company_service_mod,
        rec_engine_mod,
        rem_service_mod,
        learning_service_mod,
        resume_service_mod,
        ats_service_mod,
        rimp_mod,
        ai_teacher_mod,
    ):
        if hasattr(mod, "get_database"):
            monkeypatch.setattr(mod, "get_database", lambda: fake_db)

    monkeypatch.setattr(config_mod.settings, "UPLOAD_DIR", str(tmp_path))

    async def _offline(*args, **kwargs):
        raise RuntimeError("Offline deterministic test")

    monkeypatch.setattr(dashboard_service_mod.ai_provider, "generate_json", _offline)
    monkeypatch.setattr(resume_service_mod.ai_provider, "generate_json", _offline)
    monkeypatch.setattr(rimp_mod.ai_provider, "generate", _offline)

    uid_new = ObjectId()
    uid_active = ObjectId()
    now = datetime.utcnow()

    fake_db["users"].docs.extend([
        {
            "_id": uid_new,
            "name": "Fresh Student",
            "email": "fresh@example.test",
            "role": "student",
            "isActive": True,
            "streak": 0,
            "career": {"targetRole": "Software Engineer", "targetCompanies": ["Google"]},
        },
        {
            "_id": uid_active,
            "name": "Active Student",
            "email": "active@example.test",
            "role": "student",
            "isActive": True,
            "streak": 5,
            "career": {"targetRole": "Generative AI Engineer", "targetCompanies": ["Google"]},
        },
    ])

    # Company profile for Google
    fake_db["companyprofiles"].docs.append({
        "_id": ObjectId(),
        "name": "Google",
        "tier": "Tier 1",
        "requiredSkills": ["Dynamic Programming", "Graphs", "System Design"],
        "focus": {"dsa": 9, "csCore": 8, "aptitude": 6, "systemDesign": 8},
    })

    # Active user progress: completed 'arrays', failed 'Dynamic Programming' in Mistake Book
    fake_db["learningprogresses"].docs.append({
        "_id": ObjectId(),
        "user": uid_active,
        "topicId": "arrays",
        "status": "completed",
        "score": 100,
        "updatedAt": now,
    })
    fake_db["mistakes"].docs.append({
        "_id": ObjectId(),
        "userId": str(uid_active),
        "domain": "Coding",
        "topic": "Dynamic Programming",
        "attemptCount": 2,
        "resolved": False,
        "question": "Climbing stairs transition",
        "createdAt": now,
    })
    fake_db["submissions"].docs.append({
        "_id": ObjectId(),
        "userId": str(uid_active),
        "status": "Wrong Answer",
        "createdAt": now,
    })
    fake_db["assessmentattempts"].docs.append({
        "_id": ObjectId(),
        "userId": str(uid_active),
        "status": "Evaluated",
        "score": 55,
        "overallScore": 55,
        "accuracy": 55,
        "weakTopics": ["Graphs"],
        "createdAt": now,
    })

    app = FastAPI()
    for mod in (dashboard_router_mod, learning_router_mod, resume_router_mod, company_router_mod, misc_router_mod):
        app.include_router(mod.router if hasattr(mod, "router") else mod.misc_router)

    return (
        TestClient(app),
        fake_db,
        create_access_token({"id": str(uid_new)}),
        create_access_token({"id": str(uid_active)}),
    )


def test_student_flow_dashboard_honesty_and_mistake_loop(unified_env):
    client, _, tok_new, tok_active = unified_env
    hdr_new = {"Authorization": f"Bearer {tok_new}"}
    hdr_act = {"Authorization": f"Bearer {tok_active}"}

    # 1. New student sees zero fabricated percentages & honest baseline_pending flags
    dash_new = client.get("/api/dashboard/global", headers=hdr_new)
    assert dash_new.status_code == 200
    d_new = dash_new.json()["data"]
    assert d_new["placementReadinessScore"] == 0
    assert d_new["readinessReport"]["hasActivity"] is False
    assert d_new["recentAchievements"] == []
    assert all(dim["metricType"] == "baseline_pending" for dim in d_new["readinessReport"]["dimensions"])

    # Fallback recommendation guides baseline diagnostic
    rec_new = client.get("/api/recommendations", headers=hdr_new).json()["data"]
    assert len(rec_new) >= 1
    assert any(r["route"] == "/assessment" for r in rec_new)

    # 2. Active student receives Mistake -> Dynamic Programming lesson link + excludes completed 'arrays'
    recs_act = client.get("/api/recommendations", headers=hdr_act).json()["data"]
    assert any("/learning/dynamic-programming" in r["route"] for r in recs_act)
    assert any(r["why"] and r["expectedOutcome"] and r["addresses"] for r in recs_act)
    assert not any(r["route"] == "/learning/arrays" for r in recs_act)

    # 3. Daily Triad provides Learn + Practise + Improve steps
    plan = client.get("/api/dashboard/daily-plan", headers=hdr_act).json()["data"]
    assert set(plan["dailyTriad"].keys()) == {"learn", "practise", "improve"}

    # 4. Active student dashboard reflects real streak & measured dimensions
    d_act = client.get("/api/dashboard/global", headers=hdr_act).json()["data"]
    assert d_act["profile"]["streak"] == 5
    assert d_act["learningStats"]["completedTopics"] == 1
    assert len(d_act["recentAchievements"]) >= 1


def test_resume_and_company_unified_flows_and_security(unified_env):
    client, _, tok_new, tok_active = unified_env
    hdr_act = {"Authorization": f"Bearer {tok_active}"}
    hdr_new = {"Authorization": f"Bearer {tok_new}"}

    # 1. Company preparation maps Google skills to Learning Hub lessons
    comp_res = client.get("/api/company/Google", headers=hdr_act)
    assert comp_res.status_code == 200
    lessons = comp_res.json()["data"]["recommendedLessons"]
    assert len(lessons) >= 2
    assert any(l["topicId"] == "dynamic-programming" for l in lessons)

    # 2. Resume upload extracts inferredSkills ('Embeddings' implied by 'RAG') -> context=resume recommends lesson
    up = client.post(
        "/api/resume/upload",
        headers=hdr_act,
        files={"file": ("u.pdf", _make_resume_pdf(), "application/pdf")},
    )
    assert up.status_code == 200
    recs_res = client.get("/api/recommendations?context=resume", headers=hdr_act).json()["data"]
    assert any(r["sourceModule"] == "resume" for r in recs_res)

    # Apply improvement -> v1 stays original
    ap = client.post(
        "/api/resume/improve/apply",
        headers=hdr_act,
        json={"approvedSuggestions": [{"section": "summary", "action": "accepted", "finalText": "Updated RAG & FastAPI Summary."}]},
    )
    assert ap.status_code == 200
    vers = client.get("/api/resume/versions", headers=hdr_act).json()["data"]
    assert len(vers) == 2 and any(v["isOriginal"] for v in vers)

    # 3. Security: unauthenticated & non-admin checks
    assert client.get("/api/recommendations").status_code == 401
    assert client.get("/api/dashboard/global").status_code == 401
    assert client.get("/api/admin/health", headers=hdr_new).status_code in (401, 403)
    # Cross-user version isolation
    v1_id = next(v["_id"] for v in vers if v["isOriginal"])
    assert client.post(f"/api/resume/versions/{v1_id}/restore", headers=hdr_new).status_code == 400
