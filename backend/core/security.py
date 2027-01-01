import jwt
import bcrypt
from datetime import datetime, timedelta, timezone
from fastapi import Header, HTTPException, status, Depends
from typing import Optional, Dict, Any
from .config import settings
from .database import get_database, to_object_id, serialize_doc

def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(10)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        if not plain_password or not hashed_password:
            return False
        plain_bytes = plain_password.encode("utf-8") if isinstance(plain_password, str) else plain_password
        hash_bytes = hashed_password.encode("utf-8") if isinstance(hashed_password, str) else hashed_password
        return bcrypt.checkpw(plain_bytes, hash_bytes)
    except Exception:
        return False

def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(days=settings.JWT_EXPIRES_DAYS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> Dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Token has expired"}
        )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Token is invalid"}
        )

def is_user_active(user: Optional[Dict[str, Any]]) -> bool:
    """
    Determines if a user account is active and eligible for authentication.
    Safely inspects existing account-status representations (isActive, isDeleted, disabled, suspended, status).
    """
    if not user or not isinstance(user, dict):
        return False
    if user.get("isDeleted") is True:
        return False
    if user.get("isActive") is False:
        return False
    if user.get("disabled") is True:
        return False
    if user.get("suspended") is True:
        return False
    if user.get("deactivated") is True:
        return False
    status_val = str(user.get("status", "")).strip().lower()
    if status_val in ("inactive", "disabled", "deactivated", "suspended", "deleted", "blocked"):
        return False
    return True

async def get_current_user(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    if not authorization or not isinstance(authorization, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "No token provided, authorization denied"}
        )
    
    token = authorization.strip()
    if token.startswith("Bearer "):
        token = token[7:].strip()
        
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Malformed token, authorization denied"}
        )
        
    payload = decode_token(token)
    user_id_str = payload.get("id") or payload.get("userId")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Token payload missing user identifier"}
        )
        
    db = get_database()
    user_oid = to_object_id(user_id_str)
    if not user_oid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "Invalid user ID format in token"}
        )
        
    # Crucial: verify that the user actually exists in the database and is active
    user = await db["users"].find_one({"_id": user_oid})
    if not user or not is_user_active(user):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"success": False, "message": "User account no longer exists or has been deactivated"}
        )

    # Invalidate sessions if tokenVersion does not match current user state
    user_token_version = user.get("tokenVersion", 0)
    if user_token_version > 0:
        jwt_token_version = payload.get("tokenVersion")
        if jwt_token_version is None or jwt_token_version != user_token_version:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={"success": False, "message": "Session has been invalidated due to a password reset or security update. Please sign in again."}
            )
        
    user_data = serialize_doc(user)
    # Expose both user_id string and id
    user_data["id"] = str(user["_id"])
    return user_data

async def get_optional_user(authorization: Optional[str] = Header(None)) -> Optional[Dict[str, Any]]:
    if not authorization:
        return None
    try:
        return await get_current_user(authorization)
    except HTTPException:
        return None

async def require_admin_user(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """Ensures the authenticated user has administrative privileges."""
    role = (current_user.get("role") or "").strip().lower()
    if role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "message": "Access denied: Administrator privileges required."}
        )
    return current_user

async def require_reviewer_or_admin(current_user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    """Ensures the authenticated user has reviewer or administrative privileges."""
    role = (current_user.get("role") or "").strip().lower()
    if role not in ("admin", "reviewer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"success": False, "message": "Access denied: Reviewer or Administrator privileges required."}
        )
    return current_user

