import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import datetime
import asyncio
import pytest
from unittest.mock import AsyncMock, patch
from starlette.testclient import TestClient
from pymongo import MongoClient
from bson import ObjectId
from main import app
from core.config import settings
from core.database import get_database, check_results_duplicates, verify_or_create_results_unique_index
from core.security import create_access_token
from services_py.interview_service import (
    interview_service,
    SJTValidationError,
    SJTAttemptConflictError,
    SessionNotFoundError,
)

def _create_test_session(sync_db, user_id, q_ids=None):
    if q_ids is None:
        q_ids = SJT_IDS
    questions = []
    for qid in q_ids:
        q_doc = sync_db["questions"].find_one({"_id": ObjectId(qid)})
        if q_doc:
            questions.append({
                "id": str(q_doc["_id"]),
                "title": q_doc.get("title", ""),
                "questionText": q_doc.get("questionText", q_doc.get("title", "")),
                "type": q_doc.get("type", "SJT"),
                "responseFormat": q_doc.get("responseFormat", "single_choice"),
                "questionPurpose": q_doc.get("questionPurpose", "sjt"),
                "options": q_doc.get("options", []),
                "competency": q_doc.get("competency", "")
            })
    sess_doc = {
        "userId": user_id,
        "role": "Software Engineer",
        "level": "Mid",
        "interviewMode": "sjt",
        "questions": questions,
        "totalQuestions": len(questions),
        "status": "In Progress",
        "createdAt": datetime.utcnow()
    }
    res = sync_db["interviewsessions"].insert_one(sess_doc)
    return str(res.inserted_id)

# 12 Target Question IDs
BEHAVIORAL_IDS = [
    "6a5a8e28a8910d300a01a38e",  # Overcoming Failure (Behavioral)
    "6a5a8e28a8910d300a01a38f",  # Company & Role Motivation (Motivation)
    "6a5b538ca8910d300a01a3b2",  # Self Introduction (Introduction)
    "6a5b538ca8910d300a01a3b3",  # Core Technical Strengths (Self-Assessment)
    "6a5b538ca8910d300a01a3b4",  # Areas of Growth (Growth)
    "6a5b538ca8910d300a01a3b8",  # Technical Project Deep Dive (Project)
    "6a5b538ca8910d300a01a3b9",  # Collaborative / Internship Experience (Behavioral)
    "6a5b538ca8910d300a01a3ba"   # Career Goals & Vision (Career Motivation)
]

SJT_IDS = [
    "6a5b538ca8910d300a01a3b5",  # Teamwork / Sprint Accountability
    "6a5b538ca8910d300a01a3b6",  # Incident Leadership / Runbook Triage
    "6a5b538ca8910d300a01a3b7",  # Technical Disagreement with Senior
    "6a5b538ca8910d300a01a3bb"   # Deadline Pressure vs Security & Ethics
]

ALL_HR_IDS = BEHAVIORAL_IDS + SJT_IDS

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

@pytest.fixture(scope="module")
def sync_db():
    client = MongoClient(settings.MONGO_URI)
    db = client[settings.DB_NAME]
    yield db
    client.close()

@pytest.fixture(scope="module")
def user_tokens():
    u_a_id = "6a240f93ad13b23e263211aa"
    u_b_id = "6a59367a0dec87aefb27a4b5"
    token_a = create_access_token({"id": u_a_id})
    token_b = create_access_token({"id": u_b_id})
    return {
        "user_a_id": u_a_id,
        "token_a": token_a,
        "headers_a": {"Authorization": f"Bearer {token_a}"},
        "user_b_id": u_b_id,
        "token_b": token_b,
        "headers_b": {"Authorization": f"Bearer {token_b}"},
    }

# 1. Correct distinction between response format and question purpose
def test_response_format_and_question_purpose_distinction(sync_db):
    for qid_str in ALL_HR_IDS:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        assert doc is not None, f"Missing question {qid_str}"
        assert doc.get("category") == "HR"
        assert doc.get("topicId") == "hr-interview"
        assert "responseFormat" in doc
        assert "questionPurpose" in doc

        if qid_str in BEHAVIORAL_IDS:
            assert doc["responseFormat"] == "open_ended"
            assert doc["questionPurpose"] in [
                "introduction", "self_assessment", "growth",
                "behavioral", "project_based", "career_motivation", "company_motivation"
            ]
            assert doc["type"] == "Behavioral"
            assert len(doc.get("options", [])) == 0
            assert "correctAnswer" not in doc or doc.get("correctAnswer") is None
        else:
            assert doc["responseFormat"] == "single_choice"
            assert doc["questionPurpose"] == "sjt"
            assert doc["type"] == "SJT"
            assert len(doc.get("options", [])) == 4
            assert doc.get("correctAnswer") in doc["options"]

# 2. Question-specific evaluation rubric selection
def test_question_specific_evaluation_rubrics(sync_db):
    # Professional Introduction
    intro_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5b538ca8910d300a01a3b2")})
    assert intro_doc["questionPurpose"] == "introduction"
    assert "clarity_and_structure" in intro_doc["rubric"]
    assert "education_and_skills" in intro_doc["rubric"]
    assert "relevant_projects" in intro_doc["rubric"]
    assert "role_alignment" in intro_doc["rubric"]

    # Technical Strengths
    strengths_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5b538ca8910d300a01a3b3")})
    assert strengths_doc["questionPurpose"] == "self_assessment"
    assert "strength_identification" in strengths_doc["rubric"]
    assert "concrete_evidence" in strengths_doc["rubric"]
    assert "technical_depth" in strengths_doc["rubric"]
    assert "measurable_impact" in strengths_doc["rubric"]

    # Areas of Growth
    growth_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5b538ca8910d300a01a3b4")})
    assert growth_doc["questionPurpose"] == "growth"
    assert "self_awareness" in growth_doc["rubric"]
    assert "growth_mindset" in growth_doc["rubric"]
    assert "action_plan" in growth_doc["rubric"]
    assert "demonstrated_progress" in growth_doc["rubric"]

    # Technical Project Deep Dive
    project_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5b538ca8910d300a01a3b8")})
    assert project_doc["questionPurpose"] == "project_based"
    assert "problem_understanding" in project_doc["rubric"]
    assert "architecture_and_tradeoffs" in project_doc["rubric"]
    assert "individual_contribution" in project_doc["rubric"]
    assert "technical_challenges" in project_doc["rubric"]
    assert "testing_and_verification" in project_doc["rubric"]

    # Career Goals
    career_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5b538ca8910d300a01a3ba")})
    assert career_doc["questionPurpose"] == "career_motivation"
    assert "clarity_of_direction" in career_doc["rubric"]
    assert "realistic_milestones" in career_doc["rubric"]
    assert "preparation_evidence" in career_doc["rubric"]
    assert "relevance_to_role" in career_doc["rubric"]

    # Company Motivation
    company_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5a8e28a8910d300a01a38f")})
    assert company_doc["questionPurpose"] == "company_motivation"
    assert "company_knowledge" in company_doc["rubric"]
    assert "skill_alignment" in company_doc["rubric"]
    assert "value_proposition" in company_doc["rubric"]
    assert "cultural_resonance" in company_doc["rubric"]

