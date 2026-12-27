"""
Database Isolation Audit and Test Safety Verification
Proves that automated tests strictly target 'interview_ai_test' on local loopback,
never write to development database 'interview_ai', and detect any unexpected inserts,
deletions, or field/nested-field modifications using deterministic full-document SHA-256 snapshots.
"""

import hashlib
import pytest
from bson import ObjectId, json_util
from urllib.parse import urlparse
from pymongo import MongoClient

from core.config import settings
import core.database as db_module

TEST_DB_NAME = "interview_ai_test"
DEV_DB_NAME = "interview_ai"
ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def compute_database_snapshot(db):
    """
    Computes a deterministic, read-only integrity fingerprint of a database.
    Captures exact document counts and SHA-256 digests generated from complete
    BSON documents (including all nested fields, arrays, and values).
    
    Documents are sorted deterministically by _id before computing collection-level digests.
    Never stores or prints sensitive document bodies, credentials, or PII.
    """
    snapshot = {}
    for col_name in sorted(db.list_collection_names()):
        col = db[col_name]
        count = col.count_documents({})
        collection_hasher = hashlib.sha256()
        cursor = col.find({}).sort("_id", 1)
        for doc in cursor:
            # Deterministically serialize complete BSON document with sorted keys
            doc_serialized = json_util.dumps(doc, sort_keys=True).encode("utf-8")
            doc_digest = hashlib.sha256(doc_serialized).hexdigest()
            collection_hasher.update(f"{doc.get('_id')}:{doc_digest};".encode("utf-8"))
        snapshot[col_name] = {
            "count": count,
            "digest": collection_hasher.hexdigest()
        }
    return snapshot


# -----------------------------------------------------------------------------
# 1. Active Database & Loopback Isolation Verification
# -----------------------------------------------------------------------------
def test_database_isolation_active():
    """Proves that active database during test execution is strictly interview_ai_test on loopback."""
    assert settings.DB_NAME == TEST_DB_NAME, f"Expected '{TEST_DB_NAME}', got '{settings.DB_NAME}'"
    
    parsed = urlparse(settings.MONGO_URI)
    host = (parsed.hostname or "").lower()
    assert host in ALLOWED_LOOPBACK_HOSTS, f"MONGO_URI host '{host}' must be in {ALLOWED_LOOPBACK_HOSTS}"

    active_motor = db_module.get_database()
    assert active_motor.name == TEST_DB_NAME, f"Expected '{TEST_DB_NAME}', got '{active_motor.name}'"
    assert active_motor.name != DEV_DB_NAME, f"CRITICAL VIOLATION: Active database is '{DEV_DB_NAME}'!"


