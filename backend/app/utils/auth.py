"""
Authentication utilities: Argon2id/legacy-bcrypt password verification, JWT
creation/verification, and FastAPI dependencies for the authenticated current user.
Uses PyJWT[crypto] and argon2-cffi exclusively — python-jose and ecdsa removed.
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
from app.infrastructure.security.password_service import (
    CompositePasswordService,
    PasswordVerificationResult,
)
from app.modules.identity.session_domain import SessionStatus
from app.shared.errors import AuthenticationError
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, Header, HTTPException

logger = logging.getLogger(__name__)

# ── Password hashing & explicit SEC-005 legacy verification ──────────────────
_password_service = CompositePasswordService()


def hash_password(password: str) -> str:
    """Hash a UTF-8 password with Argon2id without 72-byte truncation."""
    return _password_service.hash_password(password)


def verify_password(plain: str, hashed: str) -> bool:
    """Verify Argon2id or legacy <=72-byte bcrypt credential without truncation."""
    return _password_service.verify(plain, hashed).valid


def verify_password_with_rehash(plain: str, hashed: str) -> PasswordVerificationResult:
    """Return full verification status including transparent rehash signal."""
    return _password_service.verify(plain, hashed)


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
    session_created_after_watermark = False

    if decoded.session_id:
        db_obj = getattr(users_collection, "database", None)
        if db_obj is not None:
            sess_doc = db_obj["auth_sessions"].find_one({"session_id": decoded.session_id})
            if sess_doc is not None:
                sess_status = str(sess_doc.get("status") or "")
                sess_exp = _normalize_utc(sess_doc.get("expires_at"))
                if sess_status != SessionStatus.ACTIVE.value or (
                    sess_exp is not None and datetime.now(timezone.utc) >= sess_exp
                ):
                    raise HTTPException(status_code=401, detail="Session has been revoked")
                sess_created = _normalize_utc(sess_doc.get("created_at"))
                if (
                    tokens_valid_after is not None
                    and sess_created is not None
                    and sess_created >= tokens_valid_after
                ):
                    session_created_after_watermark = True

    if (
        not session_created_after_watermark
        and tokens_valid_after is not None
        and decoded.issued_at < tokens_valid_after
    ):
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