# 3. STAR evaluation applied only for suitable experience-based questions
def test_star_evaluation_only_for_suitable_questions(sync_db):
    star_ids = ["6a5a8e28a8910d300a01a38e", "6a5b538ca8910d300a01a3b9"]
    for qid_str in BEHAVIORAL_IDS:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        rubric_keys = set(doc["rubric"].keys())
        star_keys = {"situation", "task", "action", "result"}
        if qid_str in star_ids:
            assert doc["questionPurpose"] == "behavioral"
            assert rubric_keys == star_keys, f"Question {qid_str} must use STAR rubric"
        else:
            assert rubric_keys != star_keys, f"Question {qid_str} ({doc['questionPurpose']}) should NOT be forced to STAR"

# 4. SJT question rendering data
def test_sjt_question_rendering_data(sync_db):
    for qid_str in SJT_IDS:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        assert doc.get("responseFormat") == "single_choice"
        assert doc.get("type") == "SJT"
        assert len(doc.get("questionText", "")) >= 40
        assert len(doc.get("options", [])) == 4
        assert doc.get("competency") and len(doc["competency"]) > 0

# 5. Four-option validation
def test_sjt_four_option_validation(sync_db):
    dummy_labels = {"option a", "option b", "option c", "option d", "strongly agree", "agree", "neutral", "disagree"}
    for qid_str in SJT_IDS:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        opts = doc["options"]
        assert len(opts) == 4
        assert len(set(opts)) == 4, f"SJT {qid_str} contains duplicate options"
        for opt in opts:
            assert len(opt.strip()) >= 25, f"Option too short: {opt}"
            assert opt.strip().lower() not in dummy_labels

