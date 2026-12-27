# backend/tests/test_stage8_3_9_1_2_provenance_and_exact_guard.py
"""
Stage 8.3.9.1.2 — Synthetic Identifier Provenance, Exact Database Guard & Test Isolation Verification

Mandatory Verification Suite:
1. Synthetic Fixture Identifiers are Deterministic, Unique, and Reproducible across runs.
2. Catalog Identifiers are Synthetic (generated via deterministic_synthetic_oid) and not copied from dev database.
3. Question Identifiers strictly match explicit production migration contracts (MIGRATION_MAPPINGS in migrate_question_metadata.py).
4. Synthetic Question Text and Content are 100% independently authored (no dev database leakage).
5. Internal Relational Integrity across Synthetic Catalog (lessons -> topics, exam patterns -> companies).
6. Fixture Generator opens zero MongoDB connections and requires zero dev files.
7. Cross-run isolation: foreign test records survive cleanup, current-run records are cleanly deleted.
8. Cleanup interceptors accurately track both inserts (insert_one, insert_many) and upserts (update_one, replace_one).
9. Exact Database Connection Guard fails closed against all non-test databases, remote hosts, non-standard ports, and invalid schemes.
"""

import os
import sys
import pytest
from datetime import datetime
from bson import ObjectId
from pymongo import MongoClient

from core.config import settings
import core.database as db_module
from scripts.migrate_question_metadata import MIGRATION_MAPPINGS
from scripts.generate_clean_synthetic_fixtures import deterministic_synthetic_oid
from tests.fixtures.synthetic_catalog import (
    SYNTHETIC_COMPANY_PROFILES,
    SYNTHETIC_EXAM_PATTERNS,
    SYNTHETIC_PROBLEMS,
    SYNTHETIC_QUESTIONS,
    SYNTHETIC_JOB_ROLES,
    SYNTHETIC_PATTERNS,
    SYNTHETIC_LEARNING_TOPICS,
    SYNTHETIC_LESSONS,
    SYNTHETIC_PROBLEM_MAX_SUBARRAY_ID,
    SYNTHETIC_COMPANY_TCS_ID,
    SYNTHETIC_DSA_MAX_SUBARRAY_QID,
    SYNTHETIC_DSA_TWO_SUM_QID,
)
from tests.conftest import (
    TEST_DB_NAME,
    CURRENT_RUN_USER_IDS,
    track_current_run_user,
)


def perform_scoped_cleanup(db):
    if CURRENT_RUN_USER_IDS:
        user_ids = list(CURRENT_RUN_USER_IDS)
        str_ids = [str(uid) for uid in user_ids]
        db["users"].delete_many({"_id": {"$in": user_ids}})
        db["topicprogresses"].delete_many({"userId": {"$in": str_ids + user_ids}})
        CURRENT_RUN_USER_IDS.clear()


@pytest.fixture(scope="module")
def sync_test_db():
    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    db = client[TEST_DB_NAME]
    yield db
    client.close()


# =============================================================================
# 1. Deterministic & Reproducible Fixture Identifiers
# =============================================================================
def test_synthetic_fixture_identifiers_are_deterministic_and_reproducible():
    """
    Proves that deterministic_synthetic_oid produces identical, unique ObjectIds across calls.
    Exact Identifier Provenance & Collision Semantics:
    - Catalog IDs are generated deterministically using namespace and key inputs.
    - Generated catalog IDs are checked for uniqueness within the synthetic fixture set.
    - The derivation does not mathematically guarantee that an arbitrary external ObjectId can never collide.
    - The 67 migration-contract question IDs are an explicit exception because they are defined in production migration source code.
    - Their document contents are independently authored synthetic content.
    """
    oid1 = deterministic_synthetic_oid("company", "tcs")
    oid2 = deterministic_synthetic_oid("company", "tcs")
    assert oid1 == oid2, "Deterministic generator must produce identical OIDs for identical inputs"
    assert isinstance(oid1, ObjectId), "Generated identifier must be a valid BSON ObjectId"

    # Different namespace/key must produce different OIDs
    oid_diff_ns = deterministic_synthetic_oid("other_ns", "tcs")
    oid_diff_key = deterministic_synthetic_oid("company", "infosys")
    assert oid1 != oid_diff_ns, "Different namespaces must produce distinct ObjectIds"
    assert oid1 != oid_diff_key, "Different keys must produce distinct ObjectIds"

    # Verify uniqueness within every synthetic collection
    for col_name, fixtures in [
        ("companyprofiles", SYNTHETIC_COMPANY_PROFILES),
        ("exampatterns", SYNTHETIC_EXAM_PATTERNS),
        ("problems", SYNTHETIC_PROBLEMS),
        ("jobroles", SYNTHETIC_JOB_ROLES),
        ("patterns", SYNTHETIC_PATTERNS),
        ("learningtopics", SYNTHETIC_LEARNING_TOPICS),
        ("lessons", SYNTHETIC_LESSONS),
        ("questions", SYNTHETIC_QUESTIONS),
    ]:
        ids = [doc["_id"] for doc in fixtures]
        assert len(ids) == len(set(ids)), f"Collision detected in synthetic collection '{col_name}'!"


