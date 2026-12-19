import os
import re
import time
import base64
import hashlib
import secrets
import logging
from core.secret_redaction import redact_secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, Optional, Tuple
from urllib.parse import urlencode

import httpx
import jwt
from jwt import PyJWKClient, PyJWKClientError
from pymongo.errors import DuplicateKeyError
from fastapi import HTTPException, status, Request

from core.config import settings
from core.database import get_database, to_object_id, serialize_doc
from core.security import create_access_token, is_user_active

logger = logging.getLogger("uvicorn.error")

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ["https://accounts.google.com", "accounts.google.com"]

COOKIE_NAME_BINDING = "ip_oauth_binding"
TRANSACTION_TTL_MINUTES = 10
EXCHANGE_TICKET_TTL_SECONDS = 60

class OAuthService:
    def __init__(self):
        self._jwks_client: Optional[PyJWKClient] = None
        self._custom_public_key: Any = None
        self._custom_exchange_handler: Any = None

    def get_jwks_client(self) -> PyJWKClient:
        if self._jwks_client is None:
            self._jwks_client = PyJWKClient(GOOGLE_JWKS_URL, cache_jwk_set=True, lifespan=3600)
        return self._jwks_client

    def set_test_public_key(self, public_key: Any):
        """Used in test environments for deterministic offline ID token verification."""
        self._custom_public_key = public_key

    def set_test_exchange_handler(self, handler: Any):
        """Used in test environments to mock Google token exchange endpoint."""
        self._custom_exchange_handler = handler

    @staticmethod
    def generate_pkce_pair() -> Tuple[str, str]:
        """
        Generates PKCE code_verifier and code_challenge using SHA256 (S256).
        The verifier is a cryptographically high-entropy random string (86 URL-safe characters).
        The challenge is Base64URL-encoded SHA256 digest without padding.
        """
        code_verifier = secrets.token_urlsafe(64)
        digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
        code_challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
        return code_verifier, code_challenge

    async def create_authorization_transaction(self, request: Optional[Request] = None) -> Dict[str, str]:
        """
        Creates a new OAuth transaction with PKCE and state/nonce protection.
        Persists transaction in MongoDB with short TTL and returns redirect URL and browser binding ID.
        """
        client_id = settings.GOOGLE_CLIENT_ID
        if not client_id:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"success": False, "message": "Google OAuth is not configured on this server."}
            )

        db = get_database()
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        code_verifier, code_challenge = self.generate_pkce_pair()
        browser_binding_id = secrets.token_urlsafe(32)

        now = datetime.utcnow()
        expires_at = now + timedelta(minutes=TRANSACTION_TTL_MINUTES)

        await db["oauth_transactions"].insert_one({
            "state": state,
            "nonce": nonce,
            "codeVerifier": code_verifier,
            "browserBindingId": browser_binding_id,
            "used": False,
            "createdAt": now,
            "expiresAt": expires_at
        })

        params = {
            "client_id": client_id,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "state": state,
            "nonce": nonce,
            "access_type": "online",
            "prompt": "select_account"
        }

        auth_url = f"{GOOGLE_AUTH_URL}?{urlencode(params)}"
        return {
            "auth_url": auth_url,
            "state": state,
            "binding_token": browser_binding_id
        }

    async def consume_transaction(self, state: str, browser_binding_cookie: Optional[str]) -> Dict[str, Any]:
        """
        Atomically finds and marks the OAuth transaction as used.
        Enforces state expiration, single-use replay protection, and browser-binding validation
        within the atomic query so that mismatched browser sessions are rejected WITHOUT
        consuming or invalidating another browser's legitimate transaction.
        """
        if not state:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Missing state parameter"}
            )

        if not browser_binding_cookie or not isinstance(browser_binding_cookie, str):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Browser session binding mismatch or missing security cookie (CSRF validation failed)."}
            )

        db = get_database()
        now = datetime.utcnow()

        # Atomic find and update: all conditions (state, browserBindingId, used=False, expiresAt > now) in single query
        transaction = await db["oauth_transactions"].find_one_and_update(
            {
                "state": state,
                "browserBindingId": browser_binding_cookie,
                "used": False,
                "expiresAt": {"$gt": now}
            },
            {"$set": {"used": True, "usedAt": now}}
        )

        if transaction:
            return transaction

        # If atomic consumption did not match, inspect why without modifying the record
        existing_tx = await db["oauth_transactions"].find_one({"state": state})
        if existing_tx:
            # If the browser cookie didn't match, reject CSRF but preserve legitimate transaction (used remains False)
            if existing_tx.get("browserBindingId") != browser_binding_cookie:
                logger.warning("[OAuth Security] Blocked OAuth state consumption from mismatched browser session (CSRF rejected, legitimate transaction preserved).")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"success": False, "message": "Browser session binding mismatch or missing security cookie (CSRF validation failed)."}
                )
            if existing_tx.get("used") is True:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"success": False, "message": "OAuth transaction state has already been consumed (replay attack detected)."}
                )
            if existing_tx.get("expiresAt") and existing_tx["expiresAt"] <= now:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"success": False, "message": "Invalid or expired OAuth state."}
                )

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Invalid or expired OAuth state."}
        )

    async def exchange_code_at_google(self, code: str, code_verifier: str) -> Dict[str, Any]:
        """
        Exchanges the authorization code and PKCE code_verifier with Google's token endpoint.
        """
        if self._custom_exchange_handler is not None:
            return await self._custom_exchange_handler(code, code_verifier)

        payload = {
            "code": code,
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "grant_type": "authorization_code",
            "code_verifier": code_verifier
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(GOOGLE_TOKEN_URL, data=payload)
                if res.status_code != 200:
                    logger.error(f"[OAuth] Google token exchange rejected: status={res.status_code}")
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail={"success": False, "message": "Google rejected the authorization code exchange."}
                    )
                return res.json()
        except httpx.RequestError as ex:
            logger.error(f"[OAuth] Google token endpoint network error: {type(ex).__name__}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"success": False, "message": "Unable to communicate with Google authentication server."}
            )

    def verify_id_token(self, id_token: str, expected_nonce: str) -> Dict[str, Any]:
        """
        Cryptographically verifies the OpenID Connect ID token:
        - Validates algorithm header (strictly RS256).
        - Validates presence of Key ID (kid) in header.
        - Validates RS256 signature against Google JWKS or test key.
        - Validates issuer (iss in GOOGLE_ISSUERS).
        - Validates audience (aud == client_id).
        - Validates expiration (exp > now).
        - Validates issued-at timestamp (iat <= now + 300).
        - Validates nonce match to mitigate token injection/replay attacks.
        - Validates subject identifier (sub present, non-empty, non-whitespace).
        - Validates email_verified claim is True.
        - Validates email presence and structure.
        - Validates authorized party (azp == client_id) if present.
        """
        client_id = settings.GOOGLE_CLIENT_ID
        if not client_id:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"success": False, "message": "Server Google Client ID is not configured."}
            )

        if not id_token or not isinstance(id_token, str):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Malformed or empty Google ID token."}
            )

        # 1. Unverified header inspection
        try:
            unverified_header = jwt.get_unverified_header(id_token)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Malformed Google ID token header."}
            )

        alg = unverified_header.get("alg")
        if alg != "RS256":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": f"Unsupported or insecure ID token algorithm: '{alg}'. Only RS256 is permitted."}
            )

        kid = unverified_header.get("kid")
        if not kid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Google ID token missing Key ID (kid) in header."}
            )

        # 2. Key resolution
        try:
            if self._custom_public_key is not None:
                key = self._custom_public_key
            else:
                jwks_client = self.get_jwks_client()
                signing_key = jwks_client.get_signing_key_from_jwt(id_token)
                key = signing_key.key
        except Exception as ex:
            logger.error(f"[OAuth] Failed to resolve signing key for kid '{kid}': {type(ex).__name__}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": f"Google ID token signed with unknown or untrusted key ID: {kid}"}
            )

        # 3. Cryptographic signature and standard claims decode
        try:
            payload = jwt.decode(
                id_token,
                key,
                algorithms=["RS256"],
                audience=client_id,
                options={
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": False,  # Custom iat validation below
                    "verify_aud": True
                }
            )
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Google ID token has expired."}
            )
        except jwt.InvalidAudienceError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Google ID token audience does not match this application."}
            )
        except Exception as ex:
            logger.error(f"[OAuth] Cryptographic ID token decode error: {type(ex).__name__}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Google ID token cryptographic verification failed."}
            )

        # 4. Issuer validation
        iss = payload.get("iss")
        if iss not in GOOGLE_ISSUERS:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": f"Invalid ID token issuer: {iss}"}
            )

        # 5. Issued-at (iat) validation
        iat = payload.get("iat")
        if not isinstance(iat, (int, float)):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Missing or invalid issued-at (iat) claim in ID token."}
            )
        now_epoch = time.time()
        if iat > now_epoch + 300:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Google ID token issued in the future (iat validation failed)."}
            )

        # 6. Nonce validation (mitigates replay)
        token_nonce = payload.get("nonce")
        if not token_nonce or token_nonce != expected_nonce:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "OpenID Connect nonce mismatch (replay protection)."}
            )

        # 7. Sub validation
        sub = payload.get("sub")
        if not sub or not isinstance(sub, str) or not sub.strip():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Google ID token missing or empty subject identifier (sub)."}
            )

        # 8. Email verification check
        email_verified = payload.get("email_verified")
        if email_verified is not True:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Google account email is not verified or email_verified claim is missing."}
            )

        # 9. Email presence check
        email = payload.get("email")
        if not email or not isinstance(email, str) or not email.strip() or "@" not in email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Google ID token does not contain a valid email address."}
            )

        # 10. Authorized party check (if present)
        azp = payload.get("azp")
        if azp and azp != client_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": f"Google ID token authorized party (azp) mismatch: '{azp}'."}
            )

        return payload

    async def resolve_or_create_identity(self, claims: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        """
        Enforces Google identity persistence and 4 distinct account resolution cases:
        - Case A: Google identity exists -> verifies user is active, logs in, updates lastLoginAt.
        - Case B: New user -> concurrent-safe creation with compensation for races.
        - Case C: Existing email with password account -> HTTP 409 Conflict (no auto-linking).
        - Case D: Deactivated/invalid/missing account -> HTTP 401 Unauthorized.
        """
        db = get_database()
        sub = str(claims["sub"]).strip()
        email_clean = claims["email"].strip().lower()
        now = datetime.utcnow()

        # Step 1: Check existing Google identity in oauth_identities
        identity = await db["oauth_identities"].find_one({"provider": "google", "providerUserId": sub})

        if identity:
            # Case A: Existing Google Identity
            user_oid = to_object_id(identity.get("userId"))
            user = await db["users"].find_one({"_id": user_oid})
            
            # Guard: User missing or inactive/deactivated/suspended/deleted
            if not user or not is_user_active(user):
                logger.warning(
                    f"[OAuth Security] Rejected authentication for inactive or missing user {identity.get('userId')} "
                    f"(sub={sub}). No timestamps updated, no auto-replacement permitted."
                )
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail={"success": False, "message": "Account is inactive, suspended, or deactivated."}
                )

            # Update login timestamps strictly for active users
            await db["users"].update_one(
                {"_id": user["_id"]},
                {"$set": {"lastLoginAt": now}}
            )
            await db["oauth_identities"].update_one(
                {"_id": identity["_id"]},
                {"$set": {"lastLoginAt": now, "email": email_clean}}
            )
            return ("LOGIN", user)

        # Step 2: If identity does not exist, check if email is already in users collection
        existing_user = await db["users"].find_one({"email": email_clean})
        if not existing_user:
            existing_user = await db["users"].find_one({
                "email": {"$regex": f"^{re.escape(email_clean)}$", "$options": "i"}
            })

        if existing_user:
            # Case C: Account conflict!
            # An account with this email exists, but is NOT linked to this Google sub.
            # Reject automatic account linking per security specifications.
            logger.warning(
                f"[OAuth Security] Rejected automatic account linking for email '{email_clean}' "
                f"(Google sub={sub}, existing user_id={existing_user['_id']})."
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "success": False,
                    "code": "account_exists_with_password",
                    "message": "An account with this email address already exists using password authentication. Please sign in with your email and password."
                }
            )

        # Step 3: Case B: New Google User (Concurrent-safe creation with compensation)
        name = (claims.get("name") or claims.get("given_name") or email_clean.split("@")[0]).strip()
        picture = claims.get("picture", "")

        new_user_doc = {
            "name": name,
            "email": email_clean,
            "password": "",  # Empty password ensures password login is impossible
            "profilePhoto": picture,
            "role": "student",
            "emailVerified": True,
            "authProvider": "google",
            "createdAt": now,
            "lastLoginAt": now,
            "onboardingCompleted": False,
            "career": {},
            "academic": {},
            "learningPreferences": {},
            "settings": {
                "emailNotifications": True,
                "dailyReminder": True,
                "weeklySummary": True
            }
        }

        created_user_id = None
        try:
            insert_res = await db["users"].insert_one(new_user_doc)
            created_user_id = insert_res.inserted_id
            new_user_doc["_id"] = created_user_id
        except DuplicateKeyError:
            # Race condition: concurrent registration on the same email
            winning_identity = await db["oauth_identities"].find_one({
                "provider": "google",
                "providerUserId": sub
            })
            if winning_identity:
                winning_user = await db["users"].find_one({"_id": to_object_id(winning_identity["userId"])})
                if winning_user and is_user_active(winning_user):
                    return ("LOGIN", winning_user)

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "success": False,
                    "code": "account_exists_with_password",
                    "message": "An account with this email address already exists. Please sign in with your existing credentials."
                }
            )

        identity_doc = {
            "provider": "google",
            "providerUserId": sub,
            "userId": str(created_user_id),
            "email": email_clean,
            "createdAt": now,
            "lastLoginAt": now
        }

        try:
            await db["oauth_identities"].insert_one(identity_doc)
            logger.info(f"[OAuth] Successfully registered new user '{email_clean}' via Google OAuth (sub={sub}).")
            return ("REGISTER", new_user_doc)
        except DuplicateKeyError:
            # Race condition: concurrent registration on the same sub!
            # COMPENSATE: Delete the orphaned user document
            if created_user_id:
                try:
                    await db["users"].delete_one({"_id": created_user_id})
                    logger.info(f"[OAuth Compensation] Safely deleted orphaned user {created_user_id} after sub race.")
                except Exception as comp_ex:
                    logger.error(f"[OAuth Compensation Error] Failed deleting orphaned user {created_user_id}: {redact_secrets(comp_ex)}")

            # RECOVER: Load the winning identity
            winning_identity = await db["oauth_identities"].find_one({
                "provider": "google",
                "providerUserId": sub
            })
            if winning_identity:
                winning_user = await db["users"].find_one({"_id": to_object_id(winning_identity["userId"])})
                if winning_user and is_user_active(winning_user):
                    return ("LOGIN", winning_user)

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"success": False, "message": "Concurrent identity creation detected. Please sign in again."}
            )

    async def create_exchange_ticket(self, user_id: str, browser_binding_id: str, legacy_binding_id: Optional[str] = None) -> str:
        """
        Creates a single-use exchange ticket with a 60-second TTL.
        Binds the ticket cryptographically to browser_binding_id and stores only the SHA-256 hash.
        NEVER stores application JWT, refresh token, or provider secrets in the database.
        Supports both (user_id, browser_binding_id) and legacy (user_id, legacy_jwt, browser_binding_id) callers safely.
        """
        actual_binding = legacy_binding_id if legacy_binding_id is not None else browser_binding_id
        db = get_database()
        ticket = secrets.token_urlsafe(32)
        ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()
        now = datetime.utcnow()
        expires_at = now + timedelta(seconds=EXCHANGE_TICKET_TTL_SECONDS)

        await db["oauth_tickets"].insert_one({
            "ticketHash": ticket_hash,
            "browserBindingId": actual_binding,
            "userId": user_id,
            "consumed": False,
            "used": False,
            "createdAt": now,
            "expiresAt": expires_at
        })
        return ticket

    async def consume_exchange_ticket(self, ticket: str, browser_binding_cookie: Optional[str]) -> Dict[str, Any]:
        """
        Atomically consumes a single-use exchange ticket and issues a fresh application JWT.
        Enforces:
        - Browser-binding match against the browser session that initiated OAuth.
        - SHA-256 hash lookup rather than storing redeemable raw tickets.
        - Atomic transition to consumed state (replay protection).
        - Active status of the referenced user account immediately before JWT generation.
        - Application JWT is generated ONLY after successful ticket consumption.
        - Ticket remains consumed if user is ineligible or JWT generation fails.
        """
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Missing exchange code"}
            )

        if not browser_binding_cookie or not isinstance(browser_binding_cookie, str):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Browser session binding cookie missing or expired."}
            )

        db = get_database()
        now = datetime.utcnow()
        ticket_hash = hashlib.sha256(ticket.encode("ascii")).hexdigest()

        # Atomic find and mark as consumed
        ticket_doc = await db["oauth_tickets"].find_one_and_update(
            {
                "$or": [
                    {"ticketHash": ticket_hash},
                    {"ticket": ticket}
                ],
                "browserBindingId": browser_binding_cookie,
                "consumed": {"$ne": True},
                "used": {"$ne": True},
                "expiresAt": {"$gt": now}
            },
            {"$set": {"consumed": True, "used": True, "consumedAt": now}}
        )

        if not ticket_doc:
            existing_ticket = await db["oauth_tickets"].find_one({
                "$or": [
                    {"ticketHash": ticket_hash},
                    {"ticket": ticket}
                ]
            })
            if existing_ticket:
                if existing_ticket.get("browserBindingId") != browser_binding_cookie:
                    logger.warning("[OAuth Security] Blocked cross-browser exchange ticket presentation (cookie mismatch).")
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail={"success": False, "message": "Exchange ticket presented from a different browser session (cross-browser exchange blocked)."}
                    )
                if existing_ticket.get("consumed") is True or existing_ticket.get("used") is True:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail={"success": False, "message": "Invalid exchange code: ticket has already been consumed (replay attack detected)."}
                    )
                if existing_ticket.get("expiresAt") and existing_ticket["expiresAt"] <= now:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail={"success": False, "message": "Exchange code has expired. Please sign in again."}
                    )

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Invalid, expired, or previously consumed exchange code."}
            )

        # Retrieve user and recheck account eligibility
        user_id = str(ticket_doc["userId"])
        user_oid = to_object_id(user_id)
        user = await db["users"].find_one({"_id": user_oid})
        if not user or not is_user_active(user):
            logger.warning(f"[OAuth Security] User {user_id} is inactive, deactivated, or missing at ticket redemption.")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "User account no longer exists or has been deactivated."}
            )

        # Generate standard application JWT only after verified ticket consumption
        try:
            token = create_access_token({"id": user_id, "tokenVersion": user.get("tokenVersion", 0)})
        except Exception as ex:
            logger.error(f"[OAuth Security] Failed generating JWT for user {user_id} after ticket consumption: {redact_secrets(ex)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"success": False, "message": "Failed to generate authentication token. Please sign in again."}
            )

        user_clean = serialize_doc(user)
        user_clean.pop("password", None)
        user_clean["_id"] = user_id
        user_clean["id"] = user_id

        return {
            "token": token,
            "user": user_clean
        }

oauth_service = OAuthService()
