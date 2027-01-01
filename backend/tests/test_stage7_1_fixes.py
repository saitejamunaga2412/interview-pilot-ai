import io
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

from main import app
from core.config import settings
from core.database import get_database, to_object_id
from services_py.judge0_service import judge0_service
from services_py.coding_service import coding_service
from services_py.assessment_service import simulation_service

from pymongo import MongoClient
from core.security import create_access_token

ID_SLIDING_WINDOW = "6a8b006899920ee9b17f74b7"
ID_TWO_POINTERS = "6a8b006899920ee9b17f74bc"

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
def user_tokens(sync_db):
    u_a_id = "6a240f93ad13b23e263211aa"
    u_b_id = "6a59367a0dec87aefb27a4b5"
    token_a = create_access_token({"id": u_a_id})
    token_b = create_access_token({"id": u_b_id})

    # Ensure synthetic users exist in test db
    for uid, email in [(u_a_id, "user_a@interviewpilot.io"), (u_b_id, "user_b@interviewpilot.io")]:
        sync_db["users"].update_one(
            {"_id": to_object_id(uid)},
            {"$set": {"email": email, "name": f"User {uid[:4]}", "status": "active"}},
            upsert=True
        )

    return {
        "user_a_id": u_a_id,
        "user_a_token": token_a,
        "user_b_id": u_b_id,
        "user_b_token": token_b
    }

# -----------------------------------------------------------------------------
# 1. Code execution without Judge0 & when Judge0 is configured
# -----------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_code_execution_when_judge0_unconfigured(user_tokens, sync_db):
    """Proves that when Judge0 is unconfigured, system returns Execution Unavailable and never reports Wrong Answer."""
    token_a = user_tokens["user_a_token"]
    user_a_id = user_tokens["user_a_id"]

    # Clear mistakes before run
    sync_db["mistakes"].delete_many({"userId": user_a_id})

    with patch.object(judge0_service, "base_url", ""):
        assert not judge0_service.is_configured
        res = await coding_service.execute_code(user_a_id, {
            "problemId": ID_SLIDING_WINDOW,
            "code": "def max_sub_array_of_size_k(k, arr):\n    return 9",
            "language": "python"
        })

        assert res["status"] == "Execution Unavailable"
        assert res["executionResult"]["status"] == "Execution Unavailable"
        assert res["executionResult"]["passedCount"] == 0
        assert res["executionResult"]["failedCount"] == 0
        assert "not configured" in res["executionResult"]["stderr"].lower()
        # Verify no fake output
        assert res["executionResult"]["stdout"] is None

        # Verify NO mistake was recorded in database because code was not actually executed
        mistake = sync_db["mistakes"].find_one({"userId": user_a_id, "domain": "Coding"})
        assert mistake is None

@pytest.mark.asyncio
async def test_code_execution_statuses_distinguished():
    """Proves that Wrong Answer, Compilation Error, Runtime Error, and Accepted are properly distinguished."""
    async def mock_compile_error(code, lang, stdin):
        return {
            "status": "Compilation Error",
            "statusId": 6,
            "stdout": None,
            "stderr": "syntax error: unexpected token",
            "compile_output": "syntax error: unexpected token",
            "time": "0.01",
            "memory": 1024
        }

    with patch.object(judge0_service, "execute", side_effect=mock_compile_error):
        res = await coding_service.execute_code("user_test", {
            "problemId": ID_SLIDING_WINDOW,
            "code": "invalid syntax code",
            "language": "python"
        })
        assert res["status"] == "Compilation Error"
        assert res["executionResult"]["passedCount"] == 0

    async def mock_runtime_error(code, lang, stdin):
        return {
            "status": "Runtime Error (NZEC)",
            "statusId": 11,
            "stdout": None,
            "stderr": "ZeroDivisionError: division by zero",
            "compile_output": None,
            "time": "0.01",
            "memory": 1024
        }

    with patch.object(judge0_service, "execute", side_effect=mock_runtime_error):
        res = await coding_service.execute_code("user_test", {
            "problemId": ID_SLIDING_WINDOW,
            "code": "1 / 0",
            "language": "python"
        })
        assert "Runtime Error" in res["status"]

    async def mock_wrong_answer(code, lang, stdin):
        return {
            "status": "Accepted",
            "statusId": 3,
            "stdout": "99999",  # Does not match expected output 9
            "stderr": None,
            "compile_output": None,
            "time": "0.01",
            "memory": 1024
        }

    with patch.object(judge0_service, "execute", side_effect=mock_wrong_answer):
        res = await coding_service.execute_code("user_test", {
            "problemId": ID_SLIDING_WINDOW,
            "code": "return 99999",
            "language": "python"
        })
        assert res["status"] == "Wrong Answer"

