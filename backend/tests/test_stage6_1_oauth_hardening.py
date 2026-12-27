import sys
import time
import base64
import hashlib
import secrets
from pathlib import Path
from datetime import datetime, timedelta

import pytest
import jwt
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import rsa

# Ensure backend root is on sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
from core.config import settings
from core.database import (
    get_database, to_object_id, verify_or_create_oauth_indexes,
    is_oauth_indexes_valid, DB_OAUTH_INDEX_STATES
)
from core.security import hash_password, create_access_token, is_user_active
from services_py.oauth_service import oauth_service, OAuthService, COOKIE_NAME_BINDING

TEST_DB_NAME = "interview_ai_test"

TEST_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
TEST_PUBLIC_KEY = TEST_PRIVATE_KEY.public_key()
TEST_CLIENT_ID = "mock-google-client-id-stage6-1.apps.googleusercontent.com"
TEST_CLIENT_SECRET = "mock-google-client-secret-stage6-1"

def create_mock_id_token(claims: dict, private_key=TEST_PRIVATE_KEY, kid="stage6-1-kid") -> str:
    now_epoch = int(time.time())
    default_claims = {
        "iss": "https://accounts.google.com",
        "aud": TEST_CLIENT_ID,
        "sub": "google-user-sub-stage6-1",
        "email": "candidate.stage6_1@test.com",
        "email_verified": True,
        "name": "Stage 6.1 Candidate",
        "iat": now_epoch,
        "exp": now_epoch + 3600,
    }
    merged = {**default_claims, **claims}
    return jwt.encode(merged, private_key, algorithm="RS256", headers={"kid": kid})

@pytest.fixture(scope="module", autouse=True)
def setup_stage6_1_env():
    orig_id = settings.GOOGLE_CLIENT_ID
    orig_secret = settings.GOOGLE_CLIENT_SECRET
    orig_uri = settings.GOOGLE_REDIRECT_URI

    settings.GOOGLE_CLIENT_ID = TEST_CLIENT_ID
    settings.GOOGLE_CLIENT_SECRET = TEST_CLIENT_SECRET
    settings.GOOGLE_REDIRECT_URI = "http://localhost:5000/api/auth/google/callback"

    oauth_service.set_test_public_key(TEST_PUBLIC_KEY)

    # Ensure test database uniqueness indexes are active
    sync_client = MongoClient("mongodb://127.0.0.1:27017/interview_ai_test", serverSelectionTimeoutMS=5000)
    test_db = sync_client[TEST_DB_NAME]
    try:
        test_db["users"].create_index("email", unique=True)
    except Exception:
        pass
    sync_client.close()

    yield

    settings.GOOGLE_CLIENT_ID = orig_id
    settings.GOOGLE_CLIENT_SECRET = orig_secret
    settings.GOOGLE_REDIRECT_URI = orig_uri
    oauth_service.set_test_public_key(None)
    oauth_service.set_test_exchange_handler(None)


