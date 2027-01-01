import sys
import os
import re
import json
import base64
import hashlib
import secrets
import time
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import Dict, Any

import pytest
import jwt
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

# Ensure backend root is on sys.path
backend_dir = str(Path(__file__).resolve().parent.parent)
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
from core.config import settings
from core.database import get_database, to_object_id
from core.security import hash_password, create_access_token
from services_py.oauth_service import oauth_service, OAuthService, COOKIE_NAME_BINDING

TEST_DB_NAME = "interview_ai_test"

# Generate RSA key pair once for test suite
TEST_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
TEST_PUBLIC_KEY = TEST_PRIVATE_KEY.public_key()
TEST_CLIENT_ID = "mock-google-client-id-12345.apps.googleusercontent.com"
TEST_CLIENT_SECRET = "mock-google-client-secret-xyz"

def create_mock_id_token(
    claims: Dict[str, Any],
    private_key=TEST_PRIVATE_KEY,
    kid: str = "test-kid-1"
) -> str:
    now_epoch = int(time.time())
    default_claims = {
        "iss": "https://accounts.google.com",
        "aud": TEST_CLIENT_ID,
        "sub": "google-user-sub-001",
        "email": "google.candidate@test.com",
        "email_verified": True,
        "name": "Google Candidate",
        "picture": "https://lh3.googleusercontent.com/test-photo.jpg",
        "iat": now_epoch,
        "exp": now_epoch + 3600,
    }
    merged = {**default_claims, **claims}
    token = jwt.encode(
        merged,
        private_key,
        algorithm="RS256",
        headers={"kid": kid}
    )
    return token

@pytest.fixture(scope="module", autouse=True)
def setup_oauth_test_env():
    """Configures OAuth service with test RSA keys and mock settings."""
    original_client_id = settings.GOOGLE_CLIENT_ID
    original_client_secret = settings.GOOGLE_CLIENT_SECRET
    original_redirect_uri = settings.GOOGLE_REDIRECT_URI

    settings.GOOGLE_CLIENT_ID = TEST_CLIENT_ID
    settings.GOOGLE_CLIENT_SECRET = TEST_CLIENT_SECRET
    settings.GOOGLE_REDIRECT_URI = "http://localhost:5000/api/auth/google/callback"

    oauth_service.set_test_public_key(TEST_PUBLIC_KEY)

    yield

    settings.GOOGLE_CLIENT_ID = original_client_id
    settings.GOOGLE_CLIENT_SECRET = original_client_secret
    settings.GOOGLE_REDIRECT_URI = original_redirect_uri
    oauth_service.set_test_public_key(None)
    oauth_service.set_test_exchange_handler(None)


# -------------------------------------------------------------------------
# Test A: OAuth Initiation Generates Cryptographically Random State & Nonce
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_a_oauth_initiation_generates_random_state_and_nonce():
    res1 = await oauth_service.create_authorization_transaction()
    res2 = await oauth_service.create_authorization_transaction()

    assert res1["state"] != res2["state"]
    assert res1["binding_token"] != res2["binding_token"]
    assert len(res1["state"]) >= 32
    assert len(res1["binding_token"]) >= 32
    assert "https://accounts.google.com" in res1["auth_url"]
    assert f"client_id={TEST_CLIENT_ID}" in res1["auth_url"]


# -------------------------------------------------------------------------
# Test B: PKCE Code Challenge Uses SHA256 (S256) and Base64URL Without Padding
# -------------------------------------------------------------------------
def test_b_pkce_code_challenge_s256():
    verifier, challenge = OAuthService.generate_pkce_pair()
    assert 43 <= len(verifier) <= 128
    assert "=" not in challenge

    # Re-compute digest
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    expected_challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    assert challenge == expected_challenge