# 6. Correct-answer secrecy before submission
def test_correct_answer_secrecy_before_submission(client, user_tokens):
    resp = client.post(
        "/api/interview/generate",
        json={"role": "Software Engineer", "level": "Junior", "interviewMode": "sjt"},
        headers=user_tokens["headers_a"]
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    questions = data["questions"]
    assert len(questions) > 0

    for q in questions:
        if isinstance(q, dict):
            assert "correctAnswer" not in q, "Secret correctAnswer leaked in session question object!"
            assert "explanation" not in q, "Secret explanation leaked in session question object!"
            assert "rubric" not in q, "Secret rubric leaked in session question object!"
        elif isinstance(q, str):
            assert "correctAnswer" not in q
            assert "explanation" not in q

# 7. SJT answer submission and scoring
@pytest.mark.asyncio
async def test_sjt_answer_submission_and_scoring(sync_db, user_tokens):
    user_id = user_tokens["user_a_id"]
    for qid_str in SJT_IDS:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        best_answer = doc["correctAnswer"]
        wrong_answer = [opt for opt in doc["options"] if opt != best_answer][0]

        # Test A: Correct selection yields 100% in owned session
        sess_a = _create_test_session(sync_db, user_id, [qid_str])
        res_correct = await interview_service.evaluate_answer(
            user_id=user_id,
            payload={
                "sessionId": sess_a,
                "question": doc["questionText"],
                "questionId": qid_str,
                "questionIndex": 0,
                "answer": best_answer
            }
        )
        assert res_correct["score"] == 100
        assert res_correct["status"] == "Correct"
        assert doc["explanation"] in res_correct["feedback"]

        # Test B: Incorrect selection yields 0% in separate session
        sess_b = _create_test_session(sync_db, user_id, [qid_str])
        res_wrong = await interview_service.evaluate_answer(
            user_id=user_id,
            payload={
                "sessionId": sess_b,
                "question": doc["questionText"],
                "questionId": qid_str,
                "questionIndex": 0,
                "answer": wrong_answer
            }
        )
        assert res_wrong["score"] == 0
        assert res_wrong["status"] == "Incorrect"
        assert doc["explanation"] in res_wrong["feedback"]

# 8. Result persistence and multi-user isolation
def test_result_persistence_and_multi_user_isolation(client, user_tokens, sync_db):
    user_a = user_tokens["user_a_id"]
    user_b = user_tokens["user_b_id"]

    sync_db["results"].delete_many({"userId": {"$in": [user_a, user_b]}})
    sync_db["interviewsessions"].delete_many({"userId": {"$in": [user_a, user_b]}})

    # User A starts SJT session
    resp_a = client.post(
        "/api/interview/generate",
        json={"role": "Software Engineer", "level": "Junior", "interviewMode": "sjt"},
        headers=user_tokens["headers_a"]
    )
    assert resp_a.status_code == 200
    session_a_id = resp_a.json()["data"]["sessionId"]

    # User B starts Behavioral session
    resp_b = client.post(
        "/api/interview/generate",
        json={"role": "Frontend Developer", "level": "Junior", "interviewMode": "behavioral"},
        headers=user_tokens["headers_b"]
    )
    assert resp_b.status_code == 200
    session_b_id = resp_b.json()["data"]["sessionId"]

    # Submit answer for User A
    doc_sjt = sync_db["questions"].find_one({"_id": ObjectId(SJT_IDS[0])})
    client.post(
        "/api/result/evaluate",
        json={
            "sessionId": session_a_id,
            "question": doc_sjt["questionText"],
            "questionIndex": 0,
            "answer": doc_sjt["correctAnswer"]
        },
        headers=user_tokens["headers_a"]
    )

    # Submit answer for User B
    with patch("services_py.ai_provider.ai_provider.generate_json", new_callable=AsyncMock) as mock_ai:
        mock_ai.return_value = {
            "success": True,
            "data": {
                "score": 85,
                "attemptStatus": "Attempted",
                "feedback": "Strong pitch.",
                "strengths": ["Structured narrative"],
                "weaknesses": [],
                "correctAnswer": "Model answer",
                "topicCategory": "Behavioral Interview"
            }
        }
        client.post(
            "/api/result/evaluate",
            json={
                "sessionId": session_b_id,
                "question": "Tell me about yourself.",
                "questionIndex": 0,
                "answer": "I am a passionate software engineer..."
            },
            headers=user_tokens["headers_b"]
        )

    # Verify history isolation
    hist_a = client.get("/api/result/history", headers=user_tokens["headers_a"]).json()["data"]["sessions"]
    hist_b = client.get("/api/result/history", headers=user_tokens["headers_b"]).json()["data"]["sessions"]

    assert len(hist_a) == 1
    assert len(hist_b) == 1
    assert hist_a[0]["userId"] == user_a
    assert hist_b[0]["userId"] == user_b

# 9. HR question retrieval from actual application path
def test_hr_question_retrieval_from_application_path(client, user_tokens):
    # Mode SJT
    resp_sjt = client.post(
        "/api/interview/generate",
        json={"role": "Software Engineer", "level": "Junior", "interviewMode": "sjt"},
        headers=user_tokens["headers_a"]
    )
    assert resp_sjt.status_code == 200
    sjt_questions = resp_sjt.json()["data"]["questions"]
    assert len(sjt_questions) == 4
    for q in sjt_questions:
        assert q["type"] == "SJT"
        assert q["responseFormat"] == "single_choice"
        assert len(q["options"]) == 4

    # Mode Behavioral
    resp_beh = client.post(
        "/api/interview/generate",
        json={"role": "Software Engineer", "level": "Junior", "interviewMode": "behavioral"},
        headers=user_tokens["headers_a"]
    )
    assert resp_beh.status_code == 200
    beh_questions = resp_beh.json()["data"]["questions"]
    assert len(beh_questions) == 5
    for q in beh_questions:
        assert q["type"] == "Behavioral"
        assert q["responseFormat"] == "open_ended"
        assert len(q["options"]) == 0

# 10. No HR leakage into Aptitude or DSA practice
def test_no_hr_leakage_into_aptitude_or_dsa(client):
    # Aptitude topic practice
    resp_apt = client.get("/api/aptitude/topics/time-and-work/practice")
    if resp_apt.status_code == 200:
        questions = resp_apt.json().get("data", {}).get("questions", [])
        for q in questions:
            assert q.get("category") != "HR"
            assert q.get("type") not in ["Behavioral", "SJT"]

    # DSA Coding arena
    resp_coding = client.get("/api/coding/problems")
    assert resp_coding.status_code == 200
    probs = resp_coding.json().get("data", [])
    for p in probs:
        assert p.get("category") == "DSA"
        assert p.get("_id") not in ALL_HR_IDS

# 11. Database event-loop exception handling (Sync & Async)
def test_database_event_loop_exception_handling():
    # 1. Sync path: get_database() called outside of an active asyncio event loop
    db_sync = get_database()
    assert db_sync is not None
    # Subsequent sync calls reuse the client instance
    db_sync_2 = get_database()
    assert db_sync_2 is db_sync

    # 2. Async path: get_database() called inside an active event loop
    async def async_db_check():
        loop = asyncio.get_running_loop()
        assert loop is not None
        db_async = get_database()
        assert db_async is not None
        # Ping MongoDB asynchronously
        res = await db_async.command("ping")
        assert res.get("ok") == 1.0
        return True

    loop = asyncio.new_event_loop()
    try:
        success = loop.run_until_complete(async_db_check())
        assert success is True
    finally:
        loop.close()

# 12. Open-ended evaluation with deterministic mock
@pytest.mark.asyncio
async def test_open_ended_rubric_evaluation_mock(sync_db, user_tokens):
    user_id = user_tokens["user_a_id"]
    intro_doc = sync_db["questions"].find_one({"_id": ObjectId("6a5b538ca8910d300a01a3b2")})

    mock_res = {
        "score": 92,
        "attemptStatus": "Attempted",
        "feedback": "Exceptional self-introduction detailing CS foundations and project impact.",
        "strengths": ["Structured elevator pitch", "Highlighted real React/FastAPI projects"],
        "weaknesses": [],
        "correctAnswer": "Model elevator pitch",
        "topicCategory": "Behavioral Interview"
    }

    with patch("services_py.ai_provider.ai_provider.generate_json", new_callable=AsyncMock) as mock_gen:
        mock_gen.return_value = {"success": True, "data": mock_res}
        res = await interview_service.evaluate_answer(
            user_id=user_id,
            payload={
                "sessionId": "6a240f93ad13b23e263211aa",
                "question": intro_doc["questionText"],
                "questionId": str(intro_doc["_id"]),
                "answer": "I am a Computer Science graduate specializing in scalable backend systems with FastAPI and React."
            }
        )
        assert res["score"] == 92
        assert res["isVerifiedAiEvaluation"] is True
        assert res["attemptStatus"] == "Attempted"

# 13. Safety: Production DB guard on repair script
def test_production_db_safety_guard():
    from scripts.repair_hr_test_metadata import repair_hr_metadata
    with pytest.raises(RuntimeError, match="SAFETY VIOLATION"):
        repair_hr_metadata(apply=False, db_name="interview_ai")

# =========================================================================
# STAGE 5.2 EXPLICIT RESPONSE FORMAT TESTS
# =========================================================================

# 14. SJT detection strictly using responseFormat
def test_stage5_2_sjt_detection_using_response_format(sync_db):
    for qid_str in SJT_IDS:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        assert doc.get("responseFormat") == "single_choice", f"SJT question {qid_str} must have responseFormat='single_choice'"
        # SJT classification must not rely on options length
        is_sjt = doc.get("responseFormat") == "single_choice"
        assert is_sjt is True

# 15. Open-ended detection strictly using responseFormat
def test_stage5_2_open_ended_detection_using_response_format(sync_db):
    for qid_str in BEHAVIORAL_IDS:
        doc = sync_db["questions"].find_one({"_id": ObjectId(qid_str)})
        assert doc.get("responseFormat") == "open_ended", f"Behavioral question {qid_str} must have responseFormat='open_ended'"
        is_open_ended = doc.get("responseFormat") == "open_ended"
        assert is_open_ended is True

# 16. Open-ended question with unexpected options is NOT rendered as SJT
@pytest.mark.asyncio
async def test_stage5_2_open_ended_with_unexpected_options_not_sjt(sync_db, user_tokens):
    user_id = user_tokens["user_a_id"]
    test_oid = ObjectId("6a5b538ca8910d300a01a3b2")
    orig_doc = sync_db["questions"].find_one({"_id": test_oid})

    # Temporarily set options on an open_ended question
    sync_db["questions"].update_one(
        {"_id": test_oid},
        {"$set": {"options": ["Unexpected Option A", "Unexpected Option B", "Option C", "Option D"]}}
    )
    try:
        mock_eval = {
            "score": 85,
            "attemptStatus": "Attempted",
            "feedback": "Evaluated via open-ended rubric despite unexpected options.",
            "strengths": ["Clear narrative"],
            "weaknesses": [],
            "correctAnswer": "Model answer",
            "topicCategory": "Behavioral Interview"
        }
        with patch("services_py.ai_provider.ai_provider.generate_json", new_callable=AsyncMock) as mock_gen:
            mock_gen.return_value = {"success": True, "data": mock_eval}
            res = await interview_service.evaluate_answer(
                user_id=user_id,
                payload={
                    "sessionId": "6a240f93ad13b23e263211aa",
                    "question": orig_doc["questionText"],
                    "questionId": str(test_oid),
                    "answer": "My name is Candidate and I am a software engineer."
                }
            )
            # Must NOT use SJT objective evaluation; must evaluate through the open-ended AI path
            assert res["score"] == 85
            assert res["isVerifiedAiEvaluation"] is True
            assert res["evaluationStatus"] != "Objective Evaluation"
    finally:
        # Restore clean state
        sync_db["questions"].update_one(
            {"_id": test_oid},
            {"$set": {"options": []}}
        )

# 17. Single-choice question with missing options is rejected
@pytest.mark.asyncio
async def test_stage5_2_single_choice_missing_options_rejected(sync_db, user_tokens):
    user_id = user_tokens["user_a_id"]
    test_oid = ObjectId("6a5b538ca8910d300a01a3b5")

    sess_id = _create_test_session(sync_db, user_id, [str(test_oid)])
    # Temporarily set empty options
    sync_db["questions"].update_one(
        {"_id": test_oid},
        {"$set": {"options": []}}
    )
    sync_db["interviewsessions"].update_one(
        {"_id": ObjectId(sess_id)},
        {"$set": {"questions.0.options": []}}
    )
    try:
        with pytest.raises(ValueError, match="exactly 4 options required"):
            await interview_service.evaluate_answer(
                user_id=user_id,
                payload={
                    "sessionId": sess_id,
                    "questionId": str(test_oid),
                    "questionIndex": 0,
                    "answer": "Some answer"
                }
            )
    finally:
        # Restore clean 4 options
        from scripts.repair_hr_test_metadata import PROPOSED_HR_REPAIRS
        sync_db["questions"].update_one(
            {"_id": test_oid},
            {"$set": {"options": PROPOSED_HR_REPAIRS[test_oid]["options"]}}
        )

# 18. Single-choice question with other than four options is rejected
@pytest.mark.asyncio
async def test_stage5_2_single_choice_non_four_options_rejected(sync_db, user_tokens):
    user_id = user_tokens["user_a_id"]
    test_oid = ObjectId("6a5b538ca8910d300a01a3b5")
    sess_id = _create_test_session(sync_db, user_id, [str(test_oid)])

    # Test with 3 options
    sync_db["questions"].update_one(
        {"_id": test_oid},
        {"$set": {"options": ["Option 1", "Option 2", "Option 3"]}}
    )
    sync_db["interviewsessions"].update_one(
        {"_id": ObjectId(sess_id)},
        {"$set": {"questions.0.options": ["Option 1", "Option 2", "Option 3"]}}
    )
    try:
        with pytest.raises(ValueError, match="found 3"):
            await interview_service.evaluate_answer(
                user_id=user_id,
                payload={
                    "sessionId": sess_id,
                    "questionId": str(test_oid),
                    "questionIndex": 0,
                    "answer": "Option 1"
                }
            )
    finally:
        from scripts.repair_hr_test_metadata import PROPOSED_HR_REPAIRS
        sync_db["questions"].update_one(
            {"_id": test_oid},
            {"$set": {"options": PROPOSED_HR_REPAIRS[test_oid]["options"]}}
        )

# 19. Single-choice question unselected or invalid option submission rejected
@pytest.mark.asyncio
async def test_stage5_2_single_choice_unselected_submission_rejected(sync_db, user_tokens):
    user_id = user_tokens["user_a_id"]
    test_oid = ObjectId("6a5b538ca8910d300a01a3b5")
    sess_id = _create_test_session(sync_db, user_id, [str(test_oid)])

    # Unselected / empty option raises SJTValidationError
    with pytest.raises(SJTValidationError):
        await interview_service.evaluate_answer(
            user_id=user_id,
            payload={
                "sessionId": sess_id,
                "questionId": str(test_oid),
                "questionIndex": 0,
                "answer": ""
            }
        )

    # Invalid option not in options list raises SJTValidationError
    with pytest.raises(SJTValidationError):
        await interview_service.evaluate_answer(
            user_id=user_id,
            payload={
                "sessionId": sess_id,
                "questionId": str(test_oid),
                "questionIndex": 0,
                "answer": "This is completely fabricated and not in the 4 options"
            }
        )

# 20. Security Test A: Empty answer submission to SJT evaluation returns 422 rejected response without correctAnswer or explanation
def test_security_test_a_empty_sjt_submission_no_disclosure(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId("6a5b538ca8910d300a01a3b5")
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    assert doc is not None

    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "questionIndex": 0,
            "answer": ""
        }
    )
    assert res.status_code == 422
    err_body = res.json()
    assert "correctAnswer" not in str(err_body)
    assert "explanation" not in str(err_body)
    assert "rubric" not in str(err_body)
    assert doc["correctAnswer"] not in str(err_body)

