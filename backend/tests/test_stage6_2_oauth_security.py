import sys
import time
import base64
import hashlib
import secrets
from pathlib import Path
from datetime import datetime, timedelta, timezone

import pytest
import jwt
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError
from fastapi.testclient import TestClient
from fastapi import Request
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
from core.security import hash_password, create_access_token, decode_token, is_user_active
from services_py.oauth_service import oauth_service, OAuthService, COOKIE_NAME_BINDING
from routers.auth import is_secure_cookie_required

TEST_DB_NAME = "interview_ai_test"

TEST_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
TEST_PUBLIC_KEY = TEST_PRIVATE_KEY.public_key()
TEST_CLIENT_ID = "mock-google-client-id-stage6-2.apps.googleusercontent.com"
TEST_CLIENT_SECRET = "mock-google-client-secret-stage6-2"

def create_mock_id_token(claims: dict, private_key=TEST_PRIVATE_KEY, kid="stage6-2-kid") -> str:
    now_epoch = int(time.time())
    default_claims = {
        "iss": "https://accounts.google.com",
        "aud": TEST_CLIENT_ID,
        "sub": "google-user-sub-stage6-2",
        "email": "candidate.stage6_2@test.com",
        "email_verified": True,
        "name": "Stage 6.2 Candidate",
        "iat": now_epoch,
        "exp": now_epoch + 3600,
    }
    merged = {**default_claims, **claims}
    return jwt.encode(merged, private_key, algorithm="RS256", headers={"kid": kid})

@pytest.fixture(scope="module", autouse=True)
def setup_stage6_2_env():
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
# Test 6.2.A: New exchange-ticket document contains NO application JWT
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_a_ticket_doc_contains_no_application_jwt():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "No JWT Test User",
        "email": f"no_jwt_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)
    ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()

    doc = await db["oauth_tickets"].find_one({"ticketHash": ticket_hash})
    assert doc is not None
    assert "token" not in doc, "Ticket document must NEVER persist 'token'"
    assert "jwt" not in doc, "Ticket document must NEVER persist 'jwt'"
    assert "accessToken" not in doc
    assert "refreshToken" not in doc


# -------------------------------------------------------------------------
# Test 6.2.B: New exchange-ticket document contains NO Google tokens or secrets
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_b_ticket_doc_contains_no_provider_tokens_or_secrets():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "No Secrets User",
        "email": f"no_secrets_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)
    ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()

    doc = await db["oauth_tickets"].find_one({"ticketHash": ticket_hash})
    assert doc is not None

    prohibited_keys = [
        "access_token", "accessToken",
        "id_token", "idToken",
        "refresh_token", "refreshToken",
        "client_secret", "clientSecret",
        "code_verifier", "codeVerifier",
        "claims", "profile"
    ]
    for key in prohibited_keys:
        assert key not in doc, f"Ticket document must NEVER persist '{key}'"