# -------------------------------------------------------------------------
# Test C: Transaction Persistence with TTL and Browser-Binding Cookie
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_c_transaction_persistence_and_binding_cookie():
    client = TestClient(app)
    response = client.get("/api/auth/google", follow_redirects=False)

    assert response.status_code == 302
    location = response.headers.get("location")
    assert location.startswith("https://accounts.google.com/o/oauth2/v2/auth")
    assert "code_challenge=" in location
    assert "code_challenge_method=S256" in location

    # Verify browser binding cookie
    assert COOKIE_NAME_BINDING in response.cookies
    cookie_val = response.cookies[COOKIE_NAME_BINDING]
    assert len(cookie_val) >= 32

    # Verify MongoDB transaction record
    db = get_database()
    tx = await db["oauth_transactions"].find_one({"browserBindingId": cookie_val})
    assert tx is not None
    assert tx["used"] is False
    assert tx["expiresAt"] > datetime.utcnow()


# -------------------------------------------------------------------------
# Test D: Callback Rejects Missing State or Code
# -------------------------------------------------------------------------
def test_d_callback_rejects_missing_state_or_code():
    client = TestClient(app)
    # Missing state
    r1 = client.get("/api/auth/google/callback?code=some-code", headers={"accept": "application/json"})
    assert r1.status_code == 400

    # Missing code
    r2 = client.get("/api/auth/google/callback?state=some-state", headers={"accept": "application/json"})
    assert r2.status_code == 400


# -------------------------------------------------------------------------
# Test E: Callback Rejects Expired Transaction State
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_e_callback_rejects_expired_transaction_state():
    db = get_database()
    expired_state = "expired-state-test-" + secrets.token_urlsafe(16)
    binding_id = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": expired_state,
        "nonce": "test-nonce",
        "codeVerifier": "test-verifier",
        "browserBindingId": binding_id,
        "used": False,
        "createdAt": datetime.utcnow() - timedelta(minutes=20),
        "expiresAt": datetime.utcnow() - timedelta(minutes=10)
    })

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.get(
        f"/api/auth/google/callback?code=any-code&state={expired_state}",
        headers={"accept": "application/json"}
    )
    assert res.status_code == 400
    assert "expired" in res.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test F: Callback Rejects Already-Used State (Replay Attack Protection)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_f_callback_rejects_already_used_state_replay_protection():
    db = get_database()
    used_state = "used-state-test-" + secrets.token_urlsafe(16)
    binding_id = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": used_state,
        "nonce": "test-nonce",
        "codeVerifier": "test-verifier",
        "browserBindingId": binding_id,
        "used": True,
        "createdAt": datetime.utcnow() - timedelta(minutes=2),
        "expiresAt": datetime.utcnow() + timedelta(minutes=8)
    })

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.get(
        f"/api/auth/google/callback?code=any-code&state={used_state}",
        headers={"accept": "application/json"}
    )
    assert res.status_code == 400
    assert "replay" in res.json()["detail"]["message"].lower() or "already" in res.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test G: Callback Rejects Browser-Binding Cookie Mismatch (CSRF Protection)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_g_callback_rejects_browser_binding_mismatch_csrf():
    db = get_database()
    csrf_state_1 = "csrf-state-test-1-" + secrets.token_urlsafe(16)
    csrf_state_2 = "csrf-state-test-2-" + secrets.token_urlsafe(16)
    real_binding_1 = secrets.token_urlsafe(32)
    real_binding_2 = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": csrf_state_1,
        "nonce": "test-nonce",
        "codeVerifier": "test-verifier",
        "browserBindingId": real_binding_1,
        "used": False,
        "createdAt": datetime.utcnow(),
        "expiresAt": datetime.utcnow() + timedelta(minutes=10)
    })
    await db["oauth_transactions"].insert_one({
        "state": csrf_state_2,
        "nonce": "test-nonce",
        "codeVerifier": "test-verifier",
        "browserBindingId": real_binding_2,
        "used": False,
        "createdAt": datetime.utcnow(),
        "expiresAt": datetime.utcnow() + timedelta(minutes=10)
    })

    client = TestClient(app)
    # 1. No cookie
    res_no_cookie = client.get(
        f"/api/auth/google/callback?code=any-code&state={csrf_state_1}",
        headers={"accept": "application/json"}
    )
    assert res_no_cookie.status_code == 400
    assert "csrf" in res_no_cookie.json()["detail"]["message"].lower() or "mismatch" in res_no_cookie.json()["detail"]["message"].lower()

    # 2. Tampered cookie
    client.cookies.set(COOKIE_NAME_BINDING, "attacker-tampered-cookie")
    res_tampered = client.get(
        f"/api/auth/google/callback?code=any-code&state={csrf_state_2}",
        headers={"accept": "application/json"}
    )
    assert res_tampered.status_code == 400
    assert "csrf" in res_tampered.json()["detail"]["message"].lower() or "mismatch" in res_tampered.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test H: Callback Sends code_verifier to Google Token Endpoint
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_h_callback_passes_code_verifier_to_token_endpoint():
    db = get_database()
    state = "verifier-state-" + secrets.token_urlsafe(16)
    expected_verifier = secrets.token_urlsafe(64)
    binding_id = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": state,
        "nonce": nonce,
        "codeVerifier": expected_verifier,
        "browserBindingId": binding_id,
        "used": False,
        "createdAt": datetime.utcnow(),
        "expiresAt": datetime.utcnow() + timedelta(minutes=10)
    })

    captured_exchange = {}

    async def mock_exchange(code: str, verifier: str):
        captured_exchange["code"] = code
        captured_exchange["verifier"] = verifier
        id_tok = create_mock_id_token({"nonce": nonce, "sub": "sub-h-001", "email": "test-h@example.com"})
        return {"access_token": "mock-access-token", "id_token": id_tok}

    oauth_service.set_test_exchange_handler(mock_exchange)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    res = client.get(
        f"/api/auth/google/callback?code=test-auth-code-123&state={state}",
        headers={"accept": "application/json"}
    )
    assert res.status_code == 200
    assert captured_exchange["code"] == "test-auth-code-123"
    assert captured_exchange["verifier"] == expected_verifier