# 21. Security Test B: Invalid option submission to SJT evaluation returns 422 rejected response without correctAnswer or explanation
def test_security_test_b_invalid_sjt_submission_no_disclosure(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId("6a5b538ca8910d300a01a3b6")
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    assert doc is not None

    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "questionIndex": 0,
            "answer": "This is a malicious arbitrary injection string not among the options"
        }
    )
    assert res.status_code == 422
    err_body = res.json()
    assert "correctAnswer" not in str(err_body)
    assert "explanation" not in str(err_body)
    assert "rubric" not in str(err_body)
    assert doc["correctAnswer"] not in str(err_body)

# 22. Security Test C: Session generation (/api/interview/generate) for SJT returns 4 options without correctAnswer, explanation, or rubric
def test_security_test_c_session_generation_secrecy(client, user_tokens):
    headers = user_tokens["headers_a"]
    res = client.post(
        "/api/interview/generate",
        headers=headers,
        json={
            "role": "Software Engineer",
            "level": "Mid",
            "interviewMode": "sjt"
        }
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    session_data = data["data"]
    questions = session_data["questions"]
    assert len(questions) > 0

    for q in questions:
        assert q.get("responseFormat") == "single_choice"
        assert len(q.get("options", [])) == 4
        assert "correctAnswer" not in q
        assert "explanation" not in q
        assert "rubric" not in q

# 23. Security Test D: Valid incorrect answer submission returns score 0, status "Incorrect", and discloses correctAnswer only after evaluation
def test_security_test_d_valid_incorrect_sjt_submission(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId("6a5b538ca8910d300a01a3b7")
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    assert doc is not None

    correct_ans = doc["correctAnswer"]
    distractor_options = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()]
    assert len(distractor_options) >= 1
    selected_distractor = distractor_options[0]

    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": selected_distractor,
            "questionIndex": 0
        }
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    eval_res = data["data"]
    assert eval_res["status"] == "Incorrect"
    assert eval_res["score"] == 0
    # Legitimate post-submission feedback discloses correct answer to guide candidate learning
    assert eval_res.get("correctAnswer") == correct_ans
    assert "feedback" in eval_res

