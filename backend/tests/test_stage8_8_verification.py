"""
Stage 8.8 — Master Upgrade Stabilization & Verification Suite.

Verifies real FastAPI router endpoints, JWT auth, cross-user isolation, file security,
extraction edge cases, complete 10-step resume improvement lifecycle, chatbot 7-type
quality & grounding, and Learning Hub HTTP contracts against isolated in-memory storage
(ENV=test, TESTING=true, DB_NAME=interview_ai_test).
"""
import io
import os
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List

import pytest
from bson import ObjectId
from docx import Document as DocxDocument
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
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
from routers import resume as resume_router_mod
from routers import learning as learning_router_mod
from services_py import (
    ai_teacher as ai_teacher_mod,
    ats_service as ats_service_mod,
    learning_service as learning_service_mod,
    resume_improvement_service as rimp_mod,
    resume_service as resume_service_mod,
)
from core.security import create_access_token
from services_py.resume_extractor import (
    FIELD_STATUS_FOUND,
    FIELD_STATUS_NOT_FOUND,
    FIELD_STATUS_PARTIAL,
    extract_document_text,
    extract_structured_resume,
)


# ---------------------------------------------------------------------------
# Isolated In-Memory MongoDB Fake (never touches interview_ai)
# ---------------------------------------------------------------------------
class _FakeCursor:
    def __init__(self, docs: List[Dict[str, Any]]):
        self._docs = list(docs)

    def sort(self, key: str, direction: int):
        self._docs.sort(key=lambda d: d.get(key, 0), reverse=(direction < 0))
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
            elif doc.get(k) != v:
                return False
        return True

    async def find_one(self, filt: Dict[str, Any], projection: Dict[str, Any] | None = None, sort: List[Any] | None = None):
        matched = [d for d in self.docs if self._matches(d, filt)]
        if sort and matched:
            key, direction = sort[0]
            matched.sort(key=lambda d: d.get(key, 0), reverse=(direction < 0))
        return deepcopy(matched[0]) if matched else None

    def find(self, filt: Dict[str, Any] | None = None):
        matched = [d for d in self.docs if self._matches(d, filt or {})]
        return _FakeCursor(matched)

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


# ---------------------------------------------------------------------------
# Synthetic PDF / DOCX Fixtures
# ---------------------------------------------------------------------------
def _pdf_from_lines(lines: List[str], two_col_right: List[str] | None = None) -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=letter)
    y = 750
    for line in lines:
        c.drawString(45, y, line)
        y -= 18
    if two_col_right:
        y = 750
        for rline in two_col_right:
            c.drawString(330, y, rline)
            y -= 18
    c.save()
    return buf.getvalue()


def _scanned_pdf() -> bytes:
    img_buf = io.BytesIO()
    Image.new("RGB", (200, 80), color="white").save(img_buf, format="PNG")
    img_buf.seek(0)
    out = io.BytesIO()
    c = rl_canvas.Canvas(out, pagesize=letter)
    c.drawImage(ImageReader(img_buf), 50, 600, width=200, height=80)
    c.save()
    return out.getvalue()


def _rich_synthetic_pdf() -> bytes:
    return _pdf_from_lines([
        "Aria Synth & Test",
        "aria.synth@example.test | +1-555-0142 | github.com/aria-synth | linkedin.com/in/aria-synth",
        "SUMMARY",
        "Full-stack AI & ML engineer working with Python, FastAPI, React, and C++ <templates>.",
        "SKILLS",
        "Python, TypeScript, React, FastAPI, MongoDB, PostgreSQL, Docker, Generative AI, RAG",
        "WORK EXPERIENCE",
        "Software Engineer | SynthCorp | Jan 2025 - Present",
        "- Engineered FastAPI microservices and RAG indexing pipelines.",
        "INTERNSHIPS",
        "Backend Engineering Intern | CloudLab | Jun 2024 - Aug 2024",
        "- Built PostgreSQL query optimization scripts.",
        "PROJECTS",
        "AI & ML Study Copilot",
        "- Built RAG retrieval with Gemini API and FastAPI.",
        "EDUCATION",
        "B.Tech in Computer Science, Synthetic Institute of Technology (2021 - 2025)",
        "CERTIFICATIONS",
        "AWS Certified Cloud Practitioner",
    ])