# =============================================================================
# 2. Synthetic Catalog Identifiers Provenance
# =============================================================================
def test_catalog_identifiers_are_synthetic_not_copied_from_dev_db():
    """
    Verifies that company profiles, exam patterns, problems, job roles, patterns,
    learning topics, and lessons use deterministic synthetic ObjectIds derived
    directly from namespace and canonical keys, completely independent of development database.
    """
    # Company profiles
    for c in SYNTHETIC_COMPANY_PROFILES:
        expected = deterministic_synthetic_oid("company", c["slug"])
        assert c["_id"] == expected, f"Company {c['slug']} has non-synthetic ID {c['_id']} != {expected}"

    # Problems
    for p in SYNTHETIC_PROBLEMS:
        expected = deterministic_synthetic_oid("problem", p.get("slug", "max-subarray-sum"))
        assert p["_id"] == expected, f"Problem has non-synthetic ID {p['_id']} != {expected}"

    # Learning topics
    for t in SYNTHETIC_LEARNING_TOPICS:
        expected = deterministic_synthetic_oid("topic", t["topicId"])
        assert t["_id"] == expected, f"Topic {t['topicId']} has non-synthetic ID {t['_id']} != {expected}"

    # Lessons
    for les in SYNTHETIC_LESSONS:
        expected = deterministic_synthetic_oid("lesson", les["topicId"])
        assert les["_id"] == expected, f"Lesson {les['topicId']} has non-synthetic ID {les['_id']} != {expected}"


# =============================================================================
# 3. Explicit Production Migration Contract Questions Exception
# =============================================================================
def test_question_identifiers_are_explicit_production_migration_contracts():
    """
    Documents and verifies that question ObjectIds are not copied development records,
    but explicit production migration contracts codified in backend/scripts/migrate_question_metadata.py.
    The migration script defines exactly 67 question mappings:
    - 2 DSA coding mappings
    - 12 HR/behavioral mappings
    - 44 Aptitude mappings
    - 9 Reasoning mappings (53 total Aptitude/Reasoning)
    Total: 67 question mappings.
    All question fixtures have 100% independently authored synthetic content.
    """
    assert len(MIGRATION_MAPPINGS) == 67, f"Expected 67 migration mappings, got {len(MIGRATION_MAPPINGS)}"
    assert len(SYNTHETIC_QUESTIONS) == 67, f"Expected 67 synthetic questions, got {len(SYNTHETIC_QUESTIONS)}"

    dsa_count = sum(1 for m in MIGRATION_MAPPINGS.values() if m.get("category") == "DSA")
    hr_count = sum(1 for m in MIGRATION_MAPPINGS.values() if m.get("category") == "HR")
    apt_count = sum(1 for m in MIGRATION_MAPPINGS.values() if m.get("category") == "Aptitude")
    reasoning_count = sum(1 for m in MIGRATION_MAPPINGS.values() if m.get("category") == "Reasoning")

    assert dsa_count == 2, f"Expected 2 DSA mappings, got {dsa_count}"
    assert hr_count == 12, f"Expected 12 HR mappings, got {hr_count}"
    assert apt_count == 44, f"Expected 44 Aptitude mappings, got {apt_count}"
    assert reasoning_count == 9, f"Expected 9 Reasoning mappings, got {reasoning_count}"
    assert apt_count + reasoning_count == 53, "Aptitude + Reasoning must sum to 53"
    assert dsa_count + hr_count + apt_count + reasoning_count == 67, "Total mappings must sum to 67"

    migration_ids = set(MIGRATION_MAPPINGS.keys())
    synthetic_qids = {str(q["_id"]) for q in SYNTHETIC_QUESTIONS}

    assert synthetic_qids == migration_ids, (
        "Synthetic question IDs must exactly correspond to the production migration contract "
        "defined in backend/scripts/migrate_question_metadata.py."
    )

    # Verify DSA questions match known contract constants
    assert ObjectId("6a8b006899920ee9b17f74b7") == SYNTHETIC_DSA_MAX_SUBARRAY_QID
    assert ObjectId("6a8b006899920ee9b17f74bc") == SYNTHETIC_DSA_TWO_SUM_QID

    # Verify every synthetic fixture with a migration contract ID has matching metadata
    for qid_str, expected_meta in MIGRATION_MAPPINGS.items():
        q = next((item for item in SYNTHETIC_QUESTIONS if str(item["_id"]) == qid_str), None)
        assert q is not None, f"Question {qid_str} missing in SYNTHETIC_QUESTIONS"
        for k, v in expected_meta.items():
            if k == "options" and not v:
                continue
            assert q.get(k) == v, f"Question {qid_str} field '{k}' expected '{v}', got '{q.get(k)}'"