# -------------------------------------------------------------------------
# Test 6.2.C: Successful same-browser redemption issues standard JWT format
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_c_same_browser_redemption_issues_standard_jwt():
    db = get_database()
    test_email = f"same_browser_{secrets.token_hex(4)}@test.com"
    user_res = await db["users"].insert_one({
        "name": "Legitimate Candidate",
        "email": test_email,
        "password": "",
        "authProvider": "google",
        "role": "student"
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.post("/api/auth/google/exchange", json={"code": ticket})

    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert "data" in body
    data = body["data"]

    # Verify standard JWT structure and valid decode
    token = data["token"]
    assert isinstance(token, str) and len(token) > 20
    payload = decode_token(token)
    assert payload["id"] == user_id

    # Verify user structure
    user_obj = data["user"]
    assert user_obj["_id"] == user_id
    assert user_obj["email"] == test_email
    assert "password" not in user_obj


# -------------------------------------------------------------------------
# Test 6.2.D: Different browser cannot redeem a valid ticket
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_d_cross_browser_redemption_blocked():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Theft Target User",
        "email": f"theft_target_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    legit_binding = secrets.token_urlsafe(32)
    attacker_binding = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, legit_binding)

    client = TestClient(app)
    # Attempt 1: Completely missing cookie
    res_no_cookie = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert res_no_cookie.status_code == 400
    assert "cookie" in res_no_cookie.json()["detail"]["message"].lower() or "binding" in res_no_cookie.json()["detail"]["message"].lower()

    # Attempt 2: Mismatched browser binding
    client.cookies.set(COOKIE_NAME_BINDING, attacker_binding)
    res_attacker = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert res_attacker.status_code == 400
    assert "cross-browser" in res_attacker.json()["detail"]["message"].lower() or "different browser" in res_attacker.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.2.E: Expired ticket is rejected
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_e_expired_ticket_rejected():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Expired Ticket User",
        "email": f"expired_user_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = secrets.token_urlsafe(32)
    ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()
    now = datetime.utcnow()

    # Expired 15 seconds ago
    await db["oauth_tickets"].insert_one({
        "ticketHash": ticket_hash,
        "browserBindingId": binding_id,
        "userId": user_id,
        "consumed": False,
        "used": False,
        "createdAt": now - timedelta(seconds=75),
        "expiresAt": now - timedelta(seconds=15)
    })

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert res.status_code == 400
    assert "expired" in res.json()["detail"]["message"].lower() or "invalid" in res.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.2.F: Replayed ticket is rejected
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_f_replayed_ticket_rejected():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Replay Ticket User",
        "email": f"replay_user_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)

    # First redemption: Success
    r1 = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r1.status_code == 200

    # Second redemption: Replay rejected
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    r2 = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r2.status_code == 400
    assert "already" in r2.json()["detail"]["message"].lower() or "invalid" in r2.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test 6.2.G: Concurrent redemption attempts allow exactly one exchange
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_g_concurrent_redemption_atomically_single_use():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Concurrent Ticket User",
        "email": f"concurrent_user_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)

    import asyncio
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
# Test 6.2.H: Failed JWT generation leaves ticket consumed (cannot be reused)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_h_failed_jwt_generation_leaves_ticket_consumed():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Signing Failure User",
        "email": f"signing_failure_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)
    ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()

    from unittest.mock import patch
    from fastapi import HTTPException

    # Simulate catastrophic failure during JWT signing
    with patch("services_py.oauth_service.create_access_token", side_effect=RuntimeError("Cryptographic engine error")):
        with pytest.raises(HTTPException) as exc:
            await oauth_service.consume_exchange_ticket(ticket, binding_id)
        assert exc.value.status_code == 500

    # Verify ticket state in DB: Must be consumed
    doc = await db["oauth_tickets"].find_one({"ticketHash": ticket_hash})
    assert doc is not None
    assert doc.get("consumed") is True

    # Attempt redemption now that JWT generator is normal again: must be rejected as already consumed!
    with pytest.raises(HTTPException) as exc2:
        await oauth_service.consume_exchange_ticket(ticket, binding_id)
    assert exc2.value.status_code == 400
    assert "already" in exc2.value.detail["message"].lower() or "invalid" in exc2.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test 6.2.I: Wrong browser-binding on state does NOT consume legitimate transaction
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_i_wrong_browser_binding_preserves_legitimate_transaction():
    db = get_database()
    state = "state-preserve-" + secrets.token_urlsafe(16)
    legit_binding = secrets.token_urlsafe(32)
    attacker_binding = secrets.token_urlsafe(32)
    now = datetime.utcnow()

    await db["oauth_transactions"].insert_one({
        "state": state,
        "nonce": "test-nonce-preserve",
        "codeVerifier": "verifier-preserve",
        "browserBindingId": legit_binding,
        "used": False,
        "createdAt": now,
        "expiresAt": now + timedelta(minutes=10)
    })

    from fastapi import HTTPException
    # Attacker attempts to consume with wrong cookie
    with pytest.raises(HTTPException) as exc:
        await oauth_service.consume_transaction(state, attacker_binding)
    assert exc.value.status_code == 400

    # CRITICAL: Verify transaction in DB has used == False (legitimate user not knocked out!)
    tx_after = await db["oauth_transactions"].find_one({"state": state})
    assert tx_after is not None
    assert tx_after["used"] is False, "Legitimate transaction must NOT be marked used on mismatched cookie!"

    # Legitimate user now presents state with legitimate cookie: succeeds!
    consumed = await oauth_service.consume_transaction(state, legit_binding)
    assert consumed["state"] == state
    tx_final = await db["oauth_transactions"].find_one({"state": state})
    assert tx_final["used"] is True


# -------------------------------------------------------------------------
# Test 6.2.J: Valid browser-bound state can be consumed only once
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_j_valid_state_consumed_only_once():
    db = get_database()
    state = "state-once-" + secrets.token_urlsafe(16)
    binding = secrets.token_urlsafe(32)
    now = datetime.utcnow()

    await db["oauth_transactions"].insert_one({
        "state": state,
        "nonce": "test-nonce-once",
        "codeVerifier": "verifier-once",
        "browserBindingId": binding,
        "used": False,
        "createdAt": now,
        "expiresAt": now + timedelta(minutes=10)
    })

    # First consumption: Success
    tx1 = await oauth_service.consume_transaction(state, binding)
    assert tx1["state"] == state

    # Second consumption: Replay attack error
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        await oauth_service.consume_transaction(state, binding)
    assert exc.value.status_code == 400
    assert "already" in exc.value.detail["message"].lower() or "replay" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test 6.2.K: Production cookie configuration includes Secure=True
# -------------------------------------------------------------------------
def test_6_2_k_production_cookie_configuration_enforces_secure():
    class MockRequest:
        url = type("URL", (), {"scheme": "http"})()
        headers = {}

    orig_env = settings.ENV
    try:
        # In production, Secure must be True even if request scheme appears as http (e.g. behind proxy)
        settings.ENV = "production"
        assert is_secure_cookie_required(MockRequest()) is True

        settings.ENV = "prod"
        assert is_secure_cookie_required(MockRequest()) is True
    finally:
        settings.ENV = orig_env


# -------------------------------------------------------------------------
# Test 6.2.L: Local development cookie configuration restricted to localhost
# -------------------------------------------------------------------------
def test_6_2_l_local_dev_cookie_configuration_allows_http_on_localhost():
    class MockHttpRequest:
        url = type("URL", (), {"scheme": "http"})()
        headers = {}

    class MockHttpsRequest:
        url = type("URL", (), {"scheme": "https"})()
        headers = {}

    orig_env = settings.ENV
    try:
        settings.ENV = "development"
        # Over plain HTTP in development: Secure is False (allows local developer testing)
        assert is_secure_cookie_required(MockHttpRequest()) is False

        # Over HTTPS even in development: Secure is True
        assert is_secure_cookie_required(MockHttpsRequest()) is True
    finally:
        settings.ENV = orig_env


# -------------------------------------------------------------------------
# Test 6.2.M: CORS does not allow wildcard origins with credentials
# -------------------------------------------------------------------------
def test_6_2_m_cors_no_wildcard_with_credentials():
    from fastapi.middleware.cors import CORSMiddleware
    cors_mw = None
    for mw in app.user_middleware:
        if mw.cls == CORSMiddleware:
            cors_mw = mw
            break

    assert cors_mw is not None, "CORSMiddleware must be configured on application"
    kwargs = cors_mw.kwargs
    allow_credentials = kwargs.get("allow_credentials")
    allow_origins = kwargs.get("allow_origins", [])

    assert allow_credentials is True, "allow_credentials must be True"
    assert "*" not in allow_origins, "Wildcard '*' origin is strictly forbidden when credentials are enabled"
    assert len(allow_origins) > 0, "Explicit list of allowed origins must be configured"


# -------------------------------------------------------------------------
# Test 6.2.N: Exchange response does not disclose secrets or provider tokens
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_n_exchange_response_contains_no_secrets():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Secret Audit User",
        "email": f"secret_audit_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert res.status_code == 200

    data = res.json()["data"]
    # Check top-level data
    forbidden_keys = [
        "ticketHash", "browserBindingId", "client_secret", "clientSecret",
        "code_verifier", "codeVerifier", "id_token", "access_token"
    ]
    for key in forbidden_keys:
        assert key not in data, f"Key '{key}' disclosed in exchange response data"
        assert key not in data["user"], f"Key '{key}' disclosed in exchange response user"


# -------------------------------------------------------------------------
# Test 6.2.O: User deactivated after ticket creation cannot receive a JWT
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_o_deactivated_after_ticket_creation_cannot_redeem():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Deactivated After Ticket User",
        "email": f"deact_after_ticket_{secrets.token_hex(4)}@test.com",
        "password": "",
        "isActive": True,
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    # 1. Ticket created while user was active
    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)
    ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()

    # 2. User is deactivated before ticket redemption
    await db["users"].update_one(
        {"_id": to_object_id(user_id)},
        {"$set": {"isActive": False, "deactivated": True}}
    )

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.post("/api/auth/google/exchange", json={"code": ticket})

    # Must be rejected with HTTP 401
    assert res.status_code == 401
    assert "deactivated" in res.json()["detail"]["message"].lower() or "inactive" in res.json()["detail"]["message"].lower()

    # Verify ticket in DB remains consumed (consumed == True)
    ticket_doc = await db["oauth_tickets"].find_one({"ticketHash": ticket_hash})
    assert ticket_doc is not None
    assert ticket_doc.get("consumed") is True

    # Account remains deactivated (never silently reactivated)
    user_doc = await db["users"].find_one({"_id": to_object_id(user_id)})
    assert user_doc["isActive"] is False
    assert user_doc["deactivated"] is True