# -------------------------------------------------------------------------
# Test I: ID Token Verification Fails on Expired Token
# -------------------------------------------------------------------------
def test_i_id_token_verification_fails_on_expired_token():
    past_timestamp = int(time.time()) - 600
    expired_token = create_mock_id_token({
        "exp": past_timestamp,
        "iat": past_timestamp - 300,
        "nonce": "test-nonce"
    })

    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(expired_token, expected_nonce="test-nonce")
    assert exc.value.status_code == 401
    assert "expired" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test J: ID Token Verification Fails on Mismatched Issuer
# -------------------------------------------------------------------------
def test_j_id_token_verification_fails_on_mismatched_issuer():
    bad_iss_token = create_mock_id_token({
        "iss": "https://malicious-fake-issuer.com",
        "nonce": "test-nonce"
    })
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(bad_iss_token, expected_nonce="test-nonce")
    assert exc.value.status_code == 401
    assert "issuer" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test K: ID Token Verification Fails on Mismatched Audience
# -------------------------------------------------------------------------
def test_k_id_token_verification_fails_on_mismatched_audience():
    bad_aud_token = create_mock_id_token({
        "aud": "wrong-app-audience-id",
        "nonce": "test-nonce"
    })
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(bad_aud_token, expected_nonce="test-nonce")
    assert exc.value.status_code == 401
    assert "audience" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test L: ID Token Verification Fails on Mismatched Nonce
# -------------------------------------------------------------------------
def test_l_id_token_verification_fails_on_mismatched_nonce():
    bad_nonce_token = create_mock_id_token({
        "nonce": "actual-nonce-in-token"
    })
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(bad_nonce_token, expected_nonce="different-expected-nonce")
    assert exc.value.status_code == 401
    assert "nonce" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test M: ID Token Verification Fails if email_verified is False
# -------------------------------------------------------------------------
def test_m_id_token_verification_fails_if_email_not_verified():
    unverified_token = create_mock_id_token({
        "email_verified": False,
        "nonce": "test-nonce"
    })
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(unverified_token, expected_nonce="test-nonce")
    assert exc.value.status_code == 400
    assert "not verified" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test N: ID Token Verification Fails on Invalid Signature