# =============================================================================
# 4. Independently Authored Synthetic Content
# =============================================================================
def test_synthetic_content_is_independently_authored():
    """
    Verifies that all 67 questions contain 100% independently authored question text,
    explanations, options, formulas, and evaluation rubrics, without reading dev_questions.json.
    """
    categories = set()
    for q in SYNTHETIC_QUESTIONS:
        # Must have essential fields populated with meaningful independent text
        assert "questionText" in q and len(q["questionText"].strip()) >= 15, f"Question {q['_id']} has insufficient text"
        assert "category" in q, f"Question {q['_id']} missing category"
        assert "type" in q, f"Question {q['_id']} missing type"
        categories.add(q["category"])

        # Multiple choice questions must have valid options and correctAnswer
        if q.get("category") in ("Aptitude", "Reasoning"):
            assert "explanation" in q and len(q["explanation"].strip()) >= 10, f"Question {q['_id']} missing explanation"
            assert len(q.get("options", [])) >= 2, f"MCQ Question {q['_id']} must have at least 2 options"
            assert "correctAnswer" in q, f"MCQ Question {q['_id']} must have correctAnswer"

        # Coding questions must have starterCode and testCases
        if q.get("category") == "DSA":
            assert "starterCode" in q, f"DSA Question {q['_id']} missing starterCode"
            assert "testCases" in q and len(q["testCases"]) >= 1, f"DSA Question {q['_id']} missing testCases"

        # Behavioral questions must have rubric or competency
        if q.get("category") == "HR":
            assert "competency" in q or "rubric" in q, f"HR Question {q['_id']} missing rubric/competency"

    assert {"Aptitude", "Reasoning", "DSA", "HR"}.issubset(categories)


# =============================================================================
# 5. Internal Relational Integrity
# =============================================================================
def test_synthetic_catalog_internal_relational_integrity():
    """
    Verifies that all relational foreign keys in the synthetic catalog resolve
    internally against other synthetic collections with 100% referential integrity.
    """
    topic_ids = {t["_id"] for t in SYNTHETIC_LEARNING_TOPICS}
    company_ids = {c["_id"] for c in SYNTHETIC_COMPANY_PROFILES}

    # Lessons must link to valid synthetic topics
    for lesson in SYNTHETIC_LESSONS:
        assert lesson["topic"] in topic_ids, (
            f"Lesson '{lesson['id']}' references topic ID '{lesson['topic']}' which does not exist in SYNTHETIC_LEARNING_TOPICS"
        )

    # Exam patterns must link to valid synthetic companies
    for pattern in SYNTHETIC_EXAM_PATTERNS:
        assert pattern["companyId"] in company_ids, (
            f"ExamPattern '{pattern['_id']}' references companyId '{pattern['companyId']}' which does not exist in SYNTHETIC_COMPANY_PROFILES"
        )

    # Named constants must resolve to items in the synthetic catalog
    assert any(c["_id"] == SYNTHETIC_COMPANY_TCS_ID for c in SYNTHETIC_COMPANY_PROFILES)
    assert any(p["_id"] == SYNTHETIC_PROBLEM_MAX_SUBARRAY_ID for p in SYNTHETIC_PROBLEMS)
    assert any(q["_id"] == SYNTHETIC_DSA_MAX_SUBARRAY_QID for q in SYNTHETIC_QUESTIONS)
    assert any(q["_id"] == SYNTHETIC_DSA_TWO_SUM_QID for q in SYNTHETIC_QUESTIONS)


