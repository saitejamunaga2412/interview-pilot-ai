import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os
import subprocess
import asyncio
import pytest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch
from starlette.testclient import TestClient
from pymongo import MongoClient
from bson import ObjectId

from main import app
from core.config import settings
from core.database import (
    get_database,
    verify_or_create_results_unique_index,
    is_results_unique_index_valid,
    DB_INDEX_STATES,
    is_local_loopback_uri
)
from core.security import create_access_token
from services_py.interview_service import interview_service, SJTIndexUnavailableError

SJT_IDS = [
    "6a5b538ca8910d300a01a3b5",
    "6a5b538ca8910d300a01a3b6",
    "6a5b538ca8910d300a01a3b7",
    "6a5b538ca8910d300a01a3bb"
]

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
    token_a = create_access_token({"id": u_a_id})
    return {
        "user_a_id": u_a_id,
        "token_a": token_a,
        "headers_a": {"Authorization": f"Bearer {token_a}"}
    }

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

# =============================================================================
# STAGE 5.5.1: RUNTIME INDEX ENVIRONMENT GUARD & FAIL-CLOSED ENFORCEMENT TESTS
# =============================================================================

# Test A: Exact index already exists: verification succeeds without modification
@pytest.mark.asyncio
async def test_case_a_exact_index_exists_verification_succeeds_without_modification():
    mock_db = MagicMock()
    mock_db.name = "interview_ai"
    mock_cursor = MagicMock()
    mock_cursor.to_list = AsyncMock(return_value=[{
        "name": "uniq_results_user_session_qidx",
        "key": {"userId": 1, "sessionId": 1, "questionIndex": 1},
        "unique": True,
        "partialFilterExpression": {"sessionId": {"$type": "string"}, "questionIndex": {"$type": "number"}}
    }])
    mock_db["results"].list_indexes.return_value = mock_cursor
    mock_db["results"].create_index = AsyncMock()

    res = await verify_or_create_results_unique_index(mock_db, mongo_uri="mongodb://127.0.0.1:27017")
    assert res["valid"] is True
    assert res["status"] == "active_and_verified"
    mock_db["results"].create_index.assert_not_called()

# Test B: interview_ai_test on loopback, missing index, zero duplicates: automatic creation succeeds
@pytest.mark.asyncio
async def test_case_b_interview_ai_test_loopback_missing_index_creation_succeeds():
    mock_db = MagicMock()
    mock_db.name = "interview_ai_test"
    mock_cursor = MagicMock()
    mock_cursor.to_list = AsyncMock(return_value=[])  # Missing index
    mock_db["results"].list_indexes.return_value = mock_cursor

    mock_agg_cursor = MagicMock()
    mock_agg_cursor.to_list = AsyncMock(return_value=[])  # Zero duplicates
    mock_db["results"].aggregate.return_value = mock_agg_cursor
    mock_db["results"].create_index = AsyncMock(return_value="uniq_results_user_session_qidx")

    res = await verify_or_create_results_unique_index(mock_db, mongo_uri="mongodb://127.0.0.1:27017")
    assert res["valid"] is True
    assert res["status"] == "created_and_active"
    mock_db["results"].create_index.assert_called_once()

# Test C: interview_ai with a missing index: no index creation occurs
@pytest.mark.asyncio
async def test_case_c_interview_ai_missing_index_no_creation():
    mock_db = MagicMock()
    mock_db.name = "interview_ai"
    mock_cursor = MagicMock()
    mock_cursor.to_list = AsyncMock(return_value=[])  # Missing index
    mock_db["results"].list_indexes.return_value = mock_cursor
    mock_db["results"].create_index = AsyncMock()

    res = await verify_or_create_results_unique_index(mock_db, mongo_uri="mongodb://127.0.0.1:27017")
    assert res["valid"] is False
    assert res["status"] == "missing_protected_dev_db"
    mock_db["results"].create_index.assert_not_called()