@pytest.mark.asyncio
async def test_supported_languages_resolution():
    """Tests language resolution for Python, Java, JavaScript, and C++."""
    assert judge0_service.resolve_language_id("python") == 71
    assert judge0_service.resolve_language_id("javascript") == 63
    assert judge0_service.resolve_language_id("java") == 62
    assert judge0_service.resolve_language_id("cpp") == 54
    assert judge0_service.resolve_language_id("c++") == 54

# -----------------------------------------------------------------------------
# 2. Exam simulation start, submit, results, history
# -----------------------------------------------------------------------------
def test_exam_simulation_complete_flow(client, user_tokens, sync_db):
    """Tests starting, answering, submitting, scoring, and viewing simulation history."""
    token = user_tokens["user_a_token"]
    user_id = user_tokens["user_a_id"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Start simulation
    start_resp = client.post("/api/simulation/start", json={"patternId": "tcs-nqt-fresher-v1"}, headers=headers)
    assert start_resp.status_code == 200
    start_data = start_resp.json()
    assert start_data["success"] is True
    sim = start_data["data"]
    sim_id = sim["simulationId"]
    assert len(sim["sections"]) >= 1
    sec1 = sim["sections"][0]
    assert len(sec1["questions"]) >= 1
    # Ensure answer secrecy: questions must NOT expose correctAnswer to client
    for q in sec1["questions"]:
        assert "correctAnswer" not in q

    # 2. Submit answers
    test_q = sec1["questions"][0]
    answers_payload = [
        {
            "questionId": test_q["_id"],
            "selectedAnswer": test_q["options"][0] if test_q.get("options") else "Option A",
            "timeSpentSeconds": 35,
            "sectionIndex": 0
        }
    ]

    submit_resp = client.post("/api/simulation/submit", json={
        "patternId": "tcs-nqt-fresher-v1",
        "simulationId": sim_id,
        "answers": answers_payload
    }, headers=headers)
    assert submit_resp.status_code == 200
    sub_data = submit_resp.json()
    assert sub_data["success"] is True
    eval_rep = sub_data["data"]

    # Verify score calculation & breakdown
    assert "percentageScore" in eval_rep
    assert "accuracy" in eval_rep
    assert "sectionBreakdown" in eval_rep
    assert "speedRating" in eval_rep
    assert len(eval_rep["sectionBreakdown"]) >= 1

    # 3. View simulation history
    hist_resp = client.get("/api/simulation/history", headers=headers)
    assert hist_resp.status_code == 200
    hist_data = hist_resp.json()
    assert hist_data["success"] is True
    history_items = hist_data["data"]
    assert len(history_items) >= 1
    assert any(h["_id"] == sim_id or h.get("simulationId") == sim_id for h in history_items)

# -----------------------------------------------------------------------------
# 3. Bookmarks check, toggle, listing, and user isolation
# -----------------------------------------------------------------------------
def test_bookmarks_flow_and_user_isolation(client, user_tokens, sync_db):
    """Tests adding, checking, toggling, and user isolation of bookmarks."""
    token_a = user_tokens["user_a_token"]
    user_a_id = user_tokens["user_a_id"]
    token_b = user_tokens["user_b_token"]
    user_b_id = user_tokens["user_b_id"]

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Clean previous bookmarks
    sync_db["bookmarks"].delete_many({"userId": {"$in": [user_a_id, user_b_id]}})

    # 1. Check initially: not bookmarked
    check_resp = client.get(f"/api/user-actions/bookmarks/check?entityId={ID_SLIDING_WINDOW}&entityType=Problem", headers=headers_a)
    assert check_resp.status_code == 200
    assert check_resp.json()["bookmarked"] is False

    # 2. Toggle bookmark (Add)
    add_resp = client.post("/api/user-actions/bookmarks/toggle", json={
        "entityId": ID_SLIDING_WINDOW,
        "entityType": "Problem",
        "title": "Sliding Window",
        "url": f"/arena/{ID_SLIDING_WINDOW}"
    }, headers=headers_a)
    assert add_resp.status_code == 200
    assert add_resp.json()["bookmarked"] is True

    # 3. Check again: now bookmarked
    check_again = client.get(f"/api/user-actions/bookmarks/check?entityId={ID_SLIDING_WINDOW}&entityType=Problem", headers=headers_a)
    assert check_again.status_code == 200
    assert check_again.json()["bookmarked"] is True

    # 4. User B cannot see User A's bookmark (User isolation)
    check_b = client.get(f"/api/user-actions/bookmarks/check?entityId={ID_SLIDING_WINDOW}&entityType=Problem", headers=headers_b)
    assert check_b.status_code == 200
    assert check_b.json()["bookmarked"] is False

    list_b = client.get("/api/user-actions/bookmarks", headers=headers_b)
    assert len(list_b.json()["data"]) == 0

    # 5. Toggle bookmark again (Remove)
    rem_resp = client.post("/api/user-actions/bookmarks/toggle", json={
        "entityId": ID_SLIDING_WINDOW
    }, headers=headers_a)
    assert rem_resp.status_code == 200
    assert rem_resp.json()["bookmarked"] is False

    # 6. Verify removed
    final_check = client.get(f"/api/user-actions/bookmarks/check?entityId={ID_SLIDING_WINDOW}", headers=headers_a)
    assert final_check.json()["bookmarked"] is False

# -----------------------------------------------------------------------------
# 4. Profile photo & resume upload multipart validation
# -----------------------------------------------------------------------------
def test_profile_photo_and_resume_uploads(client, user_tokens):
    """Tests multipart uploads using 'photo', 'resume', and 'file' field names with validations."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Minimal valid 1x1 PNG image bytes for testing
    valid_png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\xc9\xfe\x92\xef\x00\x00\x00\x00IEND\xaeB`\x82"
    
    # Minimal valid 1-page PDF document bytes for testing
    valid_pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\n"
        b"xref\n0 4\n0000000000 65535 f \n0000000010 00000 n \n0000000060 00000 n \n0000000118 00000 n \n"
        b"trailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n190\n%%EOF\n"
    )

    # 1. Upload photo with field name 'photo'
    synthetic_image = io.BytesIO(valid_png_bytes)
    resp_photo = client.post(
        "/api/profile/upload-photo",
        files={"photo": ("avatar.png", synthetic_image, "image/png")},
        headers=headers
    )
    assert resp_photo.status_code == 200
    assert resp_photo.json()["success"] is True
    assert "profilePhoto" in resp_photo.json()["data"]

    # 2. Upload photo with field name 'file'
    synthetic_image2 = io.BytesIO(valid_png_bytes)
    resp_photo2 = client.post(
        "/api/profile/upload-photo",
        files={"file": ("avatar.png", synthetic_image2, "image/png")},
        headers=headers
    )
    assert resp_photo2.status_code == 200
    assert resp_photo2.json()["success"] is True

    # 3. Reject invalid photo type
    bad_file = io.BytesIO(b"<html>not an image</html>")
    resp_bad_photo = client.post(
        "/api/profile/upload-photo",
        files={"photo": ("bad.html", bad_file, "text/html")},
        headers=headers
    )
    assert resp_bad_photo.status_code == 400

    # 4. Upload resume with field name 'resume'
    synthetic_pdf = io.BytesIO(valid_pdf_bytes)
    resp_resume = client.post(
        "/api/profile/upload-resume",
        files={"resume": ("resume.pdf", synthetic_pdf, "application/pdf")},
        headers=headers
    )
    assert resp_resume.status_code == 200
    assert resp_resume.json()["success"] is True

    # 5. Upload resume with field name 'file'
    synthetic_pdf2 = io.BytesIO(valid_pdf_bytes)
    resp_resume2 = client.post(
        "/api/profile/upload-resume",
        files={"file": ("resume.pdf", synthetic_pdf2, "application/pdf")},
        headers=headers
    )
    assert resp_resume2.status_code == 200
    assert resp_resume2.json()["success"] is True

    # 6. Reject invalid resume type
    resp_bad_resume = client.post(
        "/api/profile/upload-resume",
        files={"resume": ("resume.exe", io.BytesIO(b"MZ..."), "application/x-msdownload")},
        headers=headers
    )
    assert resp_bad_resume.status_code == 400

    # 7. Unauthenticated upload fails
    resp_unauth = client.post("/api/profile/upload-photo", files={"photo": ("a.png", io.BytesIO(b"png"), "image/png")})
    assert resp_unauth.status_code == 401

# -----------------------------------------------------------------------------
# 5. Career assessment trigger endpoint
# -----------------------------------------------------------------------------
def test_career_assessment_trigger(client, user_tokens):
    """Tests triggering career diagnostic assessment calculation."""
    token = user_tokens["user_a_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post("/api/career-intelligence/assessment/trigger", json={}, headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "readiness" in data["data"]
    assert "overallReadiness" in data["data"]["readiness"]
    assert "dailyPlan" in data["data"]

    # Unauthorized access fails
    resp_anon = client.post("/api/career-intelligence/assessment/trigger", json={})
    assert resp_anon.status_code == 401