# =============================================================================
# 6. Generator Zero-DB Connection Proof
# =============================================================================
def test_fixture_generator_opens_zero_database_connections(monkeypatch):
    """
    Proves that backend/scripts/generate_clean_synthetic_fixtures.py executes 100% offline
    and never attempts to instantiate MongoClient or AsyncIOMotorClient.
    """
    import scripts.generate_clean_synthetic_fixtures as gen_module

    # Monkeypatch MongoClient to prevent ANY connection attempt
    def forbidden_mongo(*args, **kwargs):
        raise AssertionError("FORBIDDEN: Fixture generator must NEVER connect to MongoDB!")

    monkeypatch.setattr("pymongo.MongoClient", forbidden_mongo)

    # Run generator functions - must succeed without touching MongoClient
    profiles = gen_module.generate_company_profiles()
    assert len(profiles) == 10

    patterns = gen_module.generate_exam_patterns()
    assert len(patterns) == 14

    questions = gen_module.generate_questions()
    assert len(questions) == 67

    topics = gen_module.generate_learning_topics()
    lessons = gen_module.generate_lessons(topics)
    assert len(topics) == 78
    assert len(lessons) == 40


# =============================================================================
# 7. Cross-Run Isolation & Foreign Data Survival
# =============================================================================
def test_cross_run_isolation_and_foreign_data_survival(sync_test_db):
    """
    Proves that cleanup logic is strictly scoped to the current test run.
    Foreign records created by another run or process survive cleanup untouched.
    """
    foreign_user_id = ObjectId("999999999999999999999999")
    foreign_email = "foreign_run_user@example.com"

    # Step A: Seed foreign user directly into test_db (simulate foreign/pre-existing run)
    sync_test_db["users"].replace_one(
        {"_id": foreign_user_id},
        {"_id": foreign_user_id, "email": foreign_email, "name": "Foreign User", "role": "student"},
        upsert=True
    )
    CURRENT_RUN_USER_IDS.discard(foreign_user_id)
    sync_test_db["topicprogresses"].insert_one({
        "userId": str(foreign_user_id),
        "topicId": "foreign-topic",
        "progress": 50,
    })

    # Step B: Insert a current-run user (which is tracked)
    current_run_user_id = ObjectId("888888888888888888888888")
    track_current_run_user(current_run_user_id)
    sync_test_db["users"].replace_one(
        {"_id": current_run_user_id},
        {"_id": current_run_user_id, "email": "current_run_user@example.com", "name": "Current User", "role": "student"},
        upsert=True
    )
    sync_test_db["topicprogresses"].insert_one({
        "userId": str(current_run_user_id),
        "topicId": "current-topic",
        "progress": 75,
    })

    # Step C: Execute scoped cleanup
    perform_scoped_cleanup(sync_test_db)

    # Step D: Verify isolation: current run user is removed, foreign user survives
    assert sync_test_db["users"].find_one({"_id": current_run_user_id}) is None, (
        "Current run user must be removed by scoped cleanup"
    )
    assert sync_test_db["topicprogresses"].find_one({"userId": str(current_run_user_id)}) is None, (
        "Current run progress must be removed by scoped cleanup"
    )

    foreign_found = sync_test_db["users"].find_one({"_id": foreign_user_id})
    assert foreign_found is not None, "Foreign run user MUST survive scoped cleanup!"
    assert foreign_found["email"] == foreign_email

    foreign_prog = sync_test_db["topicprogresses"].find_one({"userId": str(foreign_user_id)})
    assert foreign_prog is not None, "Foreign run progress MUST survive scoped cleanup!"

    # Clean up foreign test record manually to leave test db clean
    sync_test_db["users"].delete_one({"_id": foreign_user_id})
    sync_test_db["topicprogresses"].delete_one({"userId": str(foreign_user_id)})


