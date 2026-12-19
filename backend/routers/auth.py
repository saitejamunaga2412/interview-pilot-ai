import re
import logging
from fastapi import APIRouter, HTTPException, status, Depends, Request
from fastapi.responses import RedirectResponse, JSONResponse
from pydantic import BaseModel, EmailStr
from typing import Optional, Dict, Any
from datetime import datetime
from urllib.parse import urlparse
from core.database import get_database, serialize_doc, to_object_id, is_oauth_indexes_valid
from core.security import hash_password, verify_password, create_access_token, get_current_user, is_user_active
from core.config import settings
from services_py.oauth_service import oauth_service, COOKIE_NAME_BINDING

logger = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

def get_frontend_base_url(request: Optional[Request] = None) -> str:
    """
    Safely resolve the candidate frontend base URL.

    Security rules:
    - In production (ENV="production" or "prod", or ENVIRONMENT="production"):
      * settings.FRONTEND_URL is REQUIRED, must start with https://, and must NOT be localhost.
      * If missing or invalid, raises RuntimeError (fails safely, never generates localhost).
      * Candidate URLs from Origin/Referer are ONLY accepted if they strictly match one of the configured HTTPS frontend URLs.
      * Arbitrary Origin/Referer values are NEVER trusted to construct reset links.
    - In non-production (development/test):
      * Localhost on non-backend ports (e.g. 5173) is permitted.
      * Defaults to http://localhost:5173.
    - Backend ports (:5000) and backend Render domains are ALWAYS rejected in all environments.
    """
    is_prod = settings.canonical_env == "production"
    configured_urls = [u.strip().rstrip("/") for u in (settings.FRONTEND_URL or "").split(",") if u.strip()]

    backend_port = getattr(settings, "PORT", 5000)
    backend_indicators = {
        f":{backend_port}",
        "interviewpilot-backend",
        "interview-pilot-backend",
    }

    if is_prod:
        # Validate that we have at least one valid HTTPS non-localhost configured URL
        valid_prod_urls = []
        for url in configured_urls:
            p = urlparse(url)
            if p.scheme == "https" and p.netloc and p.hostname not in ("localhost", "127.0.0.1", "0.0.0.0"):
                if not any(ind in p.netloc for ind in backend_indicators) and p.port != backend_port:
                    valid_prod_urls.append(url)

        if not valid_prod_urls:
            logger.error("[Security] Production FRONTEND_URL is missing or lacks a valid HTTPS domain!")
            raise RuntimeError(
                "[Security Configuration Error] Production environment requires a valid HTTPS FRONTEND_URL. "
                "Localhost or unconfigured frontend URLs are strictly forbidden in production."
            )

        # Check if request has an Origin or Referer that matches one of our explicitly configured HTTPS frontend URLs
        if request:
            origin = request.headers.get("origin")
            if origin and origin.startswith("https://"):
                orig_netloc = urlparse(origin).netloc
                for v_url in valid_prod_urls:
                    if orig_netloc == urlparse(v_url).netloc:
                        return origin.rstrip("/")

            referer = request.headers.get("referer")
            if referer and referer.startswith("https://"):
                try:
                    ref_p = urlparse(referer)
                    ref_base = f"{ref_p.scheme}://{ref_p.netloc}"
                    for v_url in valid_prod_urls:
                        if ref_p.netloc == urlparse(v_url).netloc:
                            return ref_base
                except Exception:
                    pass

        # Default in production is the first configured HTTPS frontend URL
        return valid_prod_urls[0]

    # Non-production (development / test)
    default_dev_urls = configured_urls or ["http://localhost:5173"]
    default_frontend = default_dev_urls[0] if default_dev_urls else "http://localhost:5173"

    # If default was set to backend port or backend hostname, reset to localhost:5173
    p_def = urlparse(default_frontend)
    if p_def.port == backend_port or any(ind in p_def.netloc for ind in backend_indicators):
        default_frontend = "http://localhost:5173"

    if request:
        origin = request.headers.get("origin")
        if origin:
            try:
                op = urlparse(origin)
                if op.scheme and op.netloc:
                    if op.port != backend_port and not any(ind in op.netloc for ind in backend_indicators):
                        if op.hostname in ("localhost", "127.0.0.1") or any(op.netloc == urlparse(u).netloc for u in configured_urls):
                            return origin.rstrip("/")
            except Exception:
                pass

        referer = request.headers.get("referer")
        if referer:
            try:
                rp = urlparse(referer)
                if rp.scheme and rp.netloc:
                    if rp.port != backend_port and not any(ind in rp.netloc for ind in backend_indicators):
                        if rp.hostname in ("localhost", "127.0.0.1") or any(rp.netloc == urlparse(u).netloc for u in configured_urls):
                            return f"{rp.scheme}://{rp.netloc}"
            except Exception:
                pass

    return default_frontend