# 24. Security Test E: Valid correct answer submission returns score 100, status "Correct", persists result, and isolates to submitting user
def test_security_test_e_valid_correct_sjt_submission_and_isolation(client, sync_db, user_tokens):
    headers_a = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    user_b = user_tokens["user_b_id"]
    sjt_oid = ObjectId("6a5b538ca8910d300a01a3bb")
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    assert doc is not None

    correct_ans = doc["correctAnswer"]
    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    res = client.post(
        "/api/result/evaluate",
        headers=headers_a,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": correct_ans,
            "questionIndex": 0
        }
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is True
    eval_res = data["data"]
    assert eval_res["status"] == "Correct"
    assert eval_res["score"] == 100
    assert eval_res.get("correctAnswer") == correct_ans

    # Verify persistence in database and isolation to user_a
    persisted = sync_db["results"].find_one({
        "sessionId": sess_id,
        "userId": user_a,
        "questionIndex": 0
    })
    assert persisted is not None
    assert persisted["score"] == 100
    assert persisted["correctAnswer"] == correct_ans

    # Verify user_b cannot see user_a's result record
    other_persisted = sync_db["results"].find_one({
        "sessionId": sess_id,
        "userId": user_b,
        "questionIndex": 0
    })
    assert other_persisted is None

# 25. Security Test F: Result endpoint (/api/result/session/{session_id}) accessed by unrelated user is rejected (404/403) and does not leak answer keys or results
def test_security_test_f_unrelated_user_session_access_forbidden(client, sync_db, user_tokens):
    headers_a = user_tokens["headers_a"]
    headers_b = user_tokens["headers_b"]
    user_a = user_tokens["user_a_id"]

    # Create an interview session belonging to User A
    gen_res = client.post(
        "/api/interview/generate",
        headers=headers_a,
        json={
            "role": "Backend Engineer",
            "level": "Senior",
            "interviewMode": "sjt"
        }
    )
    assert gen_res.status_code == 200
    sess_data = gen_res.json()["data"]
    sess_id = sess_data.get("sessionId") or sess_data.get("id")

    # User B attempts to access User A's session results
    b_res = client.get(
        f"/api/result/session/{sess_id}",
        headers=headers_b
    )
    # Must be 404 (Not Found) or 403 (Forbidden)
    assert b_res.status_code in [403, 404]
    b_data = b_res.json()
    # Must not contain questions, answers, results, or keys
    assert "data" not in b_data or b_data.get("data") is None
    assert "questions" not in b_data
    assert "correctAnswer" not in str(b_data)

    # User A can legitimately access their own session
    a_res = client.get(
        f"/api/result/session/{sess_id}",
        headers=headers_a
    )
    assert a_res.status_code == 200
    a_data = a_res.json()["data"]
    assert a_data["session"]["_id"] == sess_id
    # Unevaluated questions in User A's session must not leak correctAnswer
    for q in a_data["session"].get("questions", []):
        assert "correctAnswer" not in q

