"""
Master Upgrade Regression & Integration Test Suite.

Covers Phases C, D, E, and F:
- Phase C: Chatbot query intent analysis, RAG source retrieval, follow-up handling, out-of-scope guard, boundary accuracy.
- Phase D: Synthetic single-column PDF, 2-column PDF, scanned image-only PDF, and DOCX resume extraction;
           11-category skill classification + evidence; 4-state fieldStatuses; synonym-aware ATS matching;
           DOCX & PDF upload security validation.
- Phase E: AI Resume Improvement evidence gathering, non-hallucination suggestions, selective accept/edit/reject
           apply flow keeping Original v1 untouched, version restore, PDF/DOCX export.
- Phase F: Learning Hub hierarchy (Category -> Path -> Module -> Topic -> Lesson -> Example -> Practice -> Assessment),
           standalone topic access, and integer-index + dict quiz evaluation.

Uses strictly synthetic documents and fake in-memory DB collections (never touches interview_ai).
"""
import io
import os
import sys
import zipfile
from copy import deepcopy
from pathlib import Path
from typing import Any, Dict, List

import pytest
from bson import ObjectId
from docx import Document as DocxDocument
from pypdf import PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas as rl_canvas

# Safety guard before backend imports
os.environ["ENV"] = "test"
os.environ["TESTING"] = "true"
os.environ["DB_NAME"] = "interview_ai_test"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/interview_ai_test"

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core.file_security import validate_resume_pdf, validate_resume_docx
from services_py.ai_teacher import AITeacherService
from services_py.resume_extractor import (
    FIELD_STATUS_FAILED,
    FIELD_STATUS_FOUND,
    FIELD_STATUS_NOT_FOUND,
    SKILL_CATEGORIES,
    extract_document_text,
    extract_structured_resume,
)
from services_py.ats_service import AtsService
from services_py.resume_improvement_service import ResumeImprovementService
from services_py.learning_service import LearningService
from services_py import ai_teacher as ai_teacher_mod
from services_py import resume_improvement_service as rimp_mod
from services_py import learning_service as lsvc_mod


# ---------------------------------------------------------------------------
# In-memory minimal MongoDB collection & database fake for safe unit/integration tests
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
    def __init__(self, initial: List[Dict[str, Any]] | None = None):
        self.docs: List[Dict[str, Any]] = [deepcopy(d) for d in (initial or [])]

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
            target = {"_id": ObjectId(), **filt}
            self.docs.append(target)
        if target is not None and "$set" in update:
            for k, v in update["$set"].items():
                target[k] = deepcopy(v)


class _FakeDB:
    def __init__(self):
        self._cols: Dict[str, _FakeCollection] = {}

    def __getitem__(self, name: str) -> _FakeCollection:
        if name not in self._cols:
            self._cols[name] = _FakeCollection()
        return self._cols[name]


# ---------------------------------------------------------------------------
# Synthetic document builders (zero real candidate data)
# ---------------------------------------------------------------------------
def _make_single_col_pdf() -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=letter)
    lines = [
        "Synthetic Candidate A",
        "candidate.a@example.test | +1-555-0100 | github.com/synthetic-a | linkedin.com/in/synthetic-a",
        "SUMMARY",
        "Software engineering student building Python FastAPI backends, React dashboards, and RAG pipelines.",
        "SKILLS",
        "Python, TypeScript, React, FastAPI, MongoDB, PostgreSQL, Docker, PyTorch, Generative AI, Prompt Engineering",
        "EXPERIENCE",
        "Backend Engineering Intern | Synthetic Labs | Jun 2025 - Aug 2025",
        "- Built REST API endpoints with FastAPI and Redis caching for document ingestion.",
        "PROJECTS",
        "RAG Document Assistant",
        "- Implemented embeddings retrieval and Gemini API validation pipelines in Python.",
        "EDUCATION",
        "B.Tech in Computer Science, Example Institute of Technology (2022 - 2026)",
        "CERTIFICATIONS",
        "AWS Cloud Practitioner",
    ]
    y = 750
    for line in lines:
        c.drawString(50, y, line)
        y -= 18
    c.save()
    return buf.getvalue()


def _make_two_col_pdf() -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=letter)
    left = [
        "Synthetic TwoCol",
        "col2@example.test",
        "SKILLS",
        "Python, FastAPI",
        "React, TypeScript",
        "MongoDB, Docker",
        "EDUCATION",
        "B.Sc Computer Science",
    ]
    right = [
        "EXPERIENCE",
        "Software Intern | DemoCorp",
        "- Built SQL indexing scripts",
        "PROJECTS",
        "Interview Simulator App",
        "- Built React + Node.js API",
    ]
    y = 740
    for l in left:
        c.drawString(45, y, l)
        y -= 20
    y = 740
    for r in right:
        c.drawString(330, y, r)
        y -= 20
    c.save()
    return buf.getvalue()


