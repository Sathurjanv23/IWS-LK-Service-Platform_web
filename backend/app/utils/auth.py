"""
Authentication utilities: password hashing, JWT creation/verification,
FastAPI dependencies for the authenticated current user and role enforcement.
Uses PyJWT[crypto] exclusively — python-jose and ecdsa have been removed.
"""

import logging
from datetime import datetime, timezone
from typing import List, Optional

from app.config import settings
from app.database import users_collection
from app.infrastructure.security.jwt_service import (
    AccessTokenService,
    DecodedToken,
    TokenUse,
)
from app.shared.errors import AuthenticationError
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, Header, HTTPException
from passlib.context import CryptContext

logger = logging.getLogger(__name__)

# ── Password hashing ──────────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    password = password.strip()
    # bcrypt silently truncates at 72 bytes — enforce limit explicitly
    if len(password.encode("utf-8")) > 72:
        password = password[:72]
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    plain = plain.strip()
    if len(plain.encode("utf-8")) > 72:
        plain = plain[:72]
    return pwd_context.verify(plain, hashed)


# ── Token creation & hardened verification ───────────────────────────────────

def create_access_token(
    user_id: str,
    email: str,
    role: str,
    expires_minutes: Optional[int] = None,
    session_id: Optional[str] = None,
) -> str:
    """Create a short-lived signed JWT embedding standardized identity and session claims."""
    return AccessTokenService(settings.auth).create_access_token(
        user_id=user_id,
        email=email,
        role=role,
        session_id=session_id,
        expires_minutes=expires_minutes,
    )


def verify_bearer_access_token(authorization: Optional[str]) -> DecodedToken:
    """Validate Authorization header format and cryptographic JWT access-token claims."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization format")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Invalid authorization format")

    try:
        return AccessTokenService(settings.auth).verify_token(
            token,
            expected_use=TokenUse.ACCESS,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.message) from exc


def _normalize_utc(value: object) -> Optional[datetime]:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


# ── Current-user dependency ───────────────────────────────────────────────────

def get_current_user(authorization: Optional[str] = Header(None)) -> dict:
    """
    FastAPI dependency that:
    1. Extracts and verifies the Bearer JWT via AccessTokenService (iss/aud/alg/nbf/exp/token_use).
    2. Looks up the full user document from MongoDB.
    3. Enforces account lifecycle status and token invalidation watermark (tokens_valid_after).
    """
    decoded = verify_bearer_access_token(authorization)

    try:
        user = users_collection.find_one({"_id": ObjectId(decoded.subject)})
    except InvalidId:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    status_value = str(user.get("status") or "")
    if status_value == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended")
    if status_value == "Disabled":
        raise HTTPException(status_code=403, detail="Your account has been disabled")

    tokens_valid_after = _normalize_utc(user.get("tokens_valid_after"))
    if tokens_valid_after is not None and decoded.issued_at < tokens_valid_after:
        raise HTTPException(status_code=401, detail="Session has been invalidated")

    return user


def require_roles(allowed_roles: List[str]):
    """Dependency factory — restricts an endpoint to specific roles."""
    allowed_upper = [r.upper() for r in allowed_roles]

    def _checker(current_user: dict = Depends(get_current_user)) -> dict:
        role = str(current_user.get("role", "")).upper()
        if role not in allowed_upper:
            raise HTTPException(status_code=403, detail="Access denied")
        return current_user

    return _checker