def _partial_synthetic_pdf() -> bytes:
    return _pdf_from_lines([
        "Partial Synth",
        "partial@example.test",
        "SKILLS",
        "Python, Git",
    ])


def _docx_bytes() -> bytes:
    doc = DocxDocument()
    doc.add_heading("Docx Synth Candidate", level=1)
    doc.add_paragraph("docx@example.test | +1-555-0188 | github.com/docx-synth")
    doc.add_heading("Summary", level=2)
    doc.add_paragraph("Backend & AI Developer focused on Python, FastAPI, and RAG.")
    doc.add_heading("Skills", level=2)
    t = doc.add_table(rows=1, cols=2)
    t.cell(0, 0).text = "Python, FastAPI, PostgreSQL"
    t.cell(0, 1).text = "React, TypeScript, Docker"
    doc.add_heading("Projects", level=2)
    doc.add_paragraph("Docx Copilot - Built automated document parser.")
    doc.add_heading("Education", level=2)
    doc.add_paragraph("B.Tech Information Technology (2022 - 2026)")
    b = io.BytesIO()
    doc.save(b)
    return b.getvalue()


@pytest.fixture()
def isolated_client(monkeypatch, tmp_path):
    fake_db = _FakeDB()
    for mod in (
        security_mod,
        resume_router_mod,
        resume_service_mod,
        ats_service_mod,
        rimp_mod,
        learning_service_mod,
        ai_teacher_mod,
    ):
        monkeypatch.setattr(mod, "get_database", lambda: fake_db)

    # Isolate upload directory
    monkeypatch.setattr(config_mod.settings, "UPLOAD_DIR", str(tmp_path))

    # Disable outbound LLM network calls in deterministic test client
    async def _offline(*args, **kwargs):
        raise RuntimeError("Offline deterministic test")

    monkeypatch.setattr(resume_service_mod.ai_provider, "generate_json", _offline)
    monkeypatch.setattr(rimp_mod.ai_provider, "generate", _offline)
    monkeypatch.setattr(ai_teacher_mod.ai_provider, "generate", _offline)

    # Seed User A and User B
    uid_a = ObjectId()
    uid_b = ObjectId()
    fake_db["users"].docs.extend([
        {
            "_id": uid_a,
            "name": "User A",
            "email": "usera@example.test",
            "isActive": True,
            "career": {"targetRole": "Backend Developer", "skills": [{"name": "Docker"}], "certifications": ["MongoDB Associate"]},
        },
        {
            "_id": uid_b,
            "name": "User B",
            "email": "userb@example.test",
            "isActive": True,
            "career": {"targetRole": "Frontend Developer"},
        },
    ])
    fake_db["projects"].docs.append({
        "_id": ObjectId(),
        "userId": str(uid_a),
        "title": "Telemetry Tracker",
        "description": "Implemented request latency metrics and alerting.",
        "techStack": ["Python", "FastAPI"],
    })
    fake_db["learningprogresses"].docs.append({
        "_id": ObjectId(),
        "user": uid_a,
        "topicId": "arrays",
        "status": "completed",
    })

    tok_a = create_access_token({"id": str(uid_a)})
    tok_b = create_access_token({"id": str(uid_b)})

    app = FastAPI()
    app.include_router(resume_router_mod.router)
    app.include_router(learning_router_mod.router)

    return TestClient(app), fake_db, tmp_path, tok_a, tok_b, str(uid_a), str(uid_b)