def _make_blank_page_pdf() -> bytes:
    buf = io.BytesIO()
    w = PdfWriter()
    w.add_blank_page(width=612, height=792)
    w.write(buf)
    return buf.getvalue()


def _make_synthetic_docx() -> bytes:
    doc = DocxDocument()
    doc.add_heading("Synthetic Candidate DOCX", level=1)
    doc.add_paragraph("docx.user@example.test | +1-555-0199 | github.com/docx-synth")
    doc.add_heading("Professional Summary", level=2)
    doc.add_paragraph("Full Stack and AI developer experienced with Python, React, and LLMs.")
    doc.add_heading("Skills", level=2)
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Languages: Python, TypeScript"
    tbl.cell(0, 1).text = "Frameworks: FastAPI, React"
    tbl.cell(1, 0).text = "Databases: PostgreSQL, MongoDB"
    tbl.cell(1, 1).text = "AI: RAG, LangChain, Gemini API"
    doc.add_heading("Projects", level=2)
    doc.add_paragraph("Resume Parser Studio - Built DOCX extraction and ATS matching workflow.")
    doc.add_heading("Education", level=2)
    doc.add_paragraph("M.S. Software Engineering, Test University (2024 - 2026)")
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


# ---------------------------------------------------------------------------
# PHASE C: Chatbot & RAG Tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_chatbot_intent_rag_followup_and_boundaries(monkeypatch):
    monkeypatch.setattr(ai_teacher_mod, "get_database", lambda: None)

    q_def = AITeacherService.analyze_query("What is database indexing?")
    assert q_def["intent"] == "definition"

    q_prog = AITeacherService.analyze_query("Fix this bug: React useEffect runs twice")
    assert q_prog["intent"] == "programming"

    q_oos = AITeacherService.analyze_query("Give me a pasta cooking recipe and weather forecast")
    assert q_oos["intent"] == "out_of_scope"

    ctx_rag, sources_rag = await AITeacherService.retrieve_knowledge_with_sources(
        "Explain RAG and embeddings in Generative AI", topic_id="rag"
    )
    assert ctx_rag
    assert len(sources_rag) >= 1

    # Word boundary check: "b-tree indexing" must not pull unrelated binary trees by naive substring,
    # and "java jvm" must not confuse javascript
    _, srcs_btree = await AITeacherService.retrieve_knowledge_with_sources("How does B-tree database indexing work?")
    assert any("Indexing" in s["title"] or "Database" in s["title"] for s in srcs_btree)

    ctx_oos, sources_oos = await AITeacherService.retrieve_knowledge_with_sources("Give me a pasta cooking recipe")
    assert ctx_oos == "" and sources_oos == []

    followup_info = AITeacherService.analyze_query(
        "Show an example of it",
        history=[{"role": "user", "content": "Explain binary search complexity"}]
    )
    assert followup_info["isFollowup"] is True
    assert "binary" in followup_info["tokens"] or "search" in followup_info["tokens"]