# Test D: Any other database name with a missing index: no automatic index creation occurs
@pytest.mark.asyncio
async def test_case_d_other_database_name_missing_index_no_creation():
    for other_name in ["production_db", "interview_ai_prod", "staging_db", "company_portal"]:
        mock_db = MagicMock()
        mock_db.name = other_name
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db["results"].list_indexes.return_value = mock_cursor
        mock_db["results"].create_index = AsyncMock()

        res = await verify_or_create_results_unique_index(mock_db, mongo_uri="mongodb://127.0.0.1:27017")
        assert res["valid"] is False
        assert res["status"] == "missing_refused_non_test_db"
        mock_db["results"].create_index.assert_not_called()

# Test E: Remote MongoDB URI: automatic index creation is refused
@pytest.mark.asyncio
async def test_case_e_remote_mongodb_uri_creation_refused():
    remote_uris = [
        "mongodb+srv://user:pass@cluster0.abc.mongodb.net/interview_ai_test?retryWrites=true&w=majority",
        "mongodb://db.staging.internal:27017/interview_ai_test",
        "mongodb://192.168.1.100:27017/interview_ai_test",
        "mongodb://10.0.0.5:27017/interview_ai_test",
    ]
    for remote_uri in remote_uris:
        mock_db = MagicMock()
        mock_db.name = "interview_ai_test"
        mock_cursor = MagicMock()
        mock_cursor.to_list = AsyncMock(return_value=[])
        mock_db["results"].list_indexes.return_value = mock_cursor
        mock_db["results"].create_index = AsyncMock()

        res = await verify_or_create_results_unique_index(mock_db, mongo_uri=remote_uri)
        assert res["valid"] is False
        assert res["status"] == "missing_refused_remote_host"
        mock_db["results"].create_index.assert_not_called()

# Test F: Incompatible existing index: state is marked unavailable and no replacement or deletion occurs
@pytest.mark.asyncio
async def test_case_f_incompatible_existing_index_marked_unavailable_no_deletion():
    mock_db = MagicMock()
    mock_db.name = "interview_ai_test"
    mock_cursor = MagicMock()
    mock_cursor.to_list = AsyncMock(return_value=[{
        "name": "uniq_results_user_session_qidx",
        "key": {"userId": 1},
        "unique": False
    }])
    mock_db["results"].list_indexes.return_value = mock_cursor
    mock_db["results"].drop_index = AsyncMock()
    mock_db["results"].create_index = AsyncMock()

    res = await verify_or_create_results_unique_index(mock_db, mongo_uri="mongodb://127.0.0.1:27017")
    assert res["valid"] is False
    assert res["status"] == "incompatible_definition"
    mock_db["results"].drop_index.assert_not_called()
    mock_db["results"].create_index.assert_not_called()

# Test G: Duplicate records: index creation is blocked without modifying records
@pytest.mark.asyncio
async def test_case_g_duplicate_records_blocks_creation_without_modifying_records():
    mock_db = MagicMock()
    mock_db.name = "interview_ai_test"
    mock_cursor = MagicMock()
    mock_cursor.to_list = AsyncMock(return_value=[])  # missing index
    mock_db["results"].list_indexes.return_value = mock_cursor

    mock_agg_cursor = MagicMock()
    mock_agg_cursor.to_list = AsyncMock(return_value=[{
        "_id": {"userId": "user1", "sessionId": "sess1", "questionIndex": 0},
        "count": 2,
        "docIds": ["doc1", "doc2"]
    }])
    mock_db["results"].aggregate.return_value = mock_agg_cursor
    mock_db["results"].create_index = AsyncMock()
    mock_db["results"].delete_one = AsyncMock()
    mock_db["results"].delete_many = AsyncMock()
    mock_db["results"].update_one = AsyncMock()
    mock_db["results"].update_many = AsyncMock()

    res = await verify_or_create_results_unique_index(mock_db, mongo_uri="mongodb://127.0.0.1:27017")
    assert res["valid"] is False
    assert res["status"] == "blocked_by_duplicates"
    mock_db["results"].create_index.assert_not_called()
    mock_db["results"].delete_one.assert_not_called()
    mock_db["results"].delete_many.assert_not_called()
    mock_db["results"].update_one.assert_not_called()
    mock_db["results"].update_many.assert_not_called()