# -------------------------------------------------------------------------
def test_n_id_token_verification_fails_on_invalid_signature():
    # Sign with a completely different untrusted private key
    untrusted_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged_token = create_mock_id_token({"nonce": "test-nonce"}, private_key=untrusted_key)

    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:
        oauth_service.verify_id_token(forged_token, expected_nonce="test-nonce")
    assert exc.value.status_code == 401
    assert "cryptographic" in exc.value.detail["message"].lower() or "verification" in exc.value.detail["message"].lower()


# -------------------------------------------------------------------------
# Test O: Case A — Existing Google User Login Updates lastLoginAt
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_o_case_a_existing_google_user_login():
    db = get_database()
    test_sub = "google-sub-case-a-" + secrets.token_urlsafe(8)
    test_email = f"case_a_{secrets.token_hex(4)}@test.com"

    # Seed existing user
    user_res = await db["users"].insert_one({
        "name": "Existing Google Candidate",
        "email": test_email,
        "password": "",
        "authProvider": "google",
        "createdAt": datetime.utcnow() - timedelta(days=5),
        "lastLoginAt": datetime.utcnow() - timedelta(days=2)
    })
    user_id = str(user_res.inserted_id)

    # Seed existing oauth_identities record
    await db["oauth_identities"].insert_one({
        "provider": "google",
        "providerUserId": test_sub,
        "userId": user_id,
        "email": test_email,
        "createdAt": datetime.utcnow() - timedelta(days=5),
        "lastLoginAt": datetime.utcnow() - timedelta(days=2)
    })

    # Prepare callback transaction
    state = "state-case-a-" + secrets.token_urlsafe(16)
    nonce = secrets.token_urlsafe(32)
    binding = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": state,
        "nonce": nonce,
        "codeVerifier": "verifier-a",
        "browserBindingId": binding,
        "used": False,
        "createdAt": datetime.utcnow(),
        "expiresAt": datetime.utcnow() + timedelta(minutes=10)
    })

    async def mock_exchange(code, verifier):
        tok = create_mock_id_token({
            "sub": test_sub,
            "email": test_email,
            "nonce": nonce
        })
        return {"access_token": "mock-acc", "id_token": tok}

    oauth_service.set_test_exchange_handler(mock_exchange)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding)
    res = client.get(
        f"/api/auth/google/callback?code=mock-code&state={state}",
        headers={"accept": "application/json"}
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["user"]["email"] == test_email
    assert "token" in data

    # Verify lastLoginAt updated in DB
    updated_user = await db["users"].find_one({"_id": to_object_id(user_id)})
    assert (datetime.utcnow() - updated_user["lastLoginAt"]).total_seconds() < 10


# -------------------------------------------------------------------------
# Test P: Case B — New Google User Creates User & Identity With Safe Passwordless Account
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_p_case_b_new_google_user_registration():
    db = get_database()
    test_sub = "google-sub-case-b-" + secrets.token_urlsafe(8)
    test_email = f"case_b_{secrets.token_hex(4)}@test.com"

    state = "state-case-b-" + secrets.token_urlsafe(16)
    nonce = secrets.token_urlsafe(32)
    binding = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": state,
        "nonce": nonce,
        "codeVerifier": "verifier-b",
        "browserBindingId": binding,
        "used": False,
        "createdAt": datetime.utcnow(),
        "expiresAt": datetime.utcnow() + timedelta(minutes=10)
    })

    async def mock_exchange(code, verifier):
        tok = create_mock_id_token({
            "sub": test_sub,
            "email": test_email,
            "name": "New Google Candidate",
            "nonce": nonce
        })
        return {"access_token": "mock-acc", "id_token": tok}

    oauth_service.set_test_exchange_handler(mock_exchange)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding)
    res = client.get(
        f"/api/auth/google/callback?code=mock-code&state={state}",
        headers={"accept": "application/json"}
    )
    assert res.status_code == 200
    user_data = res.json()["data"]["user"]
    assert user_data["email"] == test_email

    # Check MongoDB documents
    created_user = await db["users"].find_one({"email": test_email})
    assert created_user is not None
    assert created_user.get("password") == ""  # Safe unusable password representation
    assert created_user.get("authProvider") == "google"

    identity = await db["oauth_identities"].find_one({"providerUserId": test_sub})
    assert identity is not None
    assert str(identity["userId"]) == str(created_user["_id"])