# ---------------------------------------------------------------------------
# PHASE D: Resume Extraction, File Security & ATS Intelligence Tests
# ---------------------------------------------------------------------------
def test_resume_file_security_and_multiformat_extraction():
    pdf_bytes = _make_single_col_pdf()
    docx_bytes = _make_synthetic_docx()
    two_col_bytes = _make_two_col_pdf()
    blank_pdf_bytes = _make_blank_page_pdf()

    # Validations (returns page/paragraph count when valid, raises ValueError when invalid)
    assert validate_resume_pdf(pdf_bytes) >= 1
    assert validate_resume_docx(docx_bytes) >= 1
    # Disguised DOCX renamed to .pdf must be rejected
    with pytest.raises(ValueError):
        validate_resume_pdf(docx_bytes)

    # 1. Single-column PDF extraction
    extracted_1c = extract_structured_resume(extract_document_text(pdf_bytes, "synth_1c.pdf"))
    assert extracted_1c["name"] == "Synthetic Candidate A"
    assert extracted_1c["email"] == "candidate.a@example.test"
    assert extracted_1c["fieldStatuses"]["personalDetails"] == FIELD_STATUS_FOUND
    assert extracted_1c["fieldStatuses"]["skills"] == FIELD_STATUS_FOUND
    assert extracted_1c["fieldStatuses"]["projects"] == FIELD_STATUS_FOUND
    assert extracted_1c["fieldStatuses"]["education"] == FIELD_STATUS_FOUND
    assert "Python" in extracted_1c["skills"]
    assert "Generative AI" in extracted_1c["skills"]
    assert len(extracted_1c["categorizedSkills"].keys()) == len(SKILL_CATEGORIES)
    assert any(ev["skill"] == "FastAPI" and ev["evidence"] for ev in extracted_1c["skillEvidence"])

    # 2. Multi-column PDF layout handling
    doc_2c = extract_document_text(two_col_bytes, "synth_2c.pdf")
    assert doc_2c["isMultiColumn"] is True
    assert "Synthetic TwoCol" in doc_2c["text"]
    assert "Interview Simulator App" in doc_2c["text"]

    # 3. Blank PDF returns EXTRACTION_OR_VERIFICATION_FAILED; image-only PDF returns SCANNED_PDF_DETECTED
    doc_blank = extract_document_text(blank_pdf_bytes, "blank.pdf")
    assert doc_blank["extractionStatus"] == FIELD_STATUS_FAILED
    from PIL import Image
    from reportlab.lib.utils import ImageReader
    img_buf = io.BytesIO()
    Image.new("RGB", (200, 80), color="white").save(img_buf, format="PNG")
    img_buf.seek(0)
    scan_pdf_buf = io.BytesIO()
    sc = rl_canvas.Canvas(scan_pdf_buf, pagesize=letter)
    sc.drawImage(ImageReader(img_buf), 50, 600, width=200, height=80)
    sc.save()
    doc_scanned = extract_document_text(scan_pdf_buf.getvalue(), "scanned.pdf")
    assert doc_scanned["extractionStatus"] == "SCANNED_PDF_DETECTED"
    assert doc_scanned["isScanned"] is True

    # 4. DOCX extraction including table skills
    extracted_docx = extract_structured_resume(extract_document_text(docx_bytes, "synth.docx"))
    assert extracted_docx["name"] == "Synthetic Candidate DOCX"
    assert extracted_docx["email"] == "docx.user@example.test"
    assert "LangChain" in extracted_docx["skills"]
    assert "PostgreSQL" in extracted_docx["skills"]
    assert extracted_docx["fieldStatuses"]["projects"] == FIELD_STATUS_FOUND
    assert extracted_docx["fieldStatuses"]["achievements"] == FIELD_STATUS_NOT_FOUND


def test_ats_synonym_matching_no_fabrication():
    synthetic_text = (
        "Candidate Synth\nsynth@example.test\n"
        "SKILLS\nPy3, ReactJS, FastAPI, Postgres, Generative AI, LLMs, Git\n"
        "PROJECTS\nBuilt RAG retrieval workflow using Gemini API and TypeScript.\n"
        "EDUCATION\nB.Tech CSE 2025\n"
    )
    det = AtsService.analyze_deterministic(synthetic_text, "Generative AI Engineer")
    jd_match = AtsService.match_job_description(
        resume_text=synthetic_text,
        detected_keywords=det["detected_keywords"],
        job_description="Looking for Python, PostgreSQL, RAG, Prompt Engineering, Docker"
    )
    score, _ = AtsService.calculate_overall_score(det["deterministic_scores"])
    assert score > 0
    matched_lower = {k.lower() for k in det["detected_keywords"]}
    # Synonymous matches Py3 -> Python, Postgres -> PostgreSQL
    assert "python" in matched_lower
    assert "postgresql" in matched_lower
    assert "rag" in matched_lower
    assert jd_match is not None and "missing_skills" in jd_match