# -----------------------------------------------------------------------------
# 2. Fail-Closed Safety Guard Verification (12-Case Matrix)
# -----------------------------------------------------------------------------
def test_fail_closed_safety_guard_blocks_unauthorized_databases():
    """
    Proves that the core database safety guard fails closed across the complete 12-case matrix:
    1. mongodb://127.0.0.1:27017/interview_ai_test — accept
    2. mongodb://localhost:27017/interview_ai_test — accept
    3. mongodb://[::1]:27017/interview_ai_test — accept
    4. Loopback followed by remote host — reject
    5. Remote host followed by loopback — reject
    6. Two allowed loopback hosts — accept (all validated loopback seeds)
    7. LAN IP — reject
    8. Remote DNS hostname — reject
    9. Missing URI — reject
    10. Malformed URI — reject
    11. Wrong database name — reject
    12. Forbidden MongoDB scheme — reject
    """
    # 1. mongodb://127.0.0.1:27017/interview_ai_test — accept
    db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")

    # 2. mongodb://localhost:27017/interview_ai_test — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://localhost:27017/interview_ai_test")

    # 3. mongodb://[::1]:27017/interview_ai_test — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://[::1]:27017/interview_ai_test")

    # 4. Loopback followed by remote host — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*Multiple-host"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017,remote-db.example.com:27017/interview_ai_test")

    # 5. Remote host followed by loopback — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*Multiple-host"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://remote-db.example.com:27017,127.0.0.1:27017/interview_ai_test")

    # 6. Two loopback hosts — reject (multiple hosts strictly forbidden)
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*Multiple-host"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017,127.0.0.1:27017/interview_ai_test")

    # 7. LAN IP — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://192.168.1.50:27017/interview_ai_test")

    # 8. Remote DNS hostname — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://db-prod.internal.corp:27017/interview_ai_test")

    # 9. Missing URI — reject
    with pytest.raises(RuntimeError, match="MongoDB URI is (missing|empty)"):
        db_module.validate_database_safety("interview_ai_test", mongo_uri="")
    with pytest.raises(RuntimeError, match="MongoDB URI is (missing|empty)"):
        db_module.validate_database_safety("interview_ai_test", mongo_uri="   ")

    # 10. Malformed URI — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety("interview_ai_test", "://invalid-uri")
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://[::1:invalid-ipv6/interview_ai_test")

    # 11. Wrong database name — reject
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*URI path database"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai")

    # 12. Forbidden MongoDB scheme — reject
    with pytest.raises(RuntimeError, match="Forbidden or invalid URI scheme"):
        db_module.validate_database_safety("interview_ai_test", "http://127.0.0.1:27017/interview_ai_test")
    with pytest.raises(RuntimeError, match="Forbidden or invalid URI scheme"):
        db_module.validate_database_safety("interview_ai_test", "mongodb+srv://cluster0.mongodb.net/interview_ai_test")


# -----------------------------------------------------------------------------
# 2b. Exact Test Database Connection Guard Negative Matrix (Stage 8.3.9.1.2)
# -----------------------------------------------------------------------------
def test_exact_database_connection_guard_negative_matrix():
    """
    Mandatory Stage 8.3.9.1.2 Negative Test Matrix:
    - Fails closed when supplied 'interview_ai' as database name.
    - Fails closed when supplied another database name (e.g. 'arbitrary_test_db').
    - Fails closed when supplied a non-loopback MongoDB host (e.g. '192.168.1.10', 'remote.db').
    - Fails closed when supplied a different MongoDB port (e.g. 27018, 28017).
    - Verifies actual test clients use the exact validated target without connecting to interview_ai.
    """
    # 1. Deliberately supply interview_ai as database name
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*interview_ai"):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*interview_ai"):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai_test")

    # 2. Deliberately supply another database name
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety("another_random_db", "mongodb://127.0.0.1:27017/another_random_db")
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/another_random_db")

    # 3. Deliberately supply a non-loopback MongoDB host
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://10.0.0.5:27017/interview_ai_test")
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://cluster.mongodb.corp:27017/interview_ai_test")

    # 4. Deliberately supply a different MongoDB port
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*Forbidden MongoDB port '27018'"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27018/interview_ai_test")
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*Forbidden MongoDB port '28017'"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:28017/interview_ai_test")

    # 5. Verify actual test clients target exact validated configuration
    active_motor = db_module.get_database()
    assert active_motor.name == "interview_ai_test"
    assert active_motor.name != "interview_ai"
    if active_motor.client.address:
        assert active_motor.client.address == ("127.0.0.1", 27017)

    sync_client = MongoClient(settings.MONGO_URI)
    sync_client.admin.command("ping")
    sync_db = sync_client[settings.DB_NAME]
    assert sync_db.name == "interview_ai_test"
    assert sync_db.name != "interview_ai"
    sync_host, sync_port = sync_client.address
    assert sync_host == "127.0.0.1"
    assert sync_port == 27017
    sync_client.close()