@router.get("/reset-password", include_in_schema=False)
async def auth_reset_password_redirect(request: Request):
    """
    Defense-in-depth safety redirect:
    If a link pointing to /api/auth/reset-password?token=XYZ is opened in a browser,
    redirect the candidate to the frontend reset-password route with token preserved.
    """
    import urllib.parse
    frontend_base = get_frontend_base_url(request)
    token = request.query_params.get("token")
    redirect_url = f"{frontend_base}/reset-password"
    if token:
        redirect_url = f"{redirect_url}?token={urllib.parse.quote(token.strip())}"
    return RedirectResponse(
        url=redirect_url,
        status_code=status.HTTP_302_FOUND,
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Referrer-Policy": "no-referrer"
        }
    )

class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str

class LoginRequest(BaseModel):
    email: str
    password: str

@router.post("/register")
async def register(req: RegisterRequest, request: Request):
    db = get_database()
    email_clean = req.email.strip().lower()

    existing = await db["users"].find_one({"email": email_clean})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Email already registered"}
        )

    user_doc = {
        "name": req.name.strip(),
        "email": email_clean,
        "password": hash_password(req.password),
        "profilePhoto": "",
        "career": {
            "targetRole": "",
            "targetCompanies": [],
            "skills": []
        },
        "academic": {},
        "learningPreferences": {},
        "onboardingCompleted": False,
        "settings": {
            "theme": "dark",
            "notificationPreferences": {
                "email": True,
                "push": True,
                "inApp": True,
                "securityAlerts": True,
                "productUpdates": False,
                "dailyReminder": False,
                "dailyReminderTime": "08:00",
                "weeklyProgressReport": False,
                "monthlyPerformanceSummary": False,
                "progressReportFrequency": "disabled",
                "inactivityReminders": False
            }
        },
        "tokenVersion": 0,
        "createdAt": datetime.utcnow()
    }

    res = await db["users"].insert_one(user_doc)
    user_id = str(res.inserted_id)

    token = create_access_token({"id": user_id, "tokenVersion": 0})

    user_clean = serialize_doc(user_doc)
    user_clean.pop("password", None)
    user_clean["_id"] = user_id
    user_clean["id"] = user_id

    # Create welcome notification
    await db["notifications"].insert_one({
        "userId": user_id,
        "type": "welcome",
        "title": "Welcome to InterviewPilot AI!",
        "message": "Your placement preparation workspace is ready. Start by setting your target company or exploring the Coding Arena.",
        "priority": "normal",
        "actionLabel": "Go to Dashboard",
        "actionRoute": "/dashboard",
        "read": False,
        "createdAt": datetime.utcnow()
    })

    # Dispatch welcome email if user opted in
    if user_doc.get("settings", {}).get("notificationPreferences", {}).get("email", True):
        try:
            from services_py.email_service import email_service
            from services_py.notification_service import notification_service
            from services_py.email_templates import build_welcome_email

            frontend_base = get_frontend_base_url(request)
            dashboard_link = f"{frontend_base}/dashboard"
            settings_link = f"{frontend_base}/settings"
            welcome_dedupe_key = f"email_welcome_{user_id}"

            subject, welcome_html, welcome_text = build_welcome_email(
                user_name=req.name,
                recipient_email=email_clean,
                dashboard_link=dashboard_link,
                settings_link=settings_link
            )

            lock_acquired = await notification_service.acquire_delivery_lock(
                dedupe_key=welcome_dedupe_key,
                user_id=user_id,
                recipient=email_clean,
                notification_type="welcome",
                subject=subject
            )

            if lock_acquired:
                res = email_service.send_email(
                    to_email=email_clean,
                    subject=subject,
                    html_content=welcome_html,
                    text_content=welcome_text,
                    unsubscribe_url=settings_link,
                    is_security=False,
                    recipient_name=req.name
                )

                await notification_service.record_delivery_result(
                    dedupe_key=welcome_dedupe_key,
                    success=bool(res.get("success")),
                    error=res.get("error"),
                    mode=res.get("mode"),
                    delivery_status=res.get("status")
                )
        except Exception as e:
            logger.error(f"[Auth] Register welcome email error: {e}", exc_info=True)

    return {
        "success": True,
        "message": "User registered successfully",
        "data": {
            "token": token,
            "user": user_clean
        }
    }