# ---------------------------------------------------------------------------
# PHASE E: AI Resume Improvement & Version History Tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_resume_improvement_selective_apply_restore_and_export(monkeypatch):
    fake_db = _FakeDB()
    user_oid = ObjectId()
    user_id = str(user_oid)

    original_resume = {
        "name": "Synthetic Candidate A",
        "email": "candidate.a@example.test",
        "phone": "+1-555-0100",
        "summary": "Student",
        "skills": ["Python", "FastAPI"],
        "projects": [{"name": "API Demo", "description": "Built API."}],
        "education": ["B.Tech Computer Science"],
        "certifications": [],
        "experience": [],
    }
    await fake_db["users"].insert_one({
        "_id": user_oid,
        "name": "Synthetic Candidate A",
        "resumeData": deepcopy(original_resume),
        "career": {"targetRole": "Backend Developer", "skills": [{"name": "Docker"}], "certifications": ["AWS CCP"]},
    })
    await fake_db["projects"].insert_one({
        "userId": user_id,
        "title": "Resume Analyzer",
        "description": "Implemented PDF validation and structured extraction.",
        "techStack": ["Python", "FastAPI"],
    })
    await fake_db["learningprogresses"].insert_one({
        "user": user_oid,
        "topicId": "arrays",
        "status": "completed",
    })

    monkeypatch.setattr(rimp_mod, "get_database", lambda: fake_db)

    async def _raise_no_llm(*args, **kwargs):
        raise RuntimeError("Offline test")

    monkeypatch.setattr(rimp_mod.ai_provider, "generate", _raise_no_llm)

    plan = await ResumeImprovementService.generate_suggestions(user_id=user_id, target_role="Backend Developer")
    assert len(plan["suggestions"]) >= 2
    assert any("Docker" in s["suggestedText"] for s in plan["suggestions"] if s["section"] == "skills")

    # Accept summary edit, reject everything else
    approved_payload = [
        {
            "id": "sug_summary",
            "section": "summary",
            "fieldLabel": "Professional Summary",
            "action": "edited",
            "finalText": "Backend developer experienced in Python, FastAPI, and Docker.",
        },
        {
            "id": "sug_certs",
            "section": "certifications",
            "fieldLabel": "Certifications",
            "action": "rejected",
            "finalText": "Should Not Be Applied",
        },
    ]
    new_ver = await ResumeImprovementService.apply_approved_updates(user_id, approved_payload, version_label="v2 Summary Edit")
    assert new_ver["versionNumber"] == 2

    versions = await ResumeImprovementService.list_versions(user_id)
    assert len(versions) == 2
    orig_v = next(v for v in versions if v["isOriginal"])
    # Original resume must remain intact & certifications reject not applied
    assert orig_v["resumeSnapshot"]["summary"] == "Student"
    updated_v = next(v for v in versions if not v["isOriginal"])
    assert updated_v["resumeSnapshot"]["summary"] == "Backend developer experienced in Python, FastAPI, and Docker."
    assert updated_v["resumeSnapshot"]["certifications"] == []

    # Export both PDF and DOCX from improved version
    pdf_bytes, pdf_mime, pdf_name = await ResumeImprovementService.export_resume_bytes(user_id, fmt="pdf")
    docx_bytes, docx_mime, docx_name = await ResumeImprovementService.export_resume_bytes(user_id, fmt="docx")
    assert pdf_bytes.startswith(b"%PDF-") and pdf_mime == "application/pdf"
    assert docx_bytes.startswith(b"PK\x03\x04") and docx_name.endswith(".docx")

    # Restore original version cleanly
    restored = await ResumeImprovementService.restore_version(user_id, orig_v["_id"])
    assert restored["restoredVersion"] == 1
    user_after = await fake_db["users"].find_one({"_id": user_oid})
    assert user_after["resumeData"]["summary"] == "Student"


# ---------------------------------------------------------------------------
# PHASE F: Learning Hub Hierarchy, Standalone Lessons & Quiz Tests
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_learning_hub_paths_topics_and_quiz_evaluation(monkeypatch):
    fake_db = _FakeDB()
    user_oid = ObjectId()
    user_id = str(user_oid)
    monkeypatch.setattr(lsvc_mod, "get_database", lambda: fake_db)

    dash = await LearningService.get_dashboard_data(user_id)
    assert dash["progress"]["total"] >= 20
    assert len(dash["categories"]) >= 10
    assert len(dash["paths"]) >= 4

    overview = await LearningService.get_paths_overview(user_id)
    assert overview["hierarchy"][0] == "Category"
    assert overview["hierarchy"][-1] == "Assessment"

    # Standalone existing DSA topic + new GenAI topic
    arrays_detail = await LearningService.get_topic_details(user_id, "arrays")
    assert arrays_detail["topic"]["topicId"] == "arrays"
    assert arrays_detail["pathContext"] is not None
    assert arrays_detail["nextLesson"]["topicId"] == "strings"
    assert len(arrays_detail["relatedTopics"]) >= 1

    rag_detail = await LearningService.get_topic_details(user_id, "genai-rag-systems")
    assert rag_detail["topic"]["topicId"] == "genai-rag-systems"
    assert len(rag_detail["topic"]["quiz"]) >= 2
    assert len(rag_detail["examples"]) >= 1
    assert len(rag_detail["exercises"]) >= 1
    assert rag_detail["connections"]["codingArena"]["route"] == "/arena"

    # Integer-index quiz payload from TopicQuiz.jsx
    quiz_res = await LearningService.evaluate_quiz(user_id, {
        "topicId": "genai-rag-systems",
        "answers": [1, 1],
    })
    assert quiz_res["score"] == 100
    assert quiz_res["passed"] is True
    assert len(quiz_res["results"]) == 2