# Test H: SJT request with a missing index: HTTP 503, no result persisted
def test_case_h_sjt_request_missing_index_returns_503(client, user_tokens, sync_db):
    headers = user_tokens["headers_a"]
    sjt_oid = ObjectId(SJT_IDS[0])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_tokens["user_a_id"], [str(sjt_oid)])

    count_before = sync_db["results"].count_documents({"sessionId": sess_id})

    with patch("services_py.interview_service.is_results_unique_index_valid", AsyncMock(return_value=False)):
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

    assert res.status_code == 503
    body = res.json()
    assert "temporarily unavailable" in str(body)
    assert "correctAnswer" not in str(body)
    assert doc["correctAnswer"] not in str(body)
    assert "explanation" not in str(body)
    assert "rubric" not in str(body)

    count_after = sync_db["results"].count_documents({"sessionId": sess_id})
    assert count_after == count_before

# Test I: SJT request with an incompatible index: HTTP 503, no result persisted
def test_case_i_sjt_request_incompatible_index_returns_503(client, user_tokens, sync_db):
    headers = user_tokens["headers_a"]
    sjt_oid = ObjectId(SJT_IDS[1])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_tokens["user_a_id"], [str(sjt_oid)])

    count_before = sync_db["results"].count_documents({"sessionId": sess_id})

    with patch("core.database.DB_INDEX_STATES", {"interview_ai_test": {"valid": False, "status": "incompatible_definition"}}):
        with patch("services_py.interview_service.is_results_unique_index_valid", AsyncMock(return_value=False)):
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

    assert res.status_code == 503
    body = res.json()
    assert "temporarily unavailable" in str(body)
    assert "correctAnswer" not in str(body)
    assert doc["correctAnswer"] not in str(body)

    count_after = sync_db["results"].count_documents({"sessionId": sess_id})
    assert count_after == count_before

# Test J: SJT request with a verified index: existing successful evaluation behavior remains intact
def test_case_j_sjt_request_verified_index_successful_evaluation(client, user_tokens, sync_db):
    headers = user_tokens["headers_a"]
    sjt_oid = ObjectId(SJT_IDS[2])
    doc = sync_db["questions"].find_one({"_id": sjt_oid})
    sess_id = _create_test_session(sync_db, user_tokens["user_a_id"], [str(sjt_oid)])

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
    assert data["correctAnswer"] == doc["correctAnswer"]
    assert sync_db["results"].count_documents({"sessionId": sess_id, "userId": user_tokens["user_a_id"], "questionIndex": 0}) == 1

# Test K: Open-ended evaluation remains iterative and works independently of SJT index availability
def test_case_k_open_ended_works_independently_of_sjt_index(client, user_tokens, sync_db):
    headers = user_tokens["headers_a"]
    beh_oid = ObjectId("6a5a8e28a8910d300a01a38e")
    doc = sync_db["questions"].find_one({"_id": beh_oid})
    sess_id = _create_test_session(sync_db, user_tokens["user_a_id"], [str(beh_oid)])

    # Even if SJT index is completely unavailable (mocked False), open-ended evaluation succeeds
    with patch("services_py.interview_service.is_results_unique_index_valid", AsyncMock(return_value=False)):
        res1 = client.post(
            "/api/result/evaluate",
            headers=headers,
            json={
                "sessionId": sess_id,
                "questionId": str(beh_oid),
                "question": doc["questionText"],
                "answer": "In our project we experienced a memory leak in Node.js due to unhandled event listeners. I profiled heap snapshots and fixed cleanup logic.",
                "questionIndex": 0
            }
        )
        assert res1.status_code == 200
        assert res1.json()["data"]["attemptStatus"] == "Attempted"

        # Iterative update attempt
        res2 = client.post(
            "/api/result/evaluate",
            headers=headers,
            json={
                "sessionId": sess_id,
                "questionId": str(beh_oid),
                "question": doc["questionText"],
                "answer": "In our distributed service, we discovered connection pool exhaustion causing 504 timeouts. I analyzed queries, increased pool size, and deployed circuit breakers.",
                "questionIndex": 0
            }
        )
        assert res2.status_code == 200
        assert sync_db["results"].count_documents({"sessionId": sess_id, "userId": user_tokens["user_a_id"], "questionIndex": 0}) == 1