@router.post("/login")
async def login(req: LoginRequest):
    db = get_database()
    email_clean = req.email.strip().lower()

    user = await db["users"].find_one({"email": email_clean})
    if not user:
        user = await db["users"].find_one({
            "email": {"$regex": f"^{re.escape(email_clean)}$", "$options": "i"}
        })
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Invalid email or password"}
        )

    if not verify_password(req.password, user.get("password", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Invalid email or password"}
        )

    if not is_user_active(user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Account is inactive, suspended, or deactivated."}
        )

    user_id = str(user["_id"])
    token = create_access_token({"id": user_id, "tokenVersion": user.get("tokenVersion", 0)})

    # Update previousLoginAt / lastLoginAt
    now = datetime.utcnow()
    prev = user.get("lastLoginAt")
    await db["users"].update_one(
        {"_id": user["_id"]},
        {"$set": {"lastLoginAt": now, "previousLoginAt": prev}}
    )

    user_clean = serialize_doc(user)
    user_clean.pop("password", None)
    user_clean["_id"] = user_id
    user_clean["id"] = user_id

    return {
        "success": True,
        "message": "Login successful",
        "data": {
            "token": token,
            "user": user_clean
        }
    }

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    newPassword: str
    confirmPassword: Optional[str] = None

@router.post("/forgot-password")
async def forgot_password(req: ForgotPasswordRequest, request: Request):
    import secrets
    import hashlib
    import sys
    from datetime import timedelta
    db = get_database()
    email_clean = req.email.strip().lower()

    # Rate limiting: Max 5 attempts per 15 minutes per target email, and max 20 per external IP
    from core.proxy_utils import get_client_ip
    client_ip = get_client_ip(request)
    fifteen_mins_ago = datetime.utcnow() - timedelta(minutes=15)

    # Per-email rate limit (protects individual recipient inboxes from bombing)
    email_attempts = await db["password_reset_rate_limits"].count_documents({
        "email": email_clean,
        "createdAt": {"$gte": fifteen_mins_ago}
    })
    if email_attempts >= 5:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"success": False, "message": "Too many password reset requests for this email. Please wait 15 minutes before trying again."}
        )

    # Per-IP rate limit for external clients (protects against bulk enumeration)
    if client_ip not in ["127.0.0.1", "testclient", "localhost"]:
        ip_attempts = await db["password_reset_rate_limits"].count_documents({
            "ip": client_ip,
            "createdAt": {"$gte": fifteen_mins_ago}
        })
        if ip_attempts >= 20:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={"success": False, "message": "Too many password reset requests from this network. Please wait 15 minutes before trying again."}
            )

    await db["password_reset_rate_limits"].insert_one({
        "ip": client_ip,
        "email": email_clean,
        "createdAt": datetime.utcnow()
    })

    user = await db["users"].find_one({"email": email_clean})
    if not user:
        user = await db["users"].find_one({
            "email": {"$regex": f"^{re.escape(email_clean)}$", "$options": "i"}
        })

    if not user or not is_user_active(user):
        return {
            "success": True,
            "message": "If an account exists with this email address, you will receive instructions to reset your password."
        }

    # Generate cryptographically secure token and store ONLY SHA-256 hash in DB
    reset_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(reset_token.encode("utf-8")).hexdigest()
    expires = datetime.utcnow() + timedelta(minutes=30)

    await db["users"].update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "resetPasswordTokenHash": token_hash,
                "resetPasswordExpires": expires
            },
            "$unset": {
                "resetPasswordToken": ""  # Never keep raw tokens in DB
            }
        }
    )

    try:
        from services_py.email_service import email_service
        from services_py.notification_service import notification_service
        from services_py.email_templates import build_password_reset_email

        frontend_base = get_frontend_base_url(request)
        reset_link = f"{frontend_base}/reset-password?token={reset_token}"
        settings_link = f"{frontend_base}/settings"
        reset_dedupe_key = f"email_password_reset_{user['_id']}_{reset_token[:8]}"

        subject, reset_html, reset_text = build_password_reset_email(
            user_name=user.get("name", "Candidate"),
            recipient_email=email_clean,
            reset_link=reset_link,
            reset_token=reset_token,
            settings_link=settings_link
        )

        lock_acquired = await notification_service.acquire_delivery_lock(
            dedupe_key=reset_dedupe_key,
            user_id=str(user["_id"]),
            recipient=email_clean,
            notification_type="password_reset",
            subject=subject
        )
        if lock_acquired:
            dispatch_res = email_service.send_email(
                to_email=email_clean,
                subject=subject,
                html_content=reset_html,
                text_content=reset_text,
                is_security=True,
                recipient_name=user.get("name")
            )
            await notification_service.record_delivery_result(
                dedupe_key=reset_dedupe_key,
                success=bool(dispatch_res.get("success")),
                error=dispatch_res.get("error"),
                mode=dispatch_res.get("mode"),
                delivery_status=dispatch_res.get("status")
            )
    except Exception as e:
        logger.error(f"[Auth] Failed to dispatch password reset email: {e}")

    response_payload = {
        "success": True,
        "message": "If an account exists with this email address, you will receive instructions to reset your password."
    }
    return response_payload