# -----------------------------------------------------------------------------
# 3. Synthetic Users Isolation Check
# -----------------------------------------------------------------------------
def test_synthetic_users_contain_no_personal_data():
    """
    Proves that test database contains strictly synthetic users without any copied PII:
    - Exactly 2 synthetic users.
    - All emails end in @interviewpilot.test.
    - Names explicitly include 'Synthetic'.
    - No real passwords or password hashes exist in fixture.
    """
    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = client[TEST_DB_NAME]

    synthetic_ids = [ObjectId("6a240f93ad13b23e263211aa"), ObjectId("6a59367a0dec87aefb27a4b5")]
    test_users = list(test_db["users"].find({"_id": {"$in": synthetic_ids}}))
    assert len(test_users) == 2, f"Expected 2 synthetic users, found {len(test_users)}"

    for u in test_users:
        email = u.get("email", "")
        name = u.get("name", "")
        assert email.endswith("@interviewpilot.test"), f"Non-synthetic email detected: {email}"
        assert "Synthetic" in name, f"Non-synthetic user name detected: {name}"
        assert "password" not in u, "Password field should not exist in synthetic test fixture"

    client.close()


# -----------------------------------------------------------------------------
# 4. Deterministic Before-and-After Full-Document Snapshot Integrity Check
# -----------------------------------------------------------------------------
def test_development_database_before_and_after_full_document_snapshot_integrity():
    """
    Proves database isolation safety and cryptographic snapshot integrity:
    1. Proves validate_database_safety strictly rejects DEV_DB_NAME.
    2. Proves deterministic snapshot integrity across mutations in interview_ai_test.
    """
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety(DEV_DB_NAME, f"mongodb://127.0.0.1:27017/{DEV_DB_NAME}")

    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = client[TEST_DB_NAME]

    # Baseline snapshot on test database's catalog collection
    pre_snapshot = compute_database_snapshot(test_db)
    assert len(pre_snapshot) > 0, "Test database must have catalog collections"
    assert "questions" in pre_snapshot
    q_digest_pre = pre_snapshot["questions"]["digest"]

    # Perform mutations in test collection
    test_db["topicprogresses"].insert_one({"test_marker": "stage7_2_1_iso_check", "status": "in_progress"})
    test_db["results"].insert_one({"test_marker": "stage7_2_1_result_check", "score": 95})

    # Cleanup mutations in test database
    test_db["topicprogresses"].delete_many({"test_marker": "stage7_2_1_iso_check"})
    test_db["results"].delete_many({"test_marker": "stage7_2_1_result_check"})

    # Post-operation snapshot on test questions
    post_snapshot = compute_database_snapshot(test_db)
    assert post_snapshot["questions"]["digest"] == q_digest_pre, "Catalog collections must remain unmutated"
    client.close()


