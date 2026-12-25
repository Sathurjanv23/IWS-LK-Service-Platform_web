"""
Authentication utilities: Argon2id/legacy-bcrypt password verification, JWT
creation/verification, and FastAPI dependencies for the authenticated current user.
Uses PyJWT[crypto] and argon2-cffi exclusively — python-jose and ecdsa removed.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.config import settings as default_settings
from app.core.settings import EnterpriseSettings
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
from fastapi import Depends, Header, HTTPException, Request

settings = default_settings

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


def verify_dummy_password(plain: str) -> None:
    """Run constant-cost dummy Argon2id check when account lookup yields no hash."""
    _password_service.verify_dummy(plain)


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


def _resolve_auth_settings(request: Optional[Request] = None) -> EnterpriseSettings:
    """Resolve active settings, honoring both test monkeypatches and isolated app state."""
    if settings is not default_settings:
        return settings
    if request is not None:
        app_obj = getattr(request, "app", None)
        state_obj = getattr(app_obj, "state", None)
        app_cfg = getattr(state_obj, "settings", None)
        if isinstance(app_cfg, EnterpriseSettings):
            return app_cfg
    return settings


def verify_access_token_string(
    raw_token: str,
    *,
    cfg: Optional[EnterpriseSettings] = None,
) -> DecodedToken:
    """Verify a raw serialized access JWT string via AccessTokenService."""
    active_cfg = cfg or _resolve_auth_settings()
    try:
        return AccessTokenService(active_cfg.auth).verify_token(
            raw_token,
            expected_use=TokenUse.ACCESS,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.message) from exc


def verify_bearer_access_token(authorization: Optional[str]) -> DecodedToken:
    """Validate Authorization header format and cryptographic JWT access-token claims."""
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization format")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Invalid authorization format")

    return verify_access_token_string(token)


def extract_access_token(
    request: Optional[Request],
    authorization: Optional[str],
    *,
    cfg: Optional[EnterpriseSettings] = None,
) -> str:
    """Extract JWT from explicit Bearer header first, falling back to HttpOnly access cookie."""
    if authorization is not None:
        if not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Invalid authorization format")
        bearer_token = authorization.split(" ", 1)[1].strip()
        if not bearer_token:
            raise HTTPException(status_code=401, detail="Invalid authorization format")
        return bearer_token

    if request is not None:
        active_cfg = cfg or _resolve_auth_settings(request)
        cookie_token = (request.cookies.get(active_cfg.cookies.access_cookie_name) or "").strip()
        if cookie_token:
            return cookie_token

    raise HTTPException(status_code=401, detail="Authentication credentials required")


def _normalize_utc(value: object) -> Optional[datetime]:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


# ── Current-user dependency ───────────────────────────────────────────────────

def get_current_user(
    request: Request,
    authorization: Optional[str] = Header(None),
) -> dict:
    """
    FastAPI dependency that:
    1. Extracts JWT from Authorization Bearer header or HttpOnly access cookie.
    2. Verifies JWT via AccessTokenService (iss/aud/alg/nbf/exp/token_use).
    3. Looks up the full user document from MongoDB.
    4. Enforces account lifecycle status, active session status, and tokens_valid_after watermark.
    """
    active_cfg = _resolve_auth_settings(request)
    raw_token = extract_access_token(request, authorization, cfg=active_cfg)
    decoded = verify_access_token_string(raw_token, cfg=active_cfg)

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
    authenticated_at = _normalize_utc(decoded.issued_at)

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
                if sess_created is not None:
                    authenticated_at = sess_created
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

    request.state.auth_authenticated_at = authenticated_at
    return user


def require_recent_auth(max_age_minutes: int = 15):
    """Dependency enforcing recent interactive authentication for destructive factor edits."""

    def _checker(
        request: Request,
        current_user: dict = Depends(get_current_user),
    ) -> dict:
        authenticated_at = _normalize_utc(getattr(request.state, "auth_authenticated_at", None))
        now = datetime.now(timezone.utc)
        if authenticated_at is None or (now - authenticated_at) > timedelta(minutes=max_age_minutes):
            raise HTTPException(
                status_code=403,
                detail=(
                    f"Recent authentication required (within {max_age_minutes} minutes). "
                    "Please sign in again before removing a sign-in method."
                ),
            )
        return current_user

    return _checker


def require_roles(allowed_roles: List[str]):
    """Dependency factory — restricts an endpoint to specific roles."""
    allowed_upper = [r.upper() for r in allowed_roles]

    def _checker(current_user: dict = Depends(get_current_user)) -> dict:
        role = str(current_user.get("role", "")).upper()
        if role not in allowed_upper:
            raise HTTPException(status_code=403, detail="Access denied")
        return current_user

    return _checker