@router.post("/reset-password")
async def reset_password(req: ResetPasswordRequest, request: Request = None):
    import hashlib
    db = get_database()
    token = req.token.strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Reset token is required"}
        )

    if req.confirmPassword is not None and req.confirmPassword != req.newPassword:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Passwords do not match"}
        )

    if len(req.newPassword) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Password must be at least 6 characters"}
        )

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    new_hashed = hash_password(req.newPassword)
    now = datetime.utcnow()

    # Atomically locate and consume the valid, unexpired token in a single operation
    # Plaintext legacy tokens are strictly rejected; only SHA-256 token hashes are accepted
    user = await db["users"].find_one_and_update(
        {
            "resetPasswordTokenHash": token_hash,
            "resetPasswordExpires": {"$gt": now},
            "isDeleted": {"$ne": True},
            "isActive": {"$ne": False},
            "disabled": {"$ne": True},
            "suspended": {"$ne": True},
            "deactivated": {"$ne": True},
            "status": {"$not": {"$regex": r"^(inactive|disabled|deactivated|suspended|deleted|blocked)$", "$options": "i"}}
        },
        {
            "$set": {
                "password": new_hashed,
                "passwordChangedAt": now
            },
            "$inc": {"tokenVersion": 1},
            "$unset": {
                "resetPasswordToken": "",
                "resetPasswordTokenHash": "",
                "resetPasswordExpires": ""
            }
        },
        return_document=False
    )

    if not user:
        # Check if the token was for an inactive account
        inactive_user = await db["users"].find_one({"resetPasswordTokenHash": token_hash})
        if inactive_user and not is_user_active(inactive_user):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"success": False, "message": "Account is inactive, suspended, or deactivated."}
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"success": False, "message": "Invalid, expired, or already-used reset token"}
        )

    user_id = str(user["_id"])
    new_token_version = user.get("tokenVersion", 0) + 1
    jwt_token = create_access_token({"id": user_id, "tokenVersion": new_token_version})
    user_clean = serialize_doc(user)
    user_clean["tokenVersion"] = new_token_version
    user_clean.pop("password", None)
    user_clean.pop("resetPasswordToken", None)
    user_clean.pop("resetPasswordTokenHash", None)
    user_clean.pop("resetPasswordExpires", None)
    user_clean["_id"] = user_id
    user_clean["id"] = user_id

    try:
        from services_py.email_service import email_service
        from services_py.notification_service import notification_service
        from services_py.email_templates import build_password_changed_email

        frontend_base = get_frontend_base_url(request)
        login_link = f"{frontend_base}/login"
        settings_link = f"{frontend_base}/settings"
        minute_bucket = int(datetime.utcnow().timestamp() // 60)
        changed_dedupe_key = f"email_password_changed_{user_id}_{minute_bucket}"

        subject, changed_html, changed_text = build_password_changed_email(
            user_name=user.get("name", "Candidate"),
            recipient_email=user["email"],
            login_link=login_link,
            settings_link=settings_link
        )

        lock_acquired = await notification_service.acquire_delivery_lock(
            dedupe_key=changed_dedupe_key,
            user_id=user_id,
            recipient=user["email"],
            notification_type="password_changed",
            subject=subject
        )
        if lock_acquired:
            dispatch_res = email_service.send_email(
                to_email=user["email"],
                subject=subject,
                html_content=changed_html,
                text_content=changed_text,
                is_security=True,
                recipient_name=user.get("name")
            )
            await notification_service.record_delivery_result(
                dedupe_key=changed_dedupe_key,
                success=bool(dispatch_res.get("success")),
                error=dispatch_res.get("error"),
                mode=dispatch_res.get("mode"),
                delivery_status=dispatch_res.get("status")
            )
    except Exception as e:
        logger.error(f"[Auth] Failed to dispatch password changed email: {e}")

    return {
        "success": True,
        "message": "Password reset successful",
        "token": jwt_token,
        "user": user_clean,
        "data": {
            "token": jwt_token,
            "user": user_clean
        }
    }

class ChangePasswordRequest(BaseModel):
    currentPassword: str
    newPassword: str
    confirmPassword: Optional[str] = None

@router.post("/change-password")
async def change_password(req: ChangePasswordRequest, request: Request, current_user: Dict[str, Any] = Depends(get_current_user)):
    db = get_database()
    user_oid = to_object_id(current_user["id"])
    user = await db["users"].find_one({"_id": user_oid})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if req.confirmPassword is not None and req.confirmPassword != req.newPassword:
        raise HTTPException(status_code=400, detail={"success": False, "message": "New password and confirmation password do not match"})

    if not verify_password(req.currentPassword, user.get("password", "")):
        raise HTTPException(status_code=400, detail={"success": False, "message": "Incorrect current password"})

    if len(req.newPassword) < 6:
        raise HTTPException(status_code=400, detail={"success": False, "message": "New password must be at least 6 characters"})

    if verify_password(req.newPassword, user.get("password", "")):
        raise HTTPException(status_code=400, detail={"success": False, "message": "New password cannot be the same as your current password"})

    new_hash = hash_password(req.newPassword)
    await db["users"].update_one(
        {"_id": user_oid},
        {
            "$set": {
                "password": new_hash,
                "passwordChangedAt": datetime.utcnow()
            },
            "$inc": {"tokenVersion": 1}
        }
    )

    try:
        from services_py.email_service import email_service
        from services_py.notification_service import notification_service
        from services_py.email_templates import build_password_changed_email

        frontend_base = get_frontend_base_url(request)
        login_link = f"{frontend_base}/login"
        settings_link = f"{frontend_base}/settings"
        minute_bucket = int(datetime.utcnow().timestamp() // 60)
        changed_dedupe_key = f"email_password_changed_{str(user_oid)}_{minute_bucket}"

        subject, changed_html, changed_text = build_password_changed_email(
            user_name=user.get("name", "Candidate"),
            recipient_email=user["email"],
            login_link=login_link,
            settings_link=settings_link
        )

        lock_acquired = await notification_service.acquire_delivery_lock(
            dedupe_key=changed_dedupe_key,
            user_id=str(user_oid),
            recipient=user["email"],
            notification_type="password_changed",
            subject=subject
        )
        if lock_acquired:
            dispatch_res = email_service.send_email(
                to_email=user["email"],
                subject=subject,
                html_content=changed_html,
                text_content=changed_text,
                is_security=True,
                recipient_name=user.get("name")
            )
            await notification_service.record_delivery_result(
                dedupe_key=changed_dedupe_key,
                success=bool(dispatch_res.get("success")),
                error=dispatch_res.get("error"),
                mode=dispatch_res.get("mode"),
                delivery_status=dispatch_res.get("status")
            )
    except Exception as e:
        logger.error(f"[Auth] Failed to dispatch password change notification: {e}")

    return {"success": True, "message": "Password changed successfully"}

@router.get("/profile")
async def get_profile(current_user: Dict[str, Any] = Depends(get_current_user)):
    user_clean = {k: v for k, v in current_user.items() if k != "password"}
    return {
        "success": True,
        "message": "Profile loaded",
        "data": {
            "user": user_clean
        }
    }

@router.post("/logout")
async def logout(current_user: Dict[str, Any] = Depends(get_current_user)):
    db = get_database()
    await db["users"].update_one(
        {"_id": to_object_id(current_user["id"])},
        {"$inc": {"tokenVersion": 1}},
    )
    return {
        "success": True,
        "message": "Logged out successfully"
    }

# ---------------------------------------------------------
# Secure Google OAuth 2.0 & OpenID Connect Endpoints
# ---------------------------------------------------------

class OAuthExchangeRequest(BaseModel):
    code: str

from core.oauth_security import (
    COOKIE_NAME_BINDING,
    is_secure_cookie_required,
    get_oauth_cookie_samesite,
    build_oauth_cookie_attributes,
    build_oauth_cookie_deletion_attributes,
    validate_exchange_csrf
)

def apply_oauth_security_headers(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response

@router.get("/google")
async def google_auth_initiate(request: Request):
    """
    Initiates Google OAuth 2.0 Authorization Code Flow with PKCE and OpenID Connect.
    Generates cryptographically random state, nonce, and PKCE parameters.
    Persists transaction in MongoDB with short TTL and binds session with HttpOnly cookie.
    Enforces runtime database index verification.
    """
    accept = request.headers.get("accept", "")
    is_json = accept == "application/json" or request.query_params.get("format") == "json"
    frontend_base = get_frontend_base_url(request)

    # 1. Validate Google OAuth credentials configuration
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        if "text/html" in accept and "application/json" not in accept:
            return RedirectResponse(
                url=f"{frontend_base}/login?error=google_not_configured",
                status_code=status.HTTP_302_FOUND
            )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"success": False, "message": "Google OAuth is not configured on this server."}
        )

    # 2. Enforce database index validation (fail-closed guard)
    db = get_database()
    if not await is_oauth_indexes_valid(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"success": False, "message": "Google OAuth is currently unavailable: database indexes are unverified or incompatible."}
        )

    try:
        res = await oauth_service.create_authorization_transaction(request)
    except HTTPException:
        raise
    except Exception as ex:
        logger.error(f"[OAuth] Failed to initiate Google auth: {ex}")
        if is_json:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"success": False, "message": "Failed to initiate Google authentication"}
            )
        return RedirectResponse(
            url=f"{frontend_base}/login?error=oauth_error",
            status_code=status.HTTP_302_FOUND
        )

    if is_json:
        response = JSONResponse(content={"success": True, "data": res})
    else:
        response = RedirectResponse(url=res["auth_url"], status_code=status.HTTP_302_FOUND)

    # Secure browser-binding cookie with centralized deployment-aware attributes
    cookie_attrs = build_oauth_cookie_attributes(request)
    response.set_cookie(value=res["binding_token"], **cookie_attrs)
    return apply_oauth_security_headers(response)