# 26. Stage 5.4 - Test A: First valid incorrect answer is evaluated once
def test_stage5_4_a_first_valid_incorrect_answer_evaluated_once(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    assert doc is not None

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])
    sync_db["results"].delete_many({"sessionId": session_id})

    correct_ans = doc["correctAnswer"]
    distractor = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()][0]

    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractor,
            "questionIndex": 0
        }
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Incorrect"
    assert data["score"] == 0
    assert data["attemptStatus"] == "Attempted"

    cnt = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt == 1
    persisted = sync_db["results"].find_one({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert persisted["answer"] == distractor
    assert persisted["score"] == 0

# 27. Stage 5.4 - Test B: Second submission with a different option is rejected (409 Conflict)
def test_stage5_4_b_second_submission_different_option_rejected(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    correct_ans = doc["correctAnswer"]
    distractor = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()][0]

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    # First submission: distractor
    res1 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractor,
            "questionIndex": 0
        }
    )
    assert res1.status_code == 200

    # Attempt to submit the correct answer after already submitting a distractor
    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": correct_ans,
            "questionIndex": 0
        }
    )
    assert res.status_code == 409
    err = res.json()
    assert "Attempt already completed" in str(err)
    assert "correctAnswer" not in str(err)

    # Verify DB still contains the original distractor and wasn't changed to correct_ans
    persisted = sync_db["results"].find_one({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert persisted["answer"] != correct_ans
    assert persisted["score"] == 0
    cnt = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt == 1

# 28. Stage 5.4 - Test C: Repeated identical submission is handled idempotently
def test_stage5_4_c_repeated_identical_submission_idempotent(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    correct_ans = doc["correctAnswer"]
    distractor = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()][0]

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    # First submission
    res1 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractor,
            "questionIndex": 0
        }
    )
    assert res1.status_code == 200

    # Re-submit the exact same distractor
    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractor,
            "questionIndex": 0
        }
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Incorrect"
    assert data["score"] == 0
    assert data["correctAnswer"] == correct_ans
    assert data["retryAllowed"] is False

    cnt = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt == 1

# 29. Stage 5.4 - Test D: Empty answer does not consume the attempt
def test_stage5_4_d_empty_answer_does_not_consume_attempt(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[1])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])
    sync_db["results"].delete_many({"sessionId": session_id})

    # Step 1: Submit empty answer -> 422
    res_empty = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": "",
            "questionIndex": 0
        }
    )
    assert res_empty.status_code == 422
    cnt_after_empty = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt_after_empty == 0

    # Step 2: Now submit valid answer — attempt must NOT have been consumed!
    correct_ans = doc["correctAnswer"]
    res_valid = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": correct_ans,
            "questionIndex": 0
        }
    )
    assert res_valid.status_code == 200
    assert res_valid.json()["data"]["status"] == "Correct"
    assert res_valid.json()["data"]["score"] == 100
    cnt_after_valid = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt_after_valid == 1

# 30. Stage 5.4 - Test E: Invalid option does not consume the attempt
def test_stage5_4_e_invalid_option_does_not_consume_attempt(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[2])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])
    sync_db["results"].delete_many({"sessionId": session_id})

    # Step 1: Submit invalid option string -> 422
    res_inv = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": "This is completely fabricated option not in the 4 choices",
            "questionIndex": 0
        }
    )
    assert res_inv.status_code == 422
    cnt_after_inv = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt_after_inv == 0

    # Step 2: Now submit valid answer — attempt must NOT have been consumed!
    distractor = [opt for opt in doc["options"] if opt.strip().lower() != doc["correctAnswer"].strip().lower()][0]
    res_valid = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractor,
            "questionIndex": 0
        }
    )
    assert res_valid.status_code == 200
    assert res_valid.json()["data"]["status"] == "Incorrect"
    assert res_valid.json()["data"]["score"] == 0
    cnt_after_valid = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt_after_valid == 1

# 31. Stage 5.4 - Test F: Two concurrent requests with different valid answers cannot both succeed
@pytest.mark.asyncio
async def test_stage5_4_f_concurrent_conflicting_submissions_race_protection(sync_db, user_tokens):
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[3])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    assert doc is not None

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])
    sync_db["results"].delete_many({"sessionId": session_id})

    correct_ans = doc["correctAnswer"]
    distractor = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()][0]

    # Two concurrent evaluation tasks executed against MongoDB simultaneously
    task1 = asyncio.create_task(
        interview_service.evaluate_answer(
            user_id=user_a,
            payload={
                "sessionId": session_id,
                "questionId": str(sjt_oid),
                "question": doc["questionText"],
                "answer": correct_ans,
                "questionIndex": 0
            }
        )
    )
    task2 = asyncio.create_task(
        interview_service.evaluate_answer(
            user_id=user_a,
            payload={
                "sessionId": session_id,
                "questionId": str(sjt_oid),
                "question": doc["questionText"],
                "answer": distractor,
                "questionIndex": 0
            }
        )
    )

    results = await asyncio.gather(task1, task2, return_exceptions=True)
    successes = [r for r in results if isinstance(r, dict)]
    conflicts = [r for r in results if isinstance(r, SJTAttemptConflictError)]

    # Exactly one request must evaluate (Correct or Incorrect) and exactly one must be SJTAttemptConflictError
    assert len(successes) == 1
    assert len(conflicts) == 1

    # Exactly ONE document exists in MongoDB
    cnt = sync_db["results"].count_documents({"sessionId": session_id, "userId": user_a, "questionIndex": 0})
    assert cnt == 1