# -------------------------------------------------------------------------
# Test 6.1.A: Exchange ticket succeeds in the browser that initiated OAuth
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_a_exchange_ticket_succeeds_in_same_browser():
    db = get_database()
    await verify_or_create_oauth_indexes(db)
    user_res = await db["users"].insert_one({
        "name": "Same Browser User",
        "email": f"same_browser_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    jwt_token = create_access_token({"id": user_id})

    binding_id = secrets.token_urlsafe(32)
    ticket = await oauth_service.create_exchange_ticket(user_id, jwt_token, binding_id)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)

    res = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert res.status_code == 200
    from core.security import decode_token
    assert decode_token(res.json()["data"]["token"])["id"] == user_id
    assert res.json()["data"]["user"]["_id"] == user_id


# -------------------------------------------------------------------------
# Test 6.1.B: The same ticket is rejected from another browser (cookie mismatch)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_b_ticket_rejected_from_another_browser():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Victim User",
        "email": f"victim_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    jwt_token = create_access_token({"id": user_id})

    legitimate_binding = secrets.token_urlsafe(32)
    ticket = await oauth_service.create_exchange_ticket(user_id, jwt_token, legitimate_binding)

    client = TestClient(app)
    # Attacker browser without cookie
    r_no_cookie = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r_no_cookie.status_code == 400
    assert "cookie missing" in r_no_cookie.json()["detail"]["message"].lower()

    # Attacker browser with different session cookie
    client.cookies.set(COOKIE_NAME_BINDING, "attacker-different-browser-session-cookie")
    r_diff_cookie = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r_diff_cookie.status_code == 400
    assert "different browser" in r_diff_cookie.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.1.C: Expired ticket is rejected
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_c_expired_ticket_rejected():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Expired Ticket User",
        "email": f"expired_user_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    jwt_token = create_access_token({"id": user_id})

    binding_id = secrets.token_urlsafe(32)
    ticket = secrets.token_urlsafe(32)
    ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()

    # Insert ticket already expired
    await db["oauth_tickets"].insert_one({
        "ticketHash": ticket_hash,
        "browserBindingId": binding_id,
        "userId": user_id,
        "token": jwt_token,
        "createdAt": datetime.utcnow() - timedelta(minutes=5),
        "expiresAt": datetime.utcnow() - timedelta(minutes=1),
        "used": False
    })

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert res.status_code == 400
    assert "expired" in res.json()["detail"]["message"].lower() or "invalid" in res.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.1.D: Replayed ticket is rejected
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_d_replayed_ticket_rejected():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Replay User",
        "email": f"replay_user_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    jwt_token = create_access_token({"id": user_id})

    binding_id = secrets.token_urlsafe(32)
    ticket = await oauth_service.create_exchange_ticket(user_id, jwt_token, binding_id)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)

    # First exchange: 200 OK
    r1 = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r1.status_code == 200

    # Replay exchange with same ticket: must be rejected with 400
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    r2 = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r2.status_code == 400
    assert "already" in r2.json()["detail"]["message"].lower() or "invalid" in r2.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.1.E: Ticket is atomically consumed under concurrent exchange attempts
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_e_ticket_atomically_consumed_under_concurrency():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Concurrent Exchange User",
        "email": f"concurrent_exchange_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    jwt_token = create_access_token({"id": user_id})

    binding_id = secrets.token_urlsafe(32)
    ticket = await oauth_service.create_exchange_ticket(user_id, jwt_token, binding_id)

    import asyncio
    # Execute two simultaneous consumptions
    results = await asyncio.gather(
        oauth_service.consume_exchange_ticket(ticket, binding_id),
        oauth_service.consume_exchange_ticket(ticket, binding_id),
        return_exceptions=True
    )

    successes = [r for r in results if not isinstance(r, Exception)]
    failures = [r for r in results if isinstance(r, Exception)]

    assert len(successes) == 1, f"Expected exactly 1 success, got {len(successes)}"
    assert len(failures) == 1, f"Expected exactly 1 failure, got {len(failures)}"


# -------------------------------------------------------------------------
# Test 6.1.F: Ticket is not exposed in backend logs
# -------------------------------------------------------------------------
def test_6_1_f_ticket_not_exposed_in_backend_logs():
    service_code = Path("backend/services_py/oauth_service.py").read_text(encoding="utf-8")
    router_code = Path("backend/routers/auth.py").read_text(encoding="utf-8")

    # Verify no log statements print raw ticket, codeVerifier, or tokens
    assert "logger.info(f\"{ticket}\")" not in service_code
    assert "logger.info(f\"{raw_ticket}\")" not in service_code
    assert "logger.info(ticket)" not in service_code
    assert "logger.info(f\"{code}\")" not in router_code


# -------------------------------------------------------------------------
# Test 6.1.G: Frontend removes ticket query data from address bar after reading it
# -------------------------------------------------------------------------
def test_6_1_g_frontend_removes_ticket_from_address_bar():
    callback_component = Path("frontend/src/pages/AuthCallback.jsx").read_text(encoding="utf-8")
    assert "window.history.replaceState" in callback_component


# -------------------------------------------------------------------------
# Test 6.1.H: Sensitive OAuth responses use no-store and referrer protections
# -------------------------------------------------------------------------
def test_6_1_h_sensitive_oauth_responses_use_no_store():
    client = TestClient(app)
    # Check initiation response headers
    res_init = client.get("/api/auth/google", follow_redirects=False)
    assert "no-store" in res_init.headers.get("cache-control", "")
    assert res_init.headers.get("referrer-policy") == "no-referrer"

    # Check callback error response headers
    res_cb = client.get("/api/auth/google/callback?error=access_denied", follow_redirects=False)
    assert "no-store" in res_cb.headers.get("cache-control", "")
    assert res_cb.headers.get("referrer-policy") == "no-referrer"