# ---------------------------------------------------------------------------
# TASK 1 & TASK 3: Security Audit + Full 10-Step Updater Lifecycle via HTTP
# ---------------------------------------------------------------------------
def test_task1_resume_security_and_cross_user_isolation(isolated_client):
    client, fake_db, tmp_path, tok_a, tok_b, uid_a, uid_b = isolated_client

    # 1. All resume verification, improvement, version, export routes require auth -> 401
    unauth_checks = [
        ("PUT", "/api/resume/verify", {"name": "X"}),
        ("POST", "/api/resume/improve/suggest", {}),
        ("POST", "/api/resume/improve/apply", {"approvedSuggestions": []}),
        ("GET", "/api/resume/versions", None),
        ("POST", f"/api/resume/versions/{ObjectId()}/restore", None),
        ("GET", "/api/resume/export?format=pdf", None),
    ]
    for method, url, json_body in unauth_checks:
        res = client.request(method, url, json=json_body)
        assert res.status_code == 401, f"Expected 401 on {method} {url}, got {res.status_code}"

    # 2. User A uploads valid PDF and runs an improvement to create v1 & v2
    hdr_a = {"Authorization": f"Bearer {tok_a}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    up_res = client.post(
        "/api/resume/upload",
        headers=hdr_a,
        files={"file": ("aria.pdf", _rich_synthetic_pdf(), "application/pdf")},
    )
    assert up_res.status_code == 200
    apply_res = client.post(
        "/api/resume/improve/apply",
        headers=hdr_a,
        json={
            "approvedSuggestions": [
                {"id": "s1", "section": "summary", "fieldLabel": "Summary", "action": "accepted", "finalText": "Backend & AI & ML engineer building C++ <templates> pipelines."}
            ],
            "label": "v2 Test",
        },
    )
    assert apply_res.status_code == 200

    vers_a = client.get("/api/resume/versions", headers=hdr_a).json()["data"]
    assert len(vers_a) == 2
    v1_a_id = next(v["_id"] for v in vers_a if v["isOriginal"])

    # 3. Cross-user isolation checks (User B cannot list, restore, or export User A versions)
    vers_b = client.get("/api/resume/versions", headers=hdr_b).json()["data"]
    assert vers_b == []

    restore_cross = client.post(f"/api/resume/versions/{v1_a_id}/restore", headers=hdr_b)
    assert restore_cross.status_code == 400

    export_cross = client.get(f"/api/resume/export?format=pdf&versionId={v1_a_id}", headers=hdr_b)
    assert export_cross.status_code == 400

    # 4. Payload & file security validation
    bad_section = client.post(
        "/api/resume/improve/apply",
        headers=hdr_a,
        json={"approvedSuggestions": [{"section": "users", "action": "accepted", "finalText": "hack"}]},
    )
    assert bad_section.status_code == 400

    # Rejected-only suggestions cannot create a version
    only_rejected = client.post(
        "/api/resume/improve/apply",
        headers=hdr_a,
        json={"approvedSuggestions": [{"section": "summary", "action": "rejected", "finalText": "No"}]},
    )
    assert only_rejected.status_code == 400

    # Disguised DOCX as .pdf and disallowed extension rejected
    fake_pdf = client.post("/api/resume/upload", headers=hdr_a, files={"file": ("evil.pdf", _docx_bytes(), "application/pdf")})
    assert fake_pdf.status_code == 400
    bad_ext = client.post("/api/resume/upload", headers=hdr_a, files={"file": ("note.txt", b"hello", "text/plain")})
    assert bad_ext.status_code == 400