# 32. Stage 5.4 - Test G: Another user cannot access the attempt or result
def test_stage5_4_g_another_user_cannot_access_attempt_or_result(client, sync_db, user_tokens):
    headers_a = user_tokens["headers_a"]
    headers_b = user_tokens["headers_b"]
    user_a = user_tokens["user_a_id"]
    user_b = user_tokens["user_b_id"]

    # User A creates a real interview session
    gen_res = client.post(
        "/api/interview/generate",
        headers=headers_a,
        json={"role": "Site Reliability Engineer", "level": "Mid", "interviewMode": "sjt"}
    )
    assert gen_res.status_code == 200
    sess_id = gen_res.json()["data"]["sessionId"]

    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})

    # User A submits an answer
    a_eval = client.post(
        "/api/result/evaluate",
        headers=headers_a,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert a_eval.status_code == 200
    assert a_eval.json()["data"]["status"] == "Correct"

    # User B attempts to submit to User A's session -> must be 403 Forbidden
    b_submit = client.post(
        "/api/result/evaluate",
        headers=headers_b,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert b_submit.status_code in [403, 404]

    # User B attempts to read User A's session results -> must be 404 / 403
    b_read = client.get(
        f"/api/result/session/{sess_id}",
        headers=headers_b
    )
    assert b_read.status_code in [403, 404]
    b_body = b_read.json()
    assert "data" not in b_body or b_body.get("data") is None

# 33. Stage 5.4 - Test H: Rejected repeated submissions do not expose correctAnswer or explanation
def test_stage5_4_h_rejected_repeated_submission_no_disclosure(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[1])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    correct_ans = doc["correctAnswer"]
    distractors = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()]

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])
    sync_db["results"].delete_many({"sessionId": session_id})

    # First submission: distractor 0
    client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractors[0],
            "questionIndex": 0
        }
    )

    # Second submission: distractor 1 (different option) -> 409 Conflict
    res_second = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractors[1],
            "questionIndex": 0
        }
    )
    assert res_second.status_code == 409
    sec_data = res_second.json()
    assert "correctAnswer" not in str(sec_data)
    assert "explanation" not in str(sec_data)
    assert "rubric" not in str(sec_data)
    assert correct_ans not in str(sec_data)

# 34. Stage 5.4 - Test I: The first completed practice evaluation still provides the intended feedback
def test_stage5_4_i_first_completed_practice_evaluation_provides_feedback(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[2])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    correct_ans = doc["correctAnswer"]

    session_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])
    sync_db["results"].delete_many({"sessionId": session_id})

    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": session_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": correct_ans,
            "questionIndex": 0
        }
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Correct"
    assert data["score"] == 100
    assert data["feedback"] != ""
    assert doc["explanation"] in data["feedback"]
    assert data["correctAnswer"] == correct_ans
    assert len(data.get("strengths", [])) >= 1
    assert data.get("isVerifiedAiEvaluation") is True

# =============================================================================
# STAGE 5.5: DEDICATED SECURITY & RUNTIME INDEX REGRESSION TESTS (Tests A - M)
# =============================================================================

# Test 5.5-A: Missing session ID for SJT evaluation returns 422 Unprocessable Entity
def test_stage5_5_a_missing_session_id_rejected(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": "",
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res.status_code == 422
    err = res.json()
    assert "sessionId is required" in str(err)

# Test 5.5-B: Arbitrary SJT question evaluation without owned session returns 404 Not Found
def test_stage5_5_b_arbitrary_sjt_without_owned_session_rejected(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": "6a240f93ad13b23e26321199",
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res.status_code == 404

# Test 5.5-C: Question index outside session bounds (-1, 99) returns 422 Unprocessable Entity
def test_stage5_5_c_question_index_out_of_bounds_rejected(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    # Negative index
    res_neg = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": -1
        }
    )
    assert res_neg.status_code == 422

    # Out of bounds index
    res_high = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 99
        }
    )
    assert res_high.status_code == 422

# Test 5.5-D: Client questionId not matching indexed session question returns 422
def test_stage5_5_d_client_question_id_mismatch_rejected(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sess_id = _create_test_session(sync_db, user_a, [SJT_IDS[0]])
    other_sjt_oid = ObjectId(SJT_IDS[1])
    doc_other = sync_db["questions"].find_one({"_id": other_sjt_oid})

    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(other_sjt_oid),
            "question": doc_other["questionText"],
            "answer": doc_other["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res.status_code == 422
    err = res.json()
    assert "does not match the stored session questionId" in str(err)

# Test 5.5-E: Another candidate's session returns 403 Forbidden
def test_stage5_5_e_another_user_session_rejected(client, sync_db, user_tokens):
    headers_b = user_tokens["headers_b"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    res = client.post(
        "/api/result/evaluate",
        headers=headers_b,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res.status_code == 403

# Test 5.5-F: First valid submission is evaluated (200) and persisted to MongoDB
def test_stage5_5_f_first_valid_submission_persisted(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    res = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "Correct"
    assert data["score"] == 100

    persisted = sync_db["results"].find_one({"sessionId": sess_id, "userId": user_a, "questionIndex": 0})
    assert persisted is not None
    assert persisted["score"] == 100

# Test 5.5-G: Same-answer retry is idempotent (200) returning existing evaluation
def test_stage5_5_g_same_answer_retry_idempotent(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    # Submission 1
    res1 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res1.status_code == 200

    # Submission 2 (same answer)
    res2 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res2.status_code == 200
    data2 = res2.json()["data"]
    assert data2["score"] == 100
    assert data2["retryAllowed"] is False

    cnt = sync_db["results"].count_documents({"sessionId": sess_id, "userId": user_a, "questionIndex": 0})
    assert cnt == 1

# Test 5.5-H: Different-answer retry returns 409 Conflict without disclosing answer keys
def test_stage5_5_h_different_answer_retry_conflict_no_disclosure(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[1])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    correct_ans = doc["correctAnswer"]
    distractor = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()][0]
    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    # First attempt: distractor
    res1 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": distractor,
            "questionIndex": 0
        }
    )
    assert res1.status_code == 200

    # Second attempt: probing with different option -> 409 Conflict
    res2 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": correct_ans,
            "questionIndex": 0
        }
    )
    assert res2.status_code == 409
    err = res2.json()
    assert "Attempt already completed" in str(err)
    assert "correctAnswer" not in str(err)
    assert "explanation" not in str(err)
    assert "rubric" not in str(err)

# Test 5.5-I: Empty and invalid options return 422 and do not consume attempt
def test_stage5_5_i_empty_and_invalid_options_do_not_consume_attempt(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[2])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    # 1. Empty answer -> 422
    res_empty = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": "",
            "questionIndex": 0
        }
    )
    assert res_empty.status_code == 422

    # 2. Fabricated option -> 422
    res_inv = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": "Fabricated invalid option not in choices",
            "questionIndex": 0
        }
    )
    assert res_inv.status_code == 422

    # Attempt was not consumed -> count is 0
    assert sync_db["results"].count_documents({"sessionId": sess_id, "userId": user_a, "questionIndex": 0}) == 0

    # 3. Legitimate valid answer can still be submitted -> 200
    res_valid = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(sjt_oid),
            "question": doc["questionText"],
            "answer": doc["correctAnswer"],
            "questionIndex": 0
        }
    )
    assert res_valid.status_code == 200
    assert sync_db["results"].count_documents({"sessionId": sess_id, "userId": user_a, "questionIndex": 0}) == 1