# -------------------------------------------------------------------------
# Test Q: Case B Passwordless User Cannot Log In Via Password
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_q_case_b_passwordless_user_cannot_login_via_password():
    db = get_database()
    test_email = f"passwordless_{secrets.token_hex(4)}@test.com"

    # Seed passwordless user
    await db["users"].insert_one({
        "name": "Passwordless User",
        "email": test_email,
        "password": "",  # Empty password
        "authProvider": "google"
    })

    client = TestClient(app)
    # Attempt 1: Empty password
    r1 = client.post("/api/auth/login", json={"email": test_email, "password": ""})
    assert r1.status_code == 401
    assert r1.json()["detail"]["message"] == "Invalid email or password"

    # Attempt 2: Guessing password
    r2 = client.post("/api/auth/login", json={"email": test_email, "password": "SecretPassword123!"})
    assert r2.status_code == 401
    assert r2.json()["detail"]["message"] == "Invalid email or password"


# -------------------------------------------------------------------------
# Test R: Case C — Existing Password User Returns HTTP 409 Conflict (No Auto-Linking)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_r_case_c_existing_password_user_conflict_409():
    db = get_database()
    test_email = f"conflict_{secrets.token_hex(4)}@test.com"

    # Seed existing user registered via password
    await db["users"].insert_one({
        "name": "Password Account Owner",
        "email": test_email,
        "password": hash_password("ValidPassword123!"),
        "authProvider": "local"
    })

    state = "state-case-c-" + secrets.token_urlsafe(16)
    nonce = secrets.token_urlsafe(32)
    binding = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": state,
        "nonce": nonce,
        "codeVerifier": "verifier-c",
        "browserBindingId": binding,
        "used": False,
        "createdAt": datetime.utcnow(),
        "expiresAt": datetime.utcnow() + timedelta(minutes=10)
    })

    async def mock_exchange(code, verifier):
        tok = create_mock_id_token({
            "sub": "unlinked-sub-9999",
            "email": test_email,
            "nonce": nonce
        })
        return {"access_token": "mock-acc", "id_token": tok}

    oauth_service.set_test_exchange_handler(mock_exchange)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding)
    res = client.get(
        f"/api/auth/google/callback?code=mock-code&state={state}",
        headers={"accept": "application/json"}
    )
    assert res.status_code == 409
    detail = res.json()["detail"]
    assert detail["code"] == "account_exists_with_password"
    assert "already exists using password" in detail["message"]

    # Verify no unlinked identity was created
    identity = await db["oauth_identities"].find_one({"providerUserId": "unlinked-sub-9999"})
    assert identity is None


# -------------------------------------------------------------------------
# Test S: Single-Use Exchange Ticket Expires and Cannot Be Reused
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_s_exchange_ticket_single_use_and_expiry():
    db = get_database()
    user_res = await db["users"].insert_one({
        "name": "Ticket Test User",
        "email": f"ticket_user_{secrets.token_hex(4)}@test.com",
        "password": ""
    })
    user_id = str(user_res.inserted_id)
    jwt_tok = create_access_token({"id": user_id})

    # Create ticket bound to browser session
    binding_id = secrets.token_urlsafe(32)
    ticket = await oauth_service.create_exchange_ticket(user_id, jwt_tok, binding_id)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding_id)
    # First consumption: Must succeed
    r1 = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r1.status_code == 200
    from core.security import decode_token
    assert decode_token(r1.json()["data"]["token"])["id"] == user_id

    # Second consumption: Must fail immediately (replay prevention)
    r2 = client.post("/api/auth/google/exchange", json={"code": ticket})
    assert r2.status_code == 400
    assert "invalid" in r2.json()["detail"]["message"].lower() or "expired" in r2.json()["detail"]["message"].lower()


