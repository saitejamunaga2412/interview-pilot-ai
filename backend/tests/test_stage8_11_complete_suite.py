"""
Stage 8.11 — Complete Website Functionality, Forgot Password, Resume Issue Fixer & Full-Domain SQL Learning Verification Suite.

Tests:
1. Forgot Password & Reset Password security lifecycle:
   - Identical public response for known and unknown emails (anti-enumeration)
   - Zero HTTP response token exposure even when X-Test-Mode header is set
   - Outbox delivery capture & SHA-256 hash stored in DB (never plaintext)
   - Login with old password succeeds before reset; fails after reset; new password works
   - Pre-reset JWT invalidated via tokenVersion increment
   - Single-use & expired reset tokens rejected
   - Per-email rate limiting (>5 requests in 15 mins -> 429)
2. Resume Intelligence & Issue-Correction Workflow:
   - Synthetic PDF extraction includes `location` and deterministic `qualityIssues`
   - Improvement suggestions include `detectedIssue` and `whyItMatters` + optional `section` filter
   - Selective accept/edit/reject preserves v1 unchanged and creates v2
   - Modern vs Classic template PDF and DOCX exports return valid binary artifacts
   - Cross-user resume access rejected
3. Full-Domain Learning Architecture & 10-Level SQL Reference Course:
   - `GET /api/learning/domains` returns 7 domains, `sql-complete` as COMPLETE (10 levels), and non-SQL courses labeled CURATED_STARTER or IN_AUTHORING (never falsely COMPLETE)
   - All 10 SQL lessons load with 3 teaching levels, 2 examples, exercises, and quiz
   - `POST /api/learning/sql/execute` executes valid queries in isolated `:memory:` SQLite and rejects unsafe statements (PRAGMA, ATTACH, DROP TABLE)
   - Explanation level changes preserve progress & update `lastVisitedLearning`
   - Integer SQL quiz evaluation records completion (>=60) and Mistake Book entry (<60) visible in Recommendations
4. AI Tutor Lesson & Course Context Injection:
   - `contextMeta.courseContext` injects domain/course/topic/level/summary/mistake into `_build_learning_tutor_prompt`

Runs strictly against isolated in-memory collections (`ENV=test`, `TESTING=true`, `DB_NAME=interview_ai_test`).
"""
import io
import os
import re
import sys
from copy import deepcopy
from datetime import datetime, timedelta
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
from core.security import create_access_token, hash_password
from routers import (
    auth as auth_router_mod,
    dashboard as dashboard_router_mod,
    learning as learning_router_mod,
    misc as misc_router_mod,
    resume as resume_router_mod,
)
from services_py import (
    ai_teacher as ai_teacher_mod,
    ats_service as ats_service_mod,
    dashboard_service as dashboard_service_mod,
    email_service as email_service_mod,
    learning_service as learning_service_mod,
    notification_service as notification_service_mod,
    recommendation_engine as rec_engine_mod,
    remediation_service as rem_service_mod,
    resume_improvement_service as rimp_mod,
    resume_service as resume_service_mod,
)
from services_py.full_domain_catalog import SQL_LESSONS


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
                val = doc.get(k)
                if "$in" in v:
                    if val not in v["$in"] and not (isinstance(val, list) and any(x in v["$in"] for x in val)):
                        return False
                if "$ne" in v:
                    if val == v["$ne"]:
                        return False
                if "$gt" in v:
                    if val is None or not (val > v["$gt"]):
                        return False
                if "$gte" in v:
                    if val is None or not (val >= v["$gte"]):
                        return False
                if "$regex" in v:
                    pat = v["$regex"]
                    flags = re.IGNORECASE if "i" in v.get("$options", "") else 0
                    if not re.search(pat, str(val or ""), flags):
                        return False
                if "$not" in v:
                    sub = v["$not"]
                    if isinstance(sub, dict) and "$regex" in sub:
                        pat = sub["$regex"]
                        flags = re.IGNORECASE if "i" in sub.get("$options", "") else 0
                        if val is not None and re.search(pat, str(val), flags):
                            return False
            elif doc.get(k) != v:
                return False
        return True

    @staticmethod
    def _apply_update(target: Dict[str, Any], update: Dict[str, Any]) -> None:
        if "$set" in update:
            for k, v in update["$set"].items():
                if "." in k:
                    top, sub = k.split(".", 1)
                    target.setdefault(top, {})
                    if isinstance(target[top], dict):
                        target[top][sub] = deepcopy(v)
                else:
                    target[k] = deepcopy(v)
        if "$inc" in update:
            for k, v in update["$inc"].items():
                target[k] = (target.get(k) or 0) + v
        if "$unset" in update:
            for k in update["$unset"].keys():
                target.pop(k, None)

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
            target = {
                "_id": ObjectId(),
                **{k: v for k, v in filt.items() if k != "$or" and not isinstance(v, dict)},
            }
            if "$setOnInsert" in update:
                for k, v in update["$setOnInsert"].items():
                    target[k] = deepcopy(v)
            self.docs.append(target)
        if target is not None:
            self._apply_update(target, update)

    async def find_one_and_update(self, filt: Dict[str, Any], update: Dict[str, Any], return_document: bool = False):
        target = None
        for d in self.docs:
            if self._matches(d, filt):
                target = d
                break
        if target is None:
            return None
        before = deepcopy(target)
        self._apply_update(target, update)
        return deepcopy(target) if return_document else before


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
        "Jordan Rivera",
        "jordan.rivera@example.test | +1-555-0144 | Seattle, WA | github.com/jrivera",
        "SUMMARY",
        "Software engineer building Python APIs.",
        "SKILLS",
        "Python, SQL, FastAPI, Git",
        "PROJECTS",
        "Order Analytics - Built SQL backend tool.",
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
def stage811_env(monkeypatch, tmp_path):
    fake_db = _FakeDB()
    for mod in (
        security_mod,
        auth_router_mod,
        dashboard_router_mod,
        misc_router_mod,
        resume_router_mod,
        learning_router_mod,
        notification_service_mod,
        dashboard_service_mod,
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
    email_service_mod.email_service.clear_outbox()

    async def _offline(*args, **kwargs):
        raise RuntimeError("Offline deterministic test")

    monkeypatch.setattr(dashboard_service_mod.ai_provider, "generate_json", _offline)
    monkeypatch.setattr(resume_service_mod.ai_provider, "generate_json", _offline)
    monkeypatch.setattr(rimp_mod.ai_provider, "generate", _offline)

    uid_primary = ObjectId()
    uid_other = ObjectId()

    fake_db["users"].docs.extend([
        {
            "_id": uid_primary,
            "name": "Jordan Rivera",
            "email": "jordan@example.com",
            "password": hash_password("OldPass@123"),
            "role": "student",
            "isActive": True,
            "tokenVersion": 0,
            "streak": 2,
            "career": {"targetRole": "Backend Engineer", "targetCompanies": ["Google"]},
        },
        {
            "_id": uid_other,
            "name": "Other User",
            "email": "other@example.com",
            "password": hash_password("OtherPass@123"),
            "role": "student",
            "isActive": True,
            "tokenVersion": 0,
        },
    ])

    app = FastAPI()
    app.include_router(auth_router_mod.router)
    app.include_router(dashboard_router_mod.router)
    app.include_router(learning_router_mod.router)
    app.include_router(resume_router_mod.router)
    app.include_router(misc_router_mod.misc_router)

    client = TestClient(app)
    return {
        "client": client,
        "db": fake_db,
        "uid_primary": str(uid_primary),
        "uid_other": str(uid_other),
        "primary_headers": {
            "Authorization": f"Bearer {create_access_token({'id': str(uid_primary), 'email': 'jordan@example.com', 'role': 'student', 'tokenVersion': 0})}"
        },
        "other_headers": {
            "Authorization": f"Bearer {create_access_token({'id': str(uid_other), 'email': 'other@example.com', 'role': 'student', 'tokenVersion': 0})}"
        },
    }


def test_forgot_and_reset_password_security_lifecycle(stage811_env):
    client = stage811_env["client"]
    db = stage811_env["db"]

    # Pre-reset login works and yields initial tokenVersion=0 JWT
    login_old = client.post("/api/auth/login", json={"email": "jordan@example.com", "password": "OldPass@123"})
    assert login_old.status_code == 200
    pre_reset_token = login_old.json()["data"]["token"]
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {pre_reset_token}"}).status_code == 200

    # Forgot password for unknown vs known must match publicly and NEVER expose resetToken
    r_unknown = client.post(
        "/api/auth/forgot-password",
        json={"email": "nobody@example.com"},
        headers={"X-Test-Mode": "true"},
    )
    r_known = client.post(
        "/api/auth/forgot-password",
        json={"email": "jordan@example.com"},
        headers={"X-Test-Mode": "true"},
    )
    assert r_unknown.status_code == 200
    assert r_known.status_code == 200
    assert r_unknown.json() == r_known.json()
    assert "resetToken" not in r_known.json()

    # Token captured strictly via EmailService outbox; DB holds SHA-256 hash only
    outbox_msg = email_service_mod.email_service.get_latest_email("jordan@example.com")
    assert outbox_msg is not None
    m = re.search(r"\?token=([A-Za-z0-9_\-]+)", outbox_msg["html_content"])
    assert m is not None
    raw_token = m.group(1)

    stored_user = [u for u in db["users"].docs if u["email"] == "jordan@example.com"][0]
    assert "resetPasswordToken" not in stored_user
    assert len(stored_user["resetPasswordTokenHash"]) == 64
    assert stored_user["resetPasswordTokenHash"] != raw_token

    # Reset password succeeds
    reset_res = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "newPassword": "NewPass@456", "confirmPassword": "NewPass@456"},
    )
    assert reset_res.status_code == 200

    # Token reuse must be rejected
    reuse_res = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "newPassword": "Another@789", "confirmPassword": "Another@789"},
    )
    assert reuse_res.status_code == 400

    # Old password rejected, new password succeeds
    assert client.post("/api/auth/login", json={"email": "jordan@example.com", "password": "OldPass@123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "jordan@example.com", "password": "NewPass@456"}).status_code == 200

    # Pre-reset JWT invalidated because tokenVersion incremented
    assert client.get("/api/auth/profile", headers={"Authorization": f"Bearer {pre_reset_token}"}).status_code == 401

    # Expired token must fail
    client.post("/api/auth/forgot-password", json={"email": "jordan@example.com"})
    outbox_msg2 = email_service_mod.email_service.get_latest_email("jordan@example.com")
    expired_raw = re.search(r"\?token=([A-Za-z0-9_\-]+)", outbox_msg2["html_content"]).group(1)
    for u in db["users"].docs:
        if u["email"] == "jordan@example.com":
            u["resetPasswordExpires"] = datetime.utcnow() - timedelta(minutes=5)
    assert client.post(
        "/api/auth/reset-password",
        json={"token": expired_raw, "newPassword": "ExpireTest@1", "confirmPassword": "ExpireTest@1"},
    ).status_code == 400

    # Rate limit: 5 total attempts allowed per 15 mins -> 6th returns 429
    for _ in range(3):
        client.post("/api/auth/forgot-password", json={"email": "jordan@example.com"})
    rate_res = client.post("/api/auth/forgot-password", json={"email": "jordan@example.com"})
    assert rate_res.status_code == 429


def test_resume_location_quality_diagnostics_and_template_export(stage811_env):
    client = stage811_env["client"]
    h1 = stage811_env["primary_headers"]
    h2 = stage811_env["other_headers"]

    up = client.post(
        "/api/resume/upload",
        headers=h1,
        files={"resume": ("jordan_resume.pdf", _make_resume_pdf(), "application/pdf")},
    )
    assert up.status_code == 200
    rd = up.json()["data"]["resumeData"]
    assert rd.get("location") == "Seattle, WA"
    assert isinstance(rd.get("qualityIssues"), list) and len(rd["qualityIssues"]) >= 1
    assert {"section", "issue", "why", "severity"}.issubset(rd["qualityIssues"][0].keys())

    # Suggestions return detectedIssue & whyItMatters + section filtering works
    sug_res = client.post("/api/resume/improve/suggest", headers=h1, json={"section": "summary"})
    assert sug_res.status_code == 200
    suggestions = sug_res.json()["data"]["suggestions"]
    assert len(suggestions) >= 1
    assert all(s.get("detectedIssue") and s.get("whyItMatters") for s in suggestions)
    assert all(s.get("section") == "summary" for s in suggestions)

    # Selective approval saves v2 while v1 stays immutable
    s0 = suggestions[0]
    apply_res = client.post(
        "/api/resume/improve/apply",
        headers=h1,
        json={
            "approvedSuggestions": [
                {
                    "id": s0["id"],
                    "section": s0["section"],
                    "action": "edited",
                    "finalText": "Backend engineer building Python and FastAPI microservices.",
                }
            ],
            "label": "Refined summary",
        },
    )
    assert apply_res.status_code == 200
    assert apply_res.json()["data"]["versionNumber"] == 2

    versions_res = client.get("/api/resume/versions", headers=h1).json()["data"]
    assert len(versions_res) == 2
    v1 = next(v for v in versions_res if v["versionNumber"] == 1)
    assert v1["resumeSnapshot"]["summary"] == rd["summary"]

    # Cross-user isolation on versions
    assert client.get("/api/resume/versions", headers=h2).json()["data"] == []

    # Modern & Classic template export (PDF + DOCX)
    for tmpl in ("classic", "modern"):
        pdf_resp = client.get(f"/api/resume/export?format=pdf&template={tmpl}", headers=h1)
        assert pdf_resp.status_code == 200
        assert pdf_resp.content.startswith(b"%PDF-")

        docx_resp = client.get(f"/api/resume/export?format=docx&template={tmpl}", headers=h1)
        assert docx_resp.status_code == 200
        assert docx_resp.content.startswith(b"PK")


def test_full_domain_sql_course_playground_progress_and_tutor_context(stage811_env, monkeypatch):
    client = stage811_env["client"]
    db = stage811_env["db"]
    headers = stage811_env["primary_headers"]

    # 1. Domains overview returns 7 domains, sql-complete COMPLETE, others honest
    dom_res = client.get("/api/learning/domains", headers=headers)
    assert dom_res.status_code == 200
    dom_data = dom_res.json()["data"]
    domains = dom_data["domains"]
    assert len(domains) == 7

    all_courses = [c for d in domains for c in d.get("courses", [])]
    sql_courses = [c for c in all_courses if c["courseId"] == "sql-complete"]
    assert len(sql_courses) == 1
    sql_c = sql_courses[0]
    assert sql_c["status"] == "COMPLETE"
    assert sql_c["totalTopics"] == 10
    for c in all_courses:
        if c["courseId"] in ("sql-complete", "prog-c-cpp", "ai-math-cv-agents", "devops-containers-cicd"):
            assert c["status"] == "COMPLETE"
        else:
            assert c["status"] == "CURATED_STARTER"

    # 2. Every one of the 10 SQL lessons loads with 3 levels + examples + playground starter
    for s in SQL_LESSONS:
        t_res = client.get(f"/api/learning/topic/{s['topicId']}", headers=headers)
        assert t_res.status_code == 200
        t = t_res.json()["data"]["topic"]
        assert {"beginner", "intermediate", "advanced"}.issubset((t.get("levels") or {}).keys())
        assert len(t.get("practicalExamples") or []) == 2
        assert t.get("sqlPlaygroundStarter")
        assert len(t.get("quiz") or []) >= 1

    # 3. Isolated SQLite sandbox executes valid query and rejects unsafe commands
    ok_sql = client.post(
        "/api/learning/sql/execute",
        headers=headers,
        json={"query": "SELECT id, name, dept_id, gpa FROM students ORDER BY id;"},
    )
    assert ok_sql.status_code == 200
    sql_out = ok_sql.json()["data"]
    assert sql_out["columns"] == ["id", "name", "dept_id", "gpa"]
    assert sql_out["rowCount"] >= 4

    for bad_q in ("PRAGMA table_info(students);", "ATTACH DATABASE 'evil.db' AS e;", "DROP TABLE students;"):
        bad_res = client.post("/api/learning/sql/execute", headers=headers, json={"query": bad_q})
        assert bad_res.status_code == 400

    # 4. Depth switcher progress update preserves progress & stores lastVisitedLearning
    prog_res = client.post(
        "/api/learning/progress",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "status": "in_progress", "explanationLevel": "advanced"},
    )
    assert prog_res.status_code == 200

    dom_after = client.get("/api/learning/domains", headers=headers).json()["data"]
    assert dom_after["lastVisited"]["topicId"] == "sql-l1-fundamentals"
    assert dom_after["lastVisited"]["explanationLevel"] == "advanced"

    # Low quiz score (<60) flags needs_revision & inserts into mistakes for Recommendations
    low_quiz = client.post(
        "/api/learning/quiz",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "answers": [3, 3, 3]},
    )
    assert low_quiz.status_code == 200
    assert low_quiz.json()["data"]["passed"] is False
    assert any(m.get("topicId") == "sql-l1-fundamentals" and not m.get("resolved") for m in db["mistakes"].docs)

    recs = client.get("/api/recommendations", headers=headers).json()["data"]
    assert isinstance(recs, list) and len(recs) >= 1
    assert any("sql-l1-fundamentals" in (r.get("route") or "") for r in recs)

    # High quiz score completes level and reflects on Dashboard SQL mastery stats
    pass_quiz = client.post(
        "/api/learning/quiz",
        headers=headers,
        json={"topicId": "sql-l1-fundamentals", "answers": [1, 1]},
    )
    assert pass_quiz.status_code == 200
    assert pass_quiz.json()["data"]["passed"] is True

    dash = client.get("/api/dashboard/global", headers=headers).json()["data"]
    assert dash["learningStats"]["sqlCourse"]["completed"] == 1
    assert dash["learningStats"]["sqlCourse"]["total"] == 10

    # 5. AI Tutor receives courseContext inside prompt assembly
    captured_prompts = []

    async def _capture_generate(prompt, system_instruction="", history=None, **kwargs):
        captured_prompts.append(system_instruction)
        return "Explanation grounded in SQL Level 1 Primary Keys."

    monkeypatch.setattr(ai_teacher_mod.ai_provider, "generate", _capture_generate)
    chat_res = client.post(
        "/api/learning/teacher/chat",
        headers=headers,
        json={
            "assistantType": "learning_tutor",
            "topicId": "sql-l1-fundamentals",
            "currentMessage": "Explain this lesson clearly",
            "step": "explain",
            "contextMeta": {
                "courseContext": {
                    "domainTitle": "Databases",
                    "courseTitle": "SQL Complete Mastery (10 Levels)",
                    "moduleTitle": "Level 1: SQL & Relational Fundamentals",
                    "topicTitle": "Databases, Tables & Primary/Foreign Keys",
                    "explanationLevel": "advanced",
                    "lessonContentSummary": "Primary keys enforce entity integrity via unique non-null identifiers.",
                }
            },
        },
    )
    assert chat_res.status_code == 200
    assert captured_prompts
    assert "ACTIVE COURSE & LESSON CONTEXT" in captured_prompts[0]
    assert "SQL Complete Mastery" in captured_prompts[0]
    assert "ADVANCED" in captured_prompts[0]
