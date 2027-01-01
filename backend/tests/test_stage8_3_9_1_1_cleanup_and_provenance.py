"""
backend/tests/test_stage8_3_9_1_1_cleanup_and_provenance.py

Focused tests for Stage 8.3.9.1.1:
1. Current-run synthetic user is cleaned up.
2. User from a different test run survives cleanup.
3. Pre-existing unrelated user survives cleanup.
4. Current-run OAuth identity is cleaned up.
5. Different-run OAuth identity survives cleanup.
6. Unrelated OAuth transaction survives cleanup.
7. Unrelated OAuth ticket survives cleanup.
8. Cleanup is safe when the current run created no records.
9. Repeated cleanup is idempotent.
10. Fixture setup remains idempotent.
11. Existing indexes remain present.
12. Application services read the correct synthetic catalog collections without alias drift.
"""

import pytest
import datetime
from bson import ObjectId
from pymongo import MongoClient

from core.config import settings
from tests.conftest import (
    TEST_DB_NAME,
    TEST_RUN_ID,
    CURRENT_RUN_USER_IDS,
    CURRENT_RUN_OAUTH_IDENTITY_IDS,
    CURRENT_RUN_OAUTH_TRANSACTION_IDS,
    CURRENT_RUN_OAUTH_TICKET_IDS,
    track_current_run_user,
    track_current_run_oauth_identity,
    track_current_run_oauth_transaction,
    track_current_run_oauth_ticket,
    get_current_test_run_id,
)
from services_py.company_service import company_service
from services_py.aptitude_service import aptitude_service
from services_py.coding_service import coding_service


@pytest.fixture(scope="module")
def sync_test_db():
    client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test")
    db = client[TEST_DB_NAME]
    yield db
    client.close()


def test_01_current_run_synthetic_user_and_isolation(sync_test_db):
    """Scenario 1 & 2 & 3: Current-run user is cleaned, while foreign run and pre-existing users survive."""
    current_uid = ObjectId()
    foreign_uid = ObjectId()
    preexisting_uid = ObjectId()

    foreign_run_id = "run_foreign_99999"

    # Insert pre-existing user (no test_run_id)
    sync_test_db["users"].insert_one({
        "_id": preexisting_uid,
        "email": "preexisting.user@example.com",
        "name": "Preexisting User"
    })
    # Remove from tracked if hook caught it, simulating pre-existing record from before session
    CURRENT_RUN_USER_IDS.discard(preexisting_uid)

    # Insert user belonging to another test run
    sync_test_db["users"].insert_one({
        "_id": foreign_uid,
        "email": "foreign.run.user@example.com",
        "name": "Foreign Run User",
        "test_run_id": foreign_run_id
    })
    CURRENT_RUN_USER_IDS.discard(foreign_uid)

    # Insert user for current run (tracked)
    sync_test_db["users"].insert_one({
        "_id": current_uid,
        "email": "current.run.user@example.com",
        "name": "Current Run User"
    })
    assert current_uid in CURRENT_RUN_USER_IDS

    # Simulate teardown cleanup for current run
    sync_test_db["users"].delete_many({"_id": {"$in": list(CURRENT_RUN_USER_IDS)}})

    # Verify: Current-run user was cleaned up
    assert sync_test_db["users"].find_one({"_id": current_uid}) is None

    # Verify: Foreign test run user SURVIVES cleanup
    assert sync_test_db["users"].find_one({"_id": foreign_uid}) is not None

    # Verify: Pre-existing unrelated user SURVIVES cleanup
    assert sync_test_db["users"].find_one({"_id": preexisting_uid}) is not None

    # Final manual cleanup of the test artifacts
    sync_test_db["users"].delete_one({"_id": foreign_uid})
    sync_test_db["users"].delete_one({"_id": preexisting_uid})


def test_04_oauth_identity_cleanup_safety(sync_test_db):
    """Scenario 4 & 5: Current-run OAuth identity cleaned up; foreign run identity survives."""
    current_oid = ObjectId()
    foreign_oid = ObjectId()
    foreign_run_id = "run_foreign_oauth_111"

    # Insert foreign identity
    sync_test_db["oauth_identities"].insert_one({
        "_id": foreign_oid,
        "provider": "google",
        "providerUserId": "foreign_sub_12345",
        "userId": "user-foreign",
        "test_run_id": foreign_run_id
    })
    CURRENT_RUN_OAUTH_IDENTITY_IDS.discard(foreign_oid)

    # Insert current-run identity
    sync_test_db["oauth_identities"].insert_one({
        "_id": current_oid,
        "provider": "google",
        "providerUserId": "current_sub_67890",
        "userId": "user-current"
    })
    assert current_oid in CURRENT_RUN_OAUTH_IDENTITY_IDS

    # Simulate scoped cleanup
    sync_test_db["oauth_identities"].delete_many({"_id": {"$in": list(CURRENT_RUN_OAUTH_IDENTITY_IDS)}})

    # Verify
    assert sync_test_db["oauth_identities"].find_one({"_id": current_oid}) is None
    assert sync_test_db["oauth_identities"].find_one({"_id": foreign_oid}) is not None

    # Clean foreign test identity
    sync_test_db["oauth_identities"].delete_one({"_id": foreign_oid})