# -------------------------------------------------------------------------
# Test 6.2.P: Existing password login remains functional
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_p_password_login_functional():
    db = get_database()
    test_email = f"pwd_user_6_2_{secrets.token_hex(4)}@test.com"
    pwd = "StrongSecurePassword123!"

    await db["users"].insert_one({
        "name": "Password Login User 6.2",
        "email": test_email,
        "password": hash_password(pwd),
        "authProvider": "local",
        "isActive": True
    })

    client = TestClient(app)
    # Valid login
    res_valid = client.post("/api/auth/login", json={"email": test_email, "password": pwd})
    assert res_valid.status_code == 200
    assert "token" in res_valid.json()["data"]

    # Invalid login
    res_invalid = client.post("/api/auth/login", json={"email": test_email, "password": "WrongPassword!"})
    assert res_invalid.status_code == 401


# -------------------------------------------------------------------------
# Test 6.2.Q: Existing JWT-protected routes remain functional
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_q_jwt_protected_routes_functional():
    db = get_database()
    test_email = f"profile_route_{secrets.token_hex(4)}@test.com"
    user_res = await db["users"].insert_one({
        "name": "Profile Route User",
        "email": test_email,
        "password": "",
        "authProvider": "google",
        "isActive": True,
        "role": "student"
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    # Acquire JWT via OAuth exchange
    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)
    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res_ex = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert res_ex.status_code == 200
    jwt_token = res_ex.json()["data"]["token"]

    # Access protected route with Bearer token
    res_prof = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {jwt_token}"})
    assert res_prof.status_code == 200
    assert res_prof.json()["data"]["user"]["email"] == test_email

    # Access without Bearer token: 401
    res_unauth = client.get("/api/auth/profile")
    assert res_unauth.status_code == 401


# -------------------------------------------------------------------------
# Test 6.2.R: OAuth ticket persistence contains only permitted metadata fields
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_6_2_r_ticket_persistence_metadata_fields_strictly_scoped():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Metadata Audit User",
        "email": f"meta_audit_{secrets.token_hex(4)}@test.com",
        "password": "",
        "authProvider": "google"
    })
    user_id = str(user_res.inserted_id)
    binding_id = secrets.token_urlsafe(32)

    ticket = await oauth_service.create_exchange_ticket(user_id, binding_id)
    ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()

    doc = await db["oauth_tickets"].find_one({"ticketHash": ticket_hash})
    assert doc is not None

    allowed_keys = {
        "_id",
        "ticketHash",
        "browserBindingId",
        "userId",
        "consumed",
        "used",
        "createdAt",
        "expiresAt"
    }
    actual_keys = set(doc.keys())
    assert actual_keys.issubset(allowed_keys), f"Disallowed fields detected in ticket doc: {actual_keys - allowed_keys}"


# -------------------------------------------------------------------------
# Test 6.2.S: No JWT or ticket values appear in application logging
# -------------------------------------------------------------------------
def test_6_2_s_no_jwt_or_ticket_in_logging():
    oauth_service_src = Path("backend/services_py/oauth_service.py").read_text(encoding="utf-8")
    auth_router_src = Path("backend/routers/auth.py").read_text(encoding="utf-8")

    # Assert no logging statement outputs raw ticket, JWT token, or PKCE verifier
    forbidden_log_patterns = [
        'logger.info(f"{ticket}")',
        'logger.info(f"{raw_ticket}")',
        'logger.info(ticket)',
        'logger.info(f"{jwt_token}")',
        'logger.info(jwt_token)',
        'logger.info(f"{code_verifier}")',
        'logger.info(code_verifier)',
        'logger.debug(ticket)',
        'logger.debug(jwt_token)',
        'logger.warning(ticket)',
        'logger.warning(jwt_token)'
    ]
    for pattern in forbidden_log_patterns:
        assert pattern not in oauth_service_src, f"Sensitive log pattern found in oauth_service.py: {pattern}"
        assert pattern not in auth_router_src, f"Sensitive log pattern found in auth.py: {pattern}"