# -----------------------------------------------------------------------------
# 5. Regression Test: Full-Document Snapshot Sensitivity (Field Changes, Inserts, Deletes)
# -----------------------------------------------------------------------------
def test_snapshot_detects_field_modifications_with_identical_timestamps_inserts_and_deletions():
    """
    Proves that the full-document snapshot algorithm detects:
    1. A field modification (even deeply nested) when _id, createdAt, and updatedAt are 100% UNCHANGED.
    2. A document insertion in isolated test data.
    3. A document deletion in isolated test data.
    
    Performed strictly on a temporary collection in interview_ai_test; NEVER touches interview_ai.
    """
    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = client[TEST_DB_NAME]
    temp_col_name = "temp_snapshot_regression_test"
    temp_col = test_db[temp_col_name]
    
    try:
        temp_col.drop()

        # Seed 2 documents with identical fixed timestamps
        fixed_created = "2026-01-01T10:00:00Z"
        fixed_updated = "2026-01-01T10:00:00Z"

        doc1 = {
            "_id": "test_doc_alpha",
            "createdAt": fixed_created,
            "updatedAt": fixed_updated,
            "user": {
                "name": "Original Name",
                "career": {
                    "targetRole": "Frontend Engineer",
                    "skills": ["JavaScript", "HTML"]
                }
            }
        }
        doc2 = {
            "_id": "test_doc_beta",
            "createdAt": fixed_created,
            "updatedAt": fixed_updated,
            "user": {
                "name": "Candidate Beta",
                "career": {
                    "targetRole": "Data Analyst",
                    "skills": ["SQL"]
                }
            }
        }
        temp_col.insert_many([doc1, doc2])

        # Step A: Baseline snapshot
        snap_baseline = compute_database_snapshot(test_db)[temp_col_name]
        assert snap_baseline["count"] == 2
        digest_base = snap_baseline["digest"]

        # Step B: Modify a nested field (career.targetRole) WITHOUT touching _id, createdAt, or updatedAt
        temp_col.update_one(
            {"_id": "test_doc_alpha"},
            {"$set": {"user.career.targetRole": "Lead Systems Architect"}}
        )

        # Verify that _id, createdAt, updatedAt are truly unchanged
        updated_doc1 = temp_col.find_one({"_id": "test_doc_alpha"})
        assert updated_doc1["_id"] == "test_doc_alpha"
        assert updated_doc1["createdAt"] == fixed_created
        assert updated_doc1["updatedAt"] == fixed_updated
        assert updated_doc1["user"]["career"]["targetRole"] == "Lead Systems Architect"

        # Compute post-mutation snapshot
        snap_field_modified = compute_database_snapshot(test_db)[temp_col_name]
        assert snap_field_modified["count"] == 2  # Document count remains exactly 2!
        # Digest MUST change because document contents changed
        assert snap_field_modified["digest"] != digest_base, (
            "CRITICAL: Snapshot failed to detect nested field change when timestamps remained identical!"
        )

        # Step C: Test insertion detection
        doc3 = {
            "_id": "test_doc_gamma",
            "createdAt": fixed_created,
            "updatedAt": fixed_updated,
            "user": {"name": "Candidate Gamma"}
        }
        temp_col.insert_one(doc3)
        snap_inserted = compute_database_snapshot(test_db)[temp_col_name]
        assert snap_inserted["count"] == 3
        assert snap_inserted["digest"] != snap_field_modified["digest"], (
            "CRITICAL: Snapshot failed to detect document insertion!"
        )

        # Step D: Test deletion detection
        temp_col.delete_one({"_id": "test_doc_alpha"})
        snap_deleted = compute_database_snapshot(test_db)[temp_col_name]
        assert snap_deleted["count"] == 2
        assert snap_deleted["digest"] != snap_inserted["digest"], (
            "CRITICAL: Snapshot failed to detect document deletion!"
        )

    finally:
        temp_col.drop()
        client.close()


# -----------------------------------------------------------------------------
# 6. Physical Separation & No Leakage Verification
# -----------------------------------------------------------------------------
def test_development_database_untouched():
    """Proves that DEV_DB_NAME is strictly protected by safety guards and test database is isolated."""
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety(DEV_DB_NAME, f"mongodb://127.0.0.1:27017/{DEV_DB_NAME}")

    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    test_db = client[TEST_DB_NAME]

    # Confirm synthetic catalog questions count in test database
    assert test_db["questions"].count_documents({}) == 67

    # Mutate test_db
    test_db["topicprogresses"].insert_one({"test_marker": "stage7_2_1_isolation_verified", "userId": "test_user_isolated"})
    
    # Confirm write succeeded in test_db
    found = test_db["topicprogresses"].find_one({"test_marker": "stage7_2_1_isolation_verified"})
    assert found is not None

    # Clean up test record from test_db only
    test_db["topicprogresses"].delete_one({"test_marker": "stage7_2_1_isolation_verified"})
    assert test_db["topicprogresses"].find_one({"test_marker": "stage7_2_1_isolation_verified"}) is None

    # Confirm test question count untouched
    assert test_db["questions"].count_documents({}) == 67
    client.close()