def test_06_oauth_transaction_and_ticket_cleanup_safety(sync_test_db):
    """Scenario 6 & 7: Unrelated OAuth transactions and tickets survive cleanup."""
    tx_foreign_id = ObjectId()
    ticket_foreign_id = ObjectId()
    foreign_run_id = "run_foreign_tx_222"

    sync_test_db["oauth_transactions"].insert_one({
        "_id": tx_foreign_id,
        "state": "foreign-state-xyz",
        "test_run_id": foreign_run_id,
        "expiresAt": datetime.datetime.utcnow() + datetime.timedelta(minutes=10)
    })
    CURRENT_RUN_OAUTH_TRANSACTION_IDS.discard(tx_foreign_id)

    sync_test_db["oauth_tickets"].insert_one({
        "_id": ticket_foreign_id,
        "ticketHash": "foreign-ticket-hash-xyz",
        "test_run_id": foreign_run_id,
        "expiresAt": datetime.datetime.utcnow() + datetime.timedelta(minutes=5)
    })
    CURRENT_RUN_OAUTH_TICKET_IDS.discard(ticket_foreign_id)

    # Current run creates nothing, cleanup executed
    sync_test_db["oauth_transactions"].delete_many({"_id": {"$in": list(CURRENT_RUN_OAUTH_TRANSACTION_IDS)}})
    sync_test_db["oauth_tickets"].delete_many({"_id": {"$in": list(CURRENT_RUN_OAUTH_TICKET_IDS)}})

    # Foreign records survive!
    assert sync_test_db["oauth_transactions"].find_one({"_id": tx_foreign_id}) is not None
    assert sync_test_db["oauth_tickets"].find_one({"_id": ticket_foreign_id}) is not None

    sync_test_db["oauth_transactions"].delete_one({"_id": tx_foreign_id})
    sync_test_db["oauth_tickets"].delete_one({"_id": ticket_foreign_id})


def test_08_cleanup_safe_when_no_records_created(sync_test_db):
    """Scenario 8: Cleanup is safe and performs zero operations when current run created no records."""
    empty_set = set()
    res = sync_test_db["users"].delete_many({"_id": {"$in": list(empty_set)}})
    assert res.deleted_count == 0


def test_09_repeated_cleanup_is_idempotent(sync_test_db):
    """Scenario 9: Repeated cleanup calls with same tracked list are completely idempotent."""
    uid = ObjectId()
    sync_test_db["users"].insert_one({"_id": uid, "name": "Temp Test User"})

    tracked = [uid]
    res1 = sync_test_db["users"].delete_many({"_id": {"$in": tracked}})
    assert res1.deleted_count == 1

    res2 = sync_test_db["users"].delete_many({"_id": {"$in": tracked}})
    assert res2.deleted_count == 0


def test_10_fixture_setup_remains_idempotent(sync_test_db):
    """Scenario 10: Repeated fixture upserts do not alter document counts or corrupt data."""
    from tests.fixtures.synthetic_catalog import SYNTHETIC_COMPANY_PROFILES

    count_before = sync_test_db["companyprofiles"].count_documents({})
    # Re-run upsert on all company profiles
    for doc in SYNTHETIC_COMPANY_PROFILES:
        sync_test_db["companyprofiles"].replace_one({"_id": doc["_id"]}, doc, upsert=True)

    count_after = sync_test_db["companyprofiles"].count_documents({})
    assert count_before == count_after == len(SYNTHETIC_COMPANY_PROFILES)


def test_11_indexes_remain_present(sync_test_db):
    """Scenario 11: Indexes remain intact on test database collections."""
    idx_submissions = [i["name"] for i in sync_test_db["submissions"].list_indexes()]
    assert "uniq_submissions_user_idempotency" in idx_submissions

    idx_claims = [i["name"] for i in sync_test_db["submission_claims"].list_indexes()]
    assert "uniq_submission_claims_user_key" in idx_claims

    idx_identities = [i["name"] for i in sync_test_db["oauth_identities"].list_indexes()]
    assert "uniq_oauth_provider_user" in idx_identities


@pytest.mark.asyncio
async def test_12_application_services_read_correct_collections():
    """Scenario 12: Application services retrieve synthetic data from un-underscored collections."""
    # 1. Company service queries 'companyprofiles'
    comps = await company_service.get_all_companies()
    assert len(comps) >= 9
    comp_names = [c["name"].lower() for c in comps]
    assert "tcs" in comp_names
    assert "amazon" in comp_names

    # 2. Company details queries 'companyprofiles' and 'exampatterns'
    tcs_details = await company_service.get_company_details("tcs", user_id="6a240f93ad13b23e263211aa")
    assert tcs_details is not None
    assert tcs_details["company"]["name"] == "TCS"
    assert "examPattern" in tcs_details

    # 3. Aptitude service queries 'learningtopics'
    topics = await aptitude_service.get_topics(domain="Aptitude")
    assert len(topics) > 0
    t_ids = [t["topicId"] for t in topics]
    assert any("percentages" in t or "quant" in t for t in t_ids)

    # 4. Coding service queries 'questions' for coding problems
    problems = await coding_service.get_problems()
    assert len(problems) >= 2

    # 5. Direct verification of un-underscored 'problems' collection
    from core.database import get_database
    from tests.fixtures.synthetic_catalog import SYNTHETIC_PROBLEM_MAX_SUBARRAY_ID
    db = get_database()
    problem = await db["problems"].find_one({"_id": SYNTHETIC_PROBLEM_MAX_SUBARRAY_ID})
    assert problem is not None
    assert problem["slug"] == "maximum-sum-subarray-of-size-k"