# -------------------------------------------------------------------------
# Test 6.1.I: Inactive user cannot authenticate through an existing Google identity
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_i_inactive_user_cannot_authenticate_via_google():
    db = get_database()
    sub = "google-sub-inactive-" + secrets.token_urlsafe(8)
    email = f"inactive_{secrets.token_hex(4)}@test.com"

    # Seed inactive user with isActive: False
    user_res = await db["users"].insert_one({
        "name": "Inactive Candidate",
        "email": email,
        "password": "",
        "isActive": False,
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)

    await db["oauth_identities"].insert_one({
        "provider": "google",
        "providerUserId": sub,
        "userId": user_id,
        "email": email,
        "createdAt": datetime.utcnow()
    })

    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await oauth_service.resolve_or_create_identity({
            "sub": sub,
            "email": email,
            "email_verified": True
        })
    assert exc.value.status_code == 401
    assert "inactive" in exc.value.detail["message"].lower() or "deactivated" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test 6.1.J: Deactivated user is not silently reactivated
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_j_deactivated_user_not_silently_reactivated():
    db = get_database()
    sub = "google-sub-deactivated-" + secrets.token_urlsafe(8)
    email = f"deactivated_{secrets.token_hex(4)}@test.com"
    baseline_time = datetime.utcnow() - timedelta(days=10)

    user_res = await db["users"].insert_one({
        "name": "Deactivated Candidate",
        "email": email,
        "password": "",
        "deactivated": True,
        "lastLoginAt": baseline_time,
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)

    await db["oauth_identities"].insert_one({
        "provider": "google",
        "providerUserId": sub,
        "userId": user_id,
        "email": email,
        "lastLoginAt": baseline_time,
        "createdAt": baseline_time
    })

    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        await oauth_service.resolve_or_create_identity({
            "sub": sub,
            "email": email,
            "email_verified": True
        })

    # Assert lastLoginAt was NOT updated and account remains deactivated
    doc_after = await db["users"].find_one({"_id": to_object_id(user_id)})
    assert abs((doc_after["lastLoginAt"] - baseline_time).total_seconds()) < 0.01
    assert doc_after["deactivated"] is True


# -------------------------------------------------------------------------
# Test 6.1.K: Missing user behind an existing identity is rejected safely
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_k_missing_user_behind_existing_identity_rejected():
    db = get_database()
    sub = "google-sub-orphaned-" + secrets.token_urlsafe(8)
    email = f"orphaned_{secrets.token_hex(4)}@test.com"

    # Identity exists pointing to non-existent userId
    await db["oauth_identities"].insert_one({
        "provider": "google",
        "providerUserId": sub,
        "userId": "60c72b2f9b1d8b2bad999999",
        "email": email,
        "createdAt": datetime.utcnow()
    })

    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await oauth_service.resolve_or_create_identity({
            "sub": sub,
            "email": email,
            "email_verified": True
        })
    assert exc.value.status_code == 401
    assert "not found" in exc.value.detail["message"].lower() or "deactivated" in exc.value.detail["message"].lower()

    # Verify no replacement user was created
    created = await db["users"].find_one({"email": email})
    assert created is None


# -------------------------------------------------------------------------
# Test 6.1.L: Concurrent transactions for the same sub do not create duplicates
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_l_concurrent_same_sub_no_duplicates():
    db = get_database()
    sub = "google-sub-race-" + secrets.token_urlsafe(8)
    email = f"sub_race_{secrets.token_hex(4)}@test.com"

    claims = {"sub": sub, "email": email, "name": "Race User", "email_verified": True}

    import asyncio
    results = await asyncio.gather(
        oauth_service.resolve_or_create_identity(claims),
        oauth_service.resolve_or_create_identity(claims),
        return_exceptions=True
    )

    # Count how many users and identities exist in DB
    user_count = await db["users"].count_documents({"email": email})
    ident_count = await db["oauth_identities"].count_documents({"providerUserId": sub})

    assert user_count == 1, f"Expected exactly 1 user, found {user_count}"
    assert ident_count == 1, f"Expected exactly 1 identity mapping, found {ident_count}"


# -------------------------------------------------------------------------
# Test 6.1.M: Concurrent duplicate-email creation does not produce duplicate accounts
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_m_concurrent_duplicate_email_creation_safe():
    db = get_database()
    email = f"email_race_{secrets.token_hex(4)}@test.com"
    sub1 = "sub-race-email-1-" + secrets.token_urlsafe(8)
    sub2 = "sub-race-email-2-" + secrets.token_urlsafe(8)

    import asyncio
    results = await asyncio.gather(
        oauth_service.resolve_or_create_identity({"sub": sub1, "email": email, "email_verified": True}),
        oauth_service.resolve_or_create_identity({"sub": sub2, "email": email, "email_verified": True}),
        return_exceptions=True
    )

    user_count = await db["users"].count_documents({"email": email})
    assert user_count == 1, f"Expected 1 user, found {user_count}"


# -------------------------------------------------------------------------
# Test 6.1.N: Failed identity persistence compensates and cleans orphaned user
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_n_failed_identity_persistence_compensates_orphaned_user():
    db = get_database()
    sub = "sub-comp-test-" + secrets.token_urlsafe(8)
    email = f"comp_test_{secrets.token_hex(4)}@test.com"

    # Pre-seed identity mapping to trigger DuplicateKeyError when creating identity
    await db["oauth_identities"].insert_one({
        "provider": "google",
        "providerUserId": sub,
        "userId": "60c72b2f9b1d8b2bad000001",
        "email": "existing_owner@test.com",
        "createdAt": datetime.utcnow()
    })

    # Attempting to register new user with same sub
    from fastapi import HTTPException
    with pytest.raises(HTTPException):
        await oauth_service.resolve_or_create_identity({
            "sub": sub,
            "email": email,
            "email_verified": True
        })

    # Verify that the new user document was compensated and not left orphaned in DB
    orphaned_user = await db["users"].find_one({"email": email})
    assert orphaned_user is None


# -------------------------------------------------------------------------
# Test 6.1.O: Missing, empty, or whitespace sub is rejected
# -------------------------------------------------------------------------
def test_6_1_o_missing_or_empty_sub_rejected():
    from fastapi import HTTPException
    for bad_sub in ["", "   ", None]:
        with pytest.raises(HTTPException) as exc:
            oauth_service.verify_id_token(
                create_mock_id_token({"sub": bad_sub, "nonce": "test-nonce"}),
                expected_nonce="test-nonce"
            )
        assert exc.value.status_code == 401


# -------------------------------------------------------------------------
# Test 6.1.P: Wrong azp is rejected when present
# -------------------------------------------------------------------------
def test_6_1_p_wrong_azp_rejected():
    from fastapi import HTTPException
    bad_azp_token = create_mock_id_token({
        "azp": "wrong-client-id-xyz",
        "nonce": "test-nonce"
    })
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(bad_azp_token, expected_nonce="test-nonce")
    assert exc.value.status_code == 401
    assert "azp" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test 6.1.Q: Invalid or future iat is rejected
# -------------------------------------------------------------------------
def test_6_1_q_future_iat_rejected():
    from fastapi import HTTPException
    future_time = int(time.time()) + 1000
    future_iat_token = create_mock_id_token({
        "iat": future_time,
        "exp": future_time + 3600,
        "nonce": "test-nonce"
    })
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(future_iat_token, expected_nonce="test-nonce")
    assert exc.value.status_code == 401
    assert "iat" in exc.value.detail["message"].lower() or "future" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test 6.1.R: Unknown signing key and invalid algorithm are rejected
# -------------------------------------------------------------------------
def test_6_1_r_unknown_key_and_invalid_alg_rejected():
    from fastapi import HTTPException
    # 1. Invalid algorithm (HS256)
    hs_token = jwt.encode(
        {"iss": "https://accounts.google.com", "aud": TEST_CLIENT_ID, "sub": "123", "email": "a@b.com", "email_verified": True},
        "secret",
        algorithm="HS256"
    )
    with pytest.raises(HTTPException) as exc1:
        oauth_service.verify_id_token(hs_token, expected_nonce="any")
    assert exc1.value.status_code == 401
    assert "rs256" in exc1.value.detail["message"].lower() or "algorithm" in exc1.value.detail["message"].lower()

    # 2. Token missing kid
    token_no_kid = jwt.encode(
        {"iss": "https://accounts.google.com", "aud": TEST_CLIENT_ID, "sub": "123", "email": "a@b.com", "email_verified": True},
        TEST_PRIVATE_KEY,
        algorithm="RS256"
    )
    with pytest.raises(HTTPException) as exc2:
        oauth_service.verify_id_token(token_no_kid, expected_nonce="any")
    assert exc2.value.status_code == 401


# -------------------------------------------------------------------------
# Test 6.1.S: Missing or false email_verified is rejected
# -------------------------------------------------------------------------
def test_6_1_s_missing_or_false_email_verified_rejected():
    from fastapi import HTTPException
    # Missing
    t1 = create_mock_id_token({"email_verified": None, "nonce": "test-nonce"})
    with pytest.raises(HTTPException) as exc1:
        oauth_service.verify_id_token(t1, expected_nonce="test-nonce")
    assert exc1.value.status_code == 400

    # False
    t2 = create_mock_id_token({"email_verified": False, "nonce": "test-nonce"})
    with pytest.raises(HTTPException) as exc2:
        oauth_service.verify_id_token(t2, expected_nonce="test-nonce")
    assert exc2.value.status_code == 400


# -------------------------------------------------------------------------
# Test 6.1.T: Existing password login remains functional
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_t_password_login_functional():
    db = get_database()
    test_email = f"pwd_user_{secrets.token_hex(4)}@test.com"
    pwd = "ValidUserPassword123!"

    await db["users"].insert_one({
        "name": "Password Login User",
        "email": test_email,
        "password": hash_password(pwd),
        "authProvider": "local"
    })

    client = TestClient(app)
    # Valid login
    r_valid = client.post("/api/auth/login", json={"email": test_email, "password": pwd})
    assert r_valid.status_code == 200
    assert "token" in r_valid.json()["data"]

    # Invalid password login
    r_invalid = client.post("/api/auth/login", json={"email": test_email, "password": "WrongPassword!"})
    assert r_invalid.status_code == 401


# -------------------------------------------------------------------------
# Test 6.1.U: Missing OAuth indexes cause safe failure (HTTP 503)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_u_missing_oauth_indexes_causes_safe_failure():
    # Force index state to unverified/invalid
    test_db_name = settings.DB_NAME
    orig_state = DB_OAUTH_INDEX_STATES.get(test_db_name)

    DB_OAUTH_INDEX_STATES[test_db_name] = {
        "database": test_db_name,
        "valid": False,
        "status": "unverified",
        "details": "Simulated missing indexes"
    }

    try:
        client = TestClient(app)
        # Initiation returns 503
        res_init = client.get("/api/auth/google", follow_redirects=False)
        assert res_init.status_code == 503

        # Callback returns 503
        res_cb = client.get("/api/auth/google/callback?code=foo&state=bar", headers={"accept": "application/json"}, follow_redirects=False)
        assert res_cb.status_code == 503

        # Exchange returns 503
        res_ex = client.post("/api/auth/google/exchange", json={"code": "dummy"})
        assert res_ex.status_code == 503
    finally:
        # Restore valid state
        if orig_state is not None:
            DB_OAUTH_INDEX_STATES[test_db_name] = orig_state
        else:
            DB_OAUTH_INDEX_STATES.pop(test_db_name, None)


# -------------------------------------------------------------------------
# Test 6.1.V: Only local interview_ai_test can automatically receive OAuth index creation
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_v_only_local_test_db_receives_automatic_index_creation():
    orig_test_db_state = DB_OAUTH_INDEX_STATES.get("interview_ai_test")

    try:
        # 1. Non-test DB name
        class FakeDbNonTest:
            name = "other_application_db"
            async def list_collection_names(self): return []

        state_non_test = await verify_or_create_oauth_indexes(FakeDbNonTest(), mongo_uri="mongodb://127.0.0.1:27017/other_application_db")
        assert state_non_test["valid"] is False
        assert state_non_test["status"] == "missing_refused_non_test_db"

        # 2. Remote MongoDB URI
        class FakeDbRemote:
            name = "interview_ai_test"
            async def list_collection_names(self): return []

        state_remote = await verify_or_create_oauth_indexes(FakeDbRemote(), mongo_uri="mongodb://remote-db.atlas.com:27017/interview_ai_test")
        assert state_remote["valid"] is False
        assert state_remote["status"] == "missing_refused_remote_host"
    finally:
        # Restore valid interview_ai_test state so other tests are not poisoned
        if orig_test_db_state is not None:
            DB_OAUTH_INDEX_STATES["interview_ai_test"] = orig_test_db_state
        else:
            DB_OAUTH_INDEX_STATES.pop("interview_ai_test", None)
        DB_OAUTH_INDEX_STATES.pop("other_application_db", None)


# -------------------------------------------------------------------------
# Test 6.1.W: interview_ai and remote databases remain unchanged
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_1_w_dev_db_interview_ai_remains_read_only():
    class FakeDevDb:
        name = "interview_ai"
        async def list_collection_names(self): return []

    dev_state = await verify_or_create_oauth_indexes(FakeDevDb(), mongo_uri="mongodb://127.0.0.1:27017/interview_ai")
    assert dev_state["valid"] is False
    assert dev_state["status"] == "missing_protected_dev_db"

    # Verify safety guard strictly prohibits operations against interview_ai
    import core.database as db_module
    with pytest.raises(RuntimeError):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    # Assert active database is strictly the isolated test database
    active_motor = db_module.get_database()
    assert active_motor.name == "interview_ai_test"