# Test L: Index state for one database cannot incorrectly mark another database as protected
@pytest.mark.asyncio
async def test_case_l_database_state_isolation():
    # DB 1: interview_ai_test has valid index
    mock_test_db = MagicMock()
    mock_test_db.name = "interview_ai_test"
    mock_cursor1 = MagicMock()
    mock_cursor1.to_list = AsyncMock(return_value=[{
        "name": "uniq_results_user_session_qidx",
        "key": {"userId": 1, "sessionId": 1, "questionIndex": 1},
        "unique": True,
        "partialFilterExpression": {"sessionId": {"$type": "string"}, "questionIndex": {"$type": "number"}}
    }])
    mock_test_db["results"].list_indexes.return_value = mock_cursor1
    await verify_or_create_results_unique_index(mock_test_db, mongo_uri="mongodb://127.0.0.1:27017")
    assert DB_INDEX_STATES["interview_ai_test"]["valid"] is True

    # DB 2: other_db is missing index
    mock_other_db = MagicMock()
    mock_other_db.name = "staging_interview_db"
    mock_cursor2 = MagicMock()
    mock_cursor2.to_list = AsyncMock(return_value=[])
    mock_other_db["results"].list_indexes.return_value = mock_cursor2
    mock_other_db["results"].create_index = AsyncMock()
    await verify_or_create_results_unique_index(mock_other_db, mongo_uri="mongodb://127.0.0.1:27017")

    # Verify that other_db is NOT marked valid despite interview_ai_test being valid
    assert DB_INDEX_STATES["staging_interview_db"]["valid"] is False
    assert DB_INDEX_STATES["interview_ai_test"]["valid"] is True

# Test M: Migration utility refuses --apply for any database except interview_ai_test
def test_case_m_migration_utility_refuses_non_test_dbs():
    # Test with interview_ai
    res_dev = subprocess.run(
        [sys.executable, "backend/scripts/verify_index_migration.py", "--apply", "--db", "interview_ai"],
        capture_output=True,
        text=True
    )
    assert res_dev.returncode == 1
    assert "SECURITY REFUSAL" in res_dev.stdout or "forbidden" in res_dev.stdout

    # Test with random other database
    res_other = subprocess.run(
        [sys.executable, "backend/scripts/verify_index_migration.py", "--apply", "--db", "production_app"],
        capture_output=True,
        text=True
    )
    assert res_other.returncode == 1
    assert "SECURITY REFUSAL" in res_other.stdout or "forbidden" in res_other.stdout

# Test N: Migration utility refuses remote hosts, even when --apply and interview_ai_test are supplied
def test_case_n_migration_utility_refuses_remote_hosts():
    env_remote = os.environ.copy()
    env_remote["MONGO_URI"] = "mongodb+srv://admin:pass@cluster0.abc.mongodb.net/interview_ai_test"

    res = subprocess.run(
        [sys.executable, "backend/scripts/verify_index_migration.py", "--apply", "--db", "interview_ai_test"],
        capture_output=True,
        text=True,
        env=env_remote
    )
    assert res.returncode == 1
    assert "SECURITY" in res.stdout or "not local loopback" in res.stdout