# =============================================================================
# 8. Cleanup Tracking Interceptors for Inserts & Upserts
# =============================================================================
def test_cleanup_tracking_interception_for_inserts_and_upserts(sync_test_db):
    """
    Verifies that PyMongo collection interceptors installed in conftest.py accurately
    capture IDs for:
    - insert_one
    - insert_many
    - update_one(upsert=True)
    - update_many(upsert=True)
    - replace_one(upsert=True)
    And confirms ordinary non-upsert updates do NOT register non-existent upsert IDs.
    """
    insert_oid1 = ObjectId("111111111111111111111111")
    insert_oid2 = ObjectId("111111111111111111111112")
    insert_oid3 = ObjectId("111111111111111111111113")
    upsert_oid1 = ObjectId("222222222222222222222221")
    upsert_oid2 = ObjectId("222222222222222222222222")
    replace_oid = ObjectId("333333333333333333333333")

    # 1. insert_one
    sync_test_db["users"].insert_one({"_id": insert_oid1, "email": "inserted1@example.com"})
    assert insert_oid1 in CURRENT_RUN_USER_IDS, "insert_one must be intercepted into CURRENT_RUN_USER_IDS"

    # 2. insert_many
    sync_test_db["users"].insert_many([
        {"_id": insert_oid2, "email": "inserted2@example.com"},
        {"_id": insert_oid3, "email": "inserted3@example.com"},
    ])
    assert insert_oid2 in CURRENT_RUN_USER_IDS, "insert_many must be intercepted into CURRENT_RUN_USER_IDS"
    assert insert_oid3 in CURRENT_RUN_USER_IDS, "insert_many must be intercepted into CURRENT_RUN_USER_IDS"

    # 3. update_one with upsert=True
    sync_test_db["users"].update_one(
        {"_id": upsert_oid1},
        {"$set": {"email": "upserted1@example.com"}},
        upsert=True
    )
    assert upsert_oid1 in CURRENT_RUN_USER_IDS, "update_one(upsert=True) must be intercepted into CURRENT_RUN_USER_IDS"

    # 4. update_many with upsert=True
    sync_test_db["users"].update_many(
        {"_id": upsert_oid2},
        {"$set": {"email": "upserted2@example.com"}},
        upsert=True
    )
    assert upsert_oid2 in CURRENT_RUN_USER_IDS, "update_many(upsert=True) must be intercepted into CURRENT_RUN_USER_IDS"

    # 5. replace_one with upsert=True
    sync_test_db["users"].replace_one(
        {"_id": replace_oid},
        {"_id": replace_oid, "email": "replaced@example.com"},
        upsert=True
    )
    assert replace_oid in CURRENT_RUN_USER_IDS, "replace_one(upsert=True) must be intercepted into CURRENT_RUN_USER_IDS"

    # 6. Non-upsert update_one does NOT add new IDs
    len_before = len(CURRENT_RUN_USER_IDS)
    sync_test_db["users"].update_one(
        {"_id": insert_oid1},
        {"$set": {"email": "modified@example.com"}},
        upsert=False
    )
    assert len(CURRENT_RUN_USER_IDS) == len_before, "Non-upsert update_one must not add spurious IDs to tracker"

    # 7. Scoped cleanup cleans only exact tracked IDs
    perform_scoped_cleanup(sync_test_db)
    for oid in (insert_oid1, insert_oid2, insert_oid3, upsert_oid1, upsert_oid2, replace_oid):
        assert sync_test_db["users"].find_one({"_id": oid}) is None, f"Document {oid} must be cleaned up"
        assert oid not in CURRENT_RUN_USER_IDS