# Test 5.5-J: Concurrent conflicting submissions against live MongoDB
@pytest.mark.asyncio
async def test_stage5_5_j_concurrent_conflicting_submissions_live_mongo(sync_db, user_tokens):
    user_a = user_tokens["user_a_id"]
    sjt_oid = ObjectId(SJT_IDS[3])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    correct_ans = doc["correctAnswer"]
    distractor = [opt for opt in doc["options"] if opt.strip().lower() != correct_ans.strip().lower()][0]

    sess_id = _create_test_session(sync_db, user_a, [str(sjt_oid)])

    task1 = asyncio.create_task(
        interview_service.evaluate_answer(
            user_id=user_a,
            payload={
                "sessionId": sess_id,
                "questionId": str(sjt_oid),
                "question": doc["questionText"],
                "answer": correct_ans,
                "questionIndex": 0
            }
        )
    )
    task2 = asyncio.create_task(
        interview_service.evaluate_answer(
            user_id=user_a,
            payload={
                "sessionId": sess_id,
                "questionId": str(sjt_oid),
                "question": doc["questionText"],
                "answer": distractor,
                "questionIndex": 0
            }
        )
    )

    results = await asyncio.gather(task1, task2, return_exceptions=True)
    successes = [r for r in results if isinstance(r, dict)]
    conflicts = [r for r in results if isinstance(r, SJTAttemptConflictError)]

    assert len(successes) == 1
    assert len(conflicts) == 1
    assert sync_db["results"].count_documents({"sessionId": sess_id, "userId": user_a, "questionIndex": 0}) == 1

# Test 5.5-K: Valid open-ended answer retains iterative update behavior (200)
def test_stage5_5_k_open_ended_retains_iterative_update(client, sync_db, user_tokens):
    headers = user_tokens["headers_a"]
    user_a = user_tokens["user_a_id"]
    beh_oid = ObjectId(BEHAVIORAL_IDS[0])
    doc = sync_db["questions"].find_one({"_id": beh_oid})

    sess_id = _create_test_session(sync_db, user_a, [str(beh_oid)])

    # First attempt
    res1 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(beh_oid),
            "question": doc["questionText"],
            "answer": "In my previous project, we faced a major deployment pipeline failure because of unpinned dependencies. I analyzed logs, rolled back, and added lockfiles.",
            "questionIndex": 0
        }
    )
    assert res1.status_code == 200

    # Second iterative attempt with richer answer
    res2 = client.post(
        "/api/result/evaluate",
        headers=headers,
        json={
            "sessionId": sess_id,
            "questionId": str(beh_oid),
            "question": doc["questionText"],
            "answer": "In our distributed Kubernetes cluster, a cascading outage occurred due to connection pool exhaustion. I coordinated incident triage, restored traffic in 15 minutes, and implemented circuit breakers.",
            "questionIndex": 0
        }
    )
    assert res2.status_code == 200
    # Iterative update updates existing record without 409
    cnt = sync_db["results"].count_documents({"sessionId": sess_id, "userId": user_a, "questionIndex": 0})
    assert cnt == 1

# Test 5.5-L: Index verification detects missing or incompatible index definitions
@pytest.mark.asyncio
async def test_stage5_5_l_index_verification_detects_incompatible_or_missing_index():
    from unittest.mock import MagicMock

    # 1. Mock db with no index -> creates index
    mock_db = MagicMock()
    mock_db.name = "interview_ai_test"
    mock_list_indexes = MagicMock()
    mock_list_indexes.to_list = AsyncMock(return_value=[])
    mock_db["results"].list_indexes.return_value = mock_list_indexes
    mock_db["results"].create_index = AsyncMock(return_value="uniq_results_user_session_qidx")
    mock_cursor = MagicMock()
    mock_cursor.to_list = AsyncMock(return_value=[])
    mock_db["results"].aggregate.return_value = mock_cursor

    res = await verify_or_create_results_unique_index(mock_db)
    assert res["status"] in ["created_and_active", "verified"]

    # 2. Mock incompatible index -> detects incompatible status
    mock_db_incompat = MagicMock()
    mock_db_incompat.name = "interview_ai_test"
    mock_incompat_cursor = MagicMock()
    mock_incompat_cursor.to_list = AsyncMock(return_value=[{
        "name": "uniq_results_user_session_qidx",
        "key": [("userId", 1)],
        "unique": False
    }])
    mock_db_incompat["results"].list_indexes.return_value = mock_incompat_cursor
    res_incompat = await verify_or_create_results_unique_index(mock_db_incompat)
    assert res_incompat["status"] == "incompatible_definition"

# Test 5.5-M: Duplicate preflight is read-only and does not delete/modify records
@pytest.mark.asyncio
async def test_stage5_5_m_duplicate_preflight_is_readonly(sync_db):
    db = get_database()

    count_before = await db["results"].count_documents({})
    dup_groups = await check_results_duplicates(db)
    count_after = await db["results"].count_documents({})

    assert count_before == count_after
    assert isinstance(dup_groups, list)