@router.get("/google/callback")
async def google_auth_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None
):
    """
    Google OAuth 2.0 callback endpoint:
    - Verifies active database indexes (fail-closed guard).
    - Atomically consumes transaction state (replay protection).
    - Validates browser-binding cookie (CSRF protection).
    - Exchanges authorization code for tokens with PKCE code_verifier.
    - Cryptographically verifies OpenID Connect ID token using Google JWKS.
    - Resolves or creates user identity (enforcing account eligibility & race compensation).
    - Issues standard application JWT token and browser-bound exchange ticket.
    """
    frontend_base = get_frontend_base_url(request)
    is_json = request.headers.get("accept") == "application/json" or request.headers.get("x-test-mode") == "true"
    binding_cookie = request.cookies.get(COOKIE_NAME_BINDING)

    def error_response(msg: str, error_code: str = "oauth_error", status_code: int = 400):
        if is_json:
            raise HTTPException(
                status_code=status_code,
                detail={"success": False, "code": error_code, "message": msg}
            )
        resp = RedirectResponse(url=f"{frontend_base}/login?error={error_code}", status_code=status.HTTP_302_FOUND)
        del_attrs = build_oauth_cookie_deletion_attributes(request)
        resp.delete_cookie(**del_attrs)
        return apply_oauth_security_headers(resp)

    db = get_database()
    if not await is_oauth_indexes_valid(db):
        return error_response(
            "Google OAuth is currently unavailable: database indexes are unverified or incompatible.",
            error_code="service_unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE
        )

    if error:
        logger.warning(f"[OAuth] Google returned error parameter on callback: {error}")
        return error_response("Google authentication was cancelled or encountered an error.", error_code="oauth_cancelled")

    if not code or not state:
        return error_response("Missing code or state parameter.", error_code="invalid_request")

    try:
        # 1. Atomic transaction consumption & browser-binding check
        transaction = await oauth_service.consume_transaction(state, binding_cookie)

        # 2. Code exchange at Google token endpoint (passing PKCE code_verifier)
        tokens = await oauth_service.exchange_code_at_google(code, transaction["codeVerifier"])

        # 3. Cryptographic ID-token verification
        id_token = tokens.get("id_token")
        if not id_token:
            return error_response("Google did not return an ID token.", error_code="missing_id_token")

        claims = oauth_service.verify_id_token(id_token, transaction["nonce"])

        # 4. Identity resolution & safety checks (Case A, B, C, D)
        action, user = await oauth_service.resolve_or_create_identity(claims)

        user_id_str = str(user["_id"])

        # 5. Issue single-use exchange ticket bound to browser session (NEVER persists JWT in database)
        ticket = await oauth_service.create_exchange_ticket(user_id_str, binding_cookie)

        user_clean = serialize_doc(user)
        user_clean.pop("password", None)
        user_clean["_id"] = user_id_str
        user_clean["id"] = user_id_str

        if is_json:
            # Direct JSON API / testing mode: issue fresh JWT for API caller only
            jwt_token = create_access_token({"id": user_id_str, "tokenVersion": user.get("tokenVersion", 0)})
            resp = JSONResponse(content={
                "success": True,
                "message": "Google authentication successful",
                "data": {
                    "token": jwt_token,
                    "user": user_clean,
                    "exchangeCode": ticket
                }
            })
        else:
            # Secure browser handoff: redirect to frontend with single-use exchange code ONLY (NO token in URL)
            resp = RedirectResponse(url=f"{frontend_base}/auth/callback?code={ticket}", status_code=status.HTTP_302_FOUND)

        # Retain the browser-binding cookie for POST /exchange; apply no-store headers
        return apply_oauth_security_headers(resp)

    except HTTPException as ex:
        if is_json:
            raise
        code_name = "oauth_error"
        if isinstance(ex.detail, dict) and ex.detail.get("code"):
            code_name = ex.detail["code"]
        elif ex.status_code == 409:
            code_name = "account_exists_with_password"
        return error_response(
            ex.detail.get("message", "Authentication error") if isinstance(ex.detail, dict) else str(ex.detail),
            error_code=code_name,
            status_code=ex.status_code
        )
    except Exception as ex:
        logger.error(f"[OAuth] Unexpected error during callback processing: {ex}", exc_info=True)
        return error_response("An unexpected error occurred during Google authentication.", error_code="server_error", status_code=500)

@router.post("/google/exchange")
async def google_auth_exchange(req: OAuthExchangeRequest, request: Request):
    """
    Exchanges a single-use authorization ticket for the application JWT access token and user profile.
    Requires and verifies the same browser-binding cookie established during initiation.
    Consumes and deletes the ticket immediately.
    """
    # Validate Cross-Origin and Custom Header CSRF Protections first before database operations
    validate_exchange_csrf(request)

    db = get_database()
    if not await is_oauth_indexes_valid(db):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"success": False, "message": "Google OAuth is currently unavailable: database indexes are unverified or incompatible."}
        )

    binding_cookie = request.cookies.get(COOKIE_NAME_BINDING)
    result = await oauth_service.consume_exchange_ticket(req.code, binding_cookie)

    response = JSONResponse(content={
        "success": True,
        "message": "Authentication successful",
        "data": result
    })
    # Securely delete browser-binding cookie with matching attributes now that exchange is complete
    del_attrs = build_oauth_cookie_deletion_attributes(request)
    response.delete_cookie(**del_attrs)
    return apply_oauth_security_headers(response)