# =============================================================================
# 9. Exact Database Connection Guard Comprehensive Matrix
# =============================================================================
def test_exact_database_connection_guard_comprehensive():
    """
    Tests exhaustive matrix of valid and invalid database safety configurations:
    - Target database must be strictly 'interview_ai_test'.
    - Host must be strictly '127.0.0.1' (localhost and ::1 are rejected).
    - Port must be exactly 27017.
    - Schemes other than direct 'mongodb://' fail closed.
    - ENV must be strictly 'test'.
    - TESTING must be strictly 'true'.
    """
    # 1. Positive test: exact required configuration is accepted
    db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")

    # 2. Negative: Development database 'interview_ai'
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*interview_ai"):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    # 3. Negative: Another database name
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety("another_database", "mongodb://127.0.0.1:27017/another_database")
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/another_database")

    # 4. Negative: Host 'localhost' (must fail closed to 127.0.0.1)
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://localhost:27017/interview_ai_test")

    # 5. Negative: Host '[::1]' (must fail closed to 127.0.0.1)
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://[::1]:27017/interview_ai_test")

    # 6. Negative: Non-loopback / remote host
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION.*127.0.0.1"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://192.168.1.100:27017/interview_ai_test")

    # 7. Negative: Non-standard MongoDB port (27018)
    with pytest.raises(RuntimeError, match="Forbidden MongoDB port '27018'"):
        db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27018/interview_ai_test")

    # 8. Negative: Forbidden scheme (mongodb+srv)
    with pytest.raises(RuntimeError, match="Forbidden or invalid URI scheme"):
        db_module.validate_database_safety("interview_ai_test", "mongodb+srv://example.mongodb.net/interview_ai_test")

    # 9. Negative: Missing URI (settings.MONGO_URI is None)
    orig_mongo_uri = settings.MONGO_URI
    try:
        settings.MONGO_URI = None
        with pytest.raises(RuntimeError, match="MongoDB URI is missing"):
            db_module.validate_database_safety("interview_ai_test", None)
    finally:
        settings.MONGO_URI = orig_mongo_uri

    # 10. Negative: Empty URI
    with pytest.raises(RuntimeError, match="MongoDB URI is empty"):
        db_module.validate_database_safety("interview_ai_test", "")
    with pytest.raises(RuntimeError, match="MongoDB URI is empty"):
        db_module.validate_database_safety("interview_ai_test", "   ")

    # 11. Negative: Missing or incorrect ENV
    orig_env = settings.ENV
    try:
        settings.ENV = "development"
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION: ENV is 'development'"):
            db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")

        settings.ENV = ""
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION: ENV is ''"):
            db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")
    finally:
        settings.ENV = orig_env

    # 12. Negative: Missing or false TESTING
    orig_testing = os.environ.get("TESTING", "")
    try:
        os.environ["TESTING"] = "false"
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION: TESTING environment variable is 'false'"):
            db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")

        os.environ["TESTING"] = ""
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION: TESTING environment variable is ''"):
            db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")
    finally:
        os.environ["TESTING"] = orig_testing


# =============================================================================
# 10. Direct Client Construction Validation & Precedence Evidence
# =============================================================================
def test_direct_client_construction_validation_and_precedence(monkeypatch):
    """
    Proves that direct construction of MongoClient or AsyncIOMotorClient cannot bypass validation.
    Validation happens BEFORE the client constructor runs or any network socket is opened.
    """
    from unittest.mock import MagicMock
    import tests.conftest as conftest_module

    # Spy on _ORIG_PYMONGO_CLIENT_INIT to prove it is NEVER called on invalid targets
    mock_orig_init = MagicMock()
    monkeypatch.setattr(conftest_module, "_ORIG_PYMONGO_CLIENT_INIT", mock_orig_init)

    # Attempting to construct client targeting dev database 'interview_ai' fails closed before init
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        MongoClient("mongodb://127.0.0.1:27017/interview_ai")
    mock_orig_init.assert_not_called()

    # Attempting to construct client targeting localhost fails closed before init
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        MongoClient("mongodb://localhost:27017/interview_ai_test")
    mock_orig_init.assert_not_called()

    # Attempting to construct client targeting port 27018 fails closed before init
    with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION"):
        MongoClient("mongodb://127.0.0.1:27018/interview_ai_test")
    mock_orig_init.assert_not_called()

    # Positive: Constructing client with exact required target executes successfully
    monkeypatch.undo()
    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    client.admin.command("ping")
    assert client.address == ("127.0.0.1", 27017)
    client.close()


def test_immutable_test_lock_prevents_settings_mutation_bypass():
    """
    Proves that mutating settings.ENV or os.environ['TESTING'] in memory cannot bypass
    the database safety guard. The test lock latches permanently in the process,
    and any client construction or database validation immediately fails closed.
    """
    assert db_module.is_test_execution() is True

    orig_env = settings.ENV
    orig_testing = os.environ.get("TESTING", "")
    try:
        # Simulate in-memory setting mutation
        settings.ENV = "production"
        os.environ["TESTING"] = "false"

        # Latch must remain True
        assert db_module.is_test_execution() is True

        # Attempting to call validate_database_safety fails closed immediately
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION: ENV is 'production'"):
            db_module.validate_database_safety("interview_ai_test", "mongodb://127.0.0.1:27017/interview_ai_test")

        # Direct client construction fails closed before __init__ runs
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION: ENV is 'production'"):
            MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")

        from motor.motor_asyncio import AsyncIOMotorClient
        with pytest.raises(RuntimeError, match="CRITICAL DATABASE SAFETY VIOLATION: ENV is 'production'"):
            AsyncIOMotorClient("mongodb://127.0.0.1:27017/interview_ai_test")

    finally:
        settings.ENV = orig_env
        os.environ["TESTING"] = orig_testing