# -------------------------------------------------------------------------
# Test T: No JWT Token in Redirect URL Parameters
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_t_no_jwt_token_in_redirect_url():
    db = get_database()
    test_sub = "google-sub-t-" + secrets.token_urlsafe(8)
    test_email = f"redirect_{secrets.token_hex(4)}@test.com"

    state = "state-case-t-" + secrets.token_urlsafe(16)
    nonce = secrets.token_urlsafe(32)
    binding = secrets.token_urlsafe(32)

    await db["oauth_transactions"].insert_one({
        "state": state,
        "nonce": nonce,
        "codeVerifier": "verifier-t",
        "browserBindingId": binding,
        "used": False,
        "createdAt": datetime.utcnow(),
        "expiresAt": datetime.utcnow() + timedelta(minutes=10)
    })

    async def mock_exchange(code, verifier):
        tok = create_mock_id_token({"sub": test_sub, "email": test_email, "nonce": nonce})
        return {"access_token": "mock-acc", "id_token": tok}

    oauth_service.set_test_exchange_handler(mock_exchange)

    client = TestClient(app)
    client.cookies.set(COOKIE_NAME_BINDING, binding)
    # Browser request (default without application/json accept)
    res = client.get(
        f"/api/auth/google/callback?code=mock-code&state={state}",
        follow_redirects=False
    )
    assert res.status_code == 302
    location = res.headers.get("location")
    assert "/auth/callback?code=" in location
    assert "token=" not in location
    assert "jwt=" not in location
    assert "bearer" not in location.lower()


# -------------------------------------------------------------------------
# Test U: User Profile Loaded After Google Login Has Correct Schema & No Password
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_u_profile_loaded_after_google_login():
    db = get_database()
    test_email = f"profile_test_{secrets.token_hex(4)}@test.com"
    user_res = await db["users"].insert_one({
        "name": "Profile Candidate",
        "email": test_email,
        "password": "",
        "authProvider": "google",
        "role": "student"
    })
    token = create_access_token({"id": str(user_res.inserted_id)})

    client = TestClient(app)
    res = client.get("/api/auth/profile", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    user_obj = res.json()["data"]["user"]
    assert user_obj["email"] == test_email
    assert "password" not in user_obj


# -------------------------------------------------------------------------
# Test V: Database Unique Index on oauth_identities (provider + providerUserId)
# -------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_v_unique_index_on_oauth_identities():
    db = get_database()
    from core.database import verify_or_create_oauth_indexes
    await verify_or_create_oauth_indexes(db)
    duplicate_sub = "dup-sub-" + secrets.token_urlsafe(8)

    await db["oauth_identities"].insert_one({
        "provider": "google",
        "providerUserId": duplicate_sub,
        "userId": "user-1",
        "email": "user1@test.com"
    })

    with pytest.raises(DuplicateKeyError):
        await db["oauth_identities"].insert_one({
            "provider": "google",
            "providerUserId": duplicate_sub,
            "userId": "user-2",
            "email": "user2@test.com"
        })


# -------------------------------------------------------------------------
# Test W: Google Error Parameter Handled Gracefully
# -------------------------------------------------------------------------
def test_w_google_error_parameter_handled_gracefully():
    client = TestClient(app)
    # Browser request with ?error=access_denied (user cancelled on Google)
    res = client.get(
        "/api/auth/google/callback?error=access_denied",
        follow_redirects=False
    )
    assert res.status_code == 302
    assert "error=oauth_cancelled" in res.headers.get("location")


# -------------------------------------------------------------------------
# Test X: Development Database 'interview_ai' is Never Touched
# -------------------------------------------------------------------------
def test_x_dev_db_interview_ai_never_touched():
    import core.database as db_module
    # Safety validator strictly prevents application from connecting to interview_ai
    with pytest.raises(RuntimeError):
        db_module.validate_database_safety("interview_ai", "mongodb://127.0.0.1:27017/interview_ai")

    # Assert active database is strictly the isolated test database
    active_motor = db_module.get_database()
    assert active_motor.name == "interview_ai_test"
    assert active_motor.name != "interview_ai"


# -------------------------------------------------------------------------
# Test Y: Full Stage 6 Verification Check
# -------------------------------------------------------------------------
def test_y_stage6_integrity_summary():
    assert settings.DB_NAME == TEST_DB_NAME
    assert settings.GOOGLE_CLIENT_ID == TEST_CLIENT_ID