def test_task2_and_task3_extraction_and_10_step_updater_workflow(isolated_client):
    client, fake_db, tmp_path, tok_a, _, uid_a, _ = isolated_client
    hdr_a = {"Authorization": f"Bearer {tok_a}"}

    # Task 2a: Unreadable & Scanned PDFs must reject cleanly AND remove orphan files
    res_scan = client.post("/api/resume/upload", headers=hdr_a, files={"file": ("scan.pdf", _scanned_pdf(), "application/pdf")})
    assert res_scan.status_code == 400
    assert "scanned" in res_scan.json()["detail"]["message"].lower()

    res_corrupt = client.post("/api/resume/upload", headers=hdr_a, files={"file": ("bad.pdf", b"%PDF-1.4\ncorrupt", "application/pdf")})
    assert res_corrupt.status_code == 400

    resumes_dir = tmp_path / "resumes"
    assert len(list(resumes_dir.glob("*"))) == 0  # Orphaned failed uploads unlinked

    # Task 2b: Partial resume shows PARTIALLY_FOUND / NOT_FOUND_IN_DOCUMENT accurately
    partial_doc = extract_structured_resume(extract_document_text(_partial_synthetic_pdf(), "partial.pdf"))
    assert partial_doc["fieldStatuses"]["personalDetails"] == FIELD_STATUS_PARTIAL
    assert partial_doc["fieldStatuses"]["skills"] == FIELD_STATUS_PARTIAL
    assert partial_doc["fieldStatuses"]["workExperience"] == FIELD_STATUS_NOT_FOUND
    assert partial_doc["fieldStatuses"]["certifications"] == FIELD_STATUS_NOT_FOUND

    # Task 2c: Two-column extraction does not drop right column
    two_col_bytes = _pdf_from_lines(
        ["Left Candidate", "left@example.test", "SKILLS", "Python, FastAPI", "React, TypeScript", "EDUCATION", "B.Tech CS"],
        ["EXPERIENCE", "Backend Intern | LabX", "- Built REST APIs", "PROJECTS", "Col2 Project", "- Implemented RAG search", "AWS Cloud"],
    )
    doc_2c = extract_document_text(two_col_bytes, "twocol.pdf")
    assert doc_2c["isMultiColumn"] is True
    assert "Col2 Project" in doc_2c["text"]
    assert "Python" in doc_2c["text"]

    # Task 2d: DOCX upload & extraction via HTTP
    res_docx = client.post(
        "/api/resume/upload",
        headers=hdr_a,
        files={"file": ("synth.docx", _docx_bytes(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert res_docx.status_code == 200
    assert "PostgreSQL" in res_docx.json()["data"]["resumeData"]["skills"]

    # Task 3: Full 10-step updater workflow starting from rich PDF with '&' and '<>' XML chars
    r1 = client.post("/api/resume/upload", headers=hdr_a, files={"file": ("aria.pdf", _rich_synthetic_pdf(), "application/pdf")})
    assert r1.status_code == 200
    rd1 = r1.json()["data"]["resumeData"]
    assert rd1["fieldStatuses"]["education"] == FIELD_STATUS_FOUND
    assert rd1["fieldStatuses"]["projects"] == FIELD_STATUS_FOUND
    assert rd1["fieldStatuses"]["certifications"] == FIELD_STATUS_FOUND
    assert rd1["fieldStatuses"]["workExperience"] == FIELD_STATUS_FOUND
    assert rd1["fieldStatuses"]["internships"] == FIELD_STATUS_FOUND

    # Step 3: Verify & edit extracted fields
    v_res = client.put(
        "/api/resume/verify",
        headers=hdr_a,
        json={"summary": rd1["summary"], "skills": rd1["skills"], "extraEvilKey": "ignored"},
    )
    assert v_res.status_code == 200
    assert "extraEvilKey" not in v_res.json()["data"]["resumeData"]

    # Step 4: Generate suggestions
    sug_res = client.post("/api/resume/improve/suggest", headers=hdr_a, json={"targetRole": "Backend Developer"})
    assert sug_res.status_code == 200
    suggestions = sug_res.json()["data"]["suggestions"]
    assert len(suggestions) >= 2

    # Step 5-8: Edit summary (keeping '&' & '<>' to test PDF XML safety), Reject certs, Accept skills
    apply_res = client.post(
        "/api/resume/improve/apply",
        headers=hdr_a,
        json={
            "label": "Verified v2",
            "approvedSuggestions": [
                {"id": "sug_summary", "section": "summary", "fieldLabel": "Summary", "action": "edited", "finalText": "Edited AI & ML Summary with C++ <vector> experience."},
                {"id": "sug_skills", "section": "skills", "fieldLabel": "Skills", "action": "accepted", "finalText": ", ".join(rd1["skills"] + ["Docker"])},
                {"id": "sug_certs", "section": "certifications", "fieldLabel": "Certifications", "action": "rejected", "finalText": "FAKE CERT DO NOT APPLY"},
            ],
        },
    )
    assert apply_res.status_code == 200
    versions = client.get("/api/resume/versions", headers=hdr_a).json()["data"]
    orig = next(v for v in versions if v["isOriginal"])
    v2 = next(v for v in versions if not v["isOriginal"])
    assert "Edited AI & ML Summary" not in orig["resumeSnapshot"]["summary"]
    assert "FAKE CERT DO NOT APPLY" not in str(v2["resumeSnapshot"]["certifications"])
    assert "Docker" in v2["resumeSnapshot"]["skills"]

    # Step 10: Export PDF (with '&' / '<>' chars!) and DOCX
    pdf_exp = client.get("/api/resume/export?format=pdf", headers=hdr_a)
    assert pdf_exp.status_code == 200 and pdf_exp.content.startswith(b"%PDF-")
    docx_exp = client.get("/api/resume/export?format=docx", headers=hdr_a)
    assert docx_exp.status_code == 200 and docx_exp.content.startswith(b"PK\x03\x04")

    # Step 9: Restore original v1
    rest = client.post(f"/api/resume/versions/{orig['_id']}/restore", headers=hdr_a)
    assert rest.status_code == 200 and rest.json()["data"]["restoredVersion"] == 1


# ---------------------------------------------------------------------------
# TASK 4: Chatbot 7-Case Evaluation
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_task4_chatbot_7_category_evaluation(monkeypatch):
    fake_db = _FakeDB()
    monkeypatch.setattr(ai_teacher_mod, "get_database", lambda: fake_db)

    cases = [
        ("simple", "What is a stack?", "definition"),
        ("complex", "Compare B-tree database indexing vs LSM trees and CAP theorem tradeoffs", "learning"),
        ("programming", "Debug why React useEffect runs twice in strict mode", "programming"),
        ("rag", "How do RAG embeddings and citation faithfulness work in LLMs?", "learning"),
        ("out_of_scope", "Give me a chicken biryani recipe and cricket score", "out_of_scope"),
        ("missing_kb", "Walk me through internal proprietary module Zorgon-999 specification", "learning"),
    ]
    for label, prompt, expected_intent in cases:
        info = ai_teacher_mod.AITeacherService.analyze_query(prompt)
        assert info["intent"] == expected_intent, f"Case {label}: got {info['intent']}"
        ctx, srcs = await ai_teacher_mod.AITeacherService.retrieve_knowledge_with_sources(prompt)
        if label in ("out_of_scope", "missing_kb"):
            assert ctx == "" and srcs == [], f"Case {label} must not fabricate sources"
        elif label in ("simple", "complex", "rag"):
            assert len(srcs) >= 1 and ctx

    # Follow-up continuity
    fu = ai_teacher_mod.AITeacherService.analyze_query(
        "Give an example of it",
        history=[{"role": "user", "content": "Explain binary search trees"}]
    )
    assert fu["isFollowup"] is True
    assert "binary" in fu["tokens"]


# ---------------------------------------------------------------------------
# TASK 6: Learning Hub HTTP Verification
# ---------------------------------------------------------------------------
def test_task6_learning_hub_http_contracts(isolated_client):
    client, _, _, tok_a, _, _, _ = isolated_client
    hdr_a = {"Authorization": f"Bearer {tok_a}"}

    paths_res = client.get("/api/learning/paths", headers=hdr_a)
    assert paths_res.status_code == 200
    paths_data = paths_res.json()["data"]
    assert paths_data["totalPaths"] >= 4
    assert len(paths_data["categories"]) >= 10

    detail_res = client.get("/api/learning/paths/path-ai-ml-genai", headers=hdr_a)
    assert detail_res.status_code == 200
    assert detail_res.json()["data"]["pathId"] == "path-ai-ml-genai"

    # Old curriculum topic still available
    arrays_res = client.get("/api/learning/topic/arrays", headers=hdr_a)
    assert arrays_res.status_code == 200
    assert arrays_res.json()["data"]["topic"]["topicId"] == "arrays"
    assert arrays_res.json()["data"]["nextLesson"]["topicId"] == "strings"

    # Extension topic + exercises/examples/related topics
    rag_res = client.get("/api/learning/topic/genai-rag-systems", headers=hdr_a)
    assert rag_res.status_code == 200
    rag_data = rag_res.json()["data"]
    assert len(rag_data["examples"]) >= 1
    assert len(rag_data["exercises"]) >= 1
    assert len(rag_data["relatedTopics"]) >= 1

    # Integer-index quiz evaluation & progress tracking
    quiz_res = client.post("/api/learning/quiz", headers=hdr_a, json={"topicId": "genai-rag-systems", "answers": [1, 1]})
    assert quiz_res.status_code == 200
    assert quiz_res.json()["data"]["score"] == 100

    dash_res = client.get("/api/learning/dashboard", headers=hdr_a)
    assert dash_res.status_code == 200
    assert dash_res.json()["data"]["progress"]["completed"] >= 2
    assert dash_res.json()["data"]["progress"]["total"] >= 20
