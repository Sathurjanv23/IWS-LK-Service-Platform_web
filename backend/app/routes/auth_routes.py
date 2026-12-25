"""
Authentication routes: register, verify OTP, resend OTP,
login, magic link, forgot/reset password.

Security decisions:
- Admin registration is blocked publicly; use `python seed.py` instead.
- Forgot-password always returns the same message (no user enumeration).
- Magic link and reset tokens are stored in MongoDB with TTL index.
- OTP is single-use (cleared after successful verification).
- Email failures during registration do NOT roll back user creation;
  the user can request a new OTP via /auth/resend-otp.
"""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

from app.api.standards import (
    ActiveSessionResponse,
    ActiveSessionsResponse,
    AuthMessageResponse,
    ChangePasswordResponse,
    LogoutAllResponse,
    LogoutResponse,
    RefreshSessionResponse,
    RevokeSessionResponse,
    SecurityActivityEventResponse,
    SecurityActivityResponse,
)
from app.config import settings as default_settings
from app.core.settings import EnterpriseSettings
from app.database import db_manager as default_db_manager
from app.database import tokens_collection, users_collection
from app.infrastructure.database.repositories.audit_repository import MongoAuthAuditRepository
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.infrastructure.database.repositories.rate_limit_repository import MongoAuthRateLimiter
from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
from app.infrastructure.database.repositories.user_repository import MongoUserRepository
from app.infrastructure.security.audit_logger import record_auth_event
from app.infrastructure.security.cookies import clear_session_cookies
from app.infrastructure.security.google_oidc import (
    GOOGLE_EXCHANGE_ENDPOINT,
    OAUTH_TX_COOKIE_NAME,
    GoogleOidcService,
    OAuthTransactionStart,
)
from app.infrastructure.security.security_alerts import notify_security_event
from app.infrastructure.security.session_issuer import (
    issue_login_session,
    list_user_sessions,
    revoke_all_user_sessions,
    revoke_current_session,
    revoke_target_session,
    revoke_user_sessions_on_credential_update,
    rotate_login_session,
)
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.audit_domain import (
    AuthAuditEventType,
    AuthAuditOutcome,
    AuthAuditService,
)
from app.modules.identity.domain import (
    EmailAddress,
    ExternalIdentity,
    ExternalProvider,
    HashScheme,
    LoginThrottleState,
    is_privileged_role,
)
from app.modules.identity.oauth_domain import (
    OAuthActionKind,
    ensure_unlink_keeps_auth_factor,
    evaluate_oauth_login_policy,
)
from app.modules.identity.rate_limit import AuthRateLimitService, RateLimitPolicy
from app.modules.identity.session_domain import DeviceMetadata, SessionRevocationReason
from app.modules.identity.token_domain import AuthTokenPurpose
from app.modules.identity.token_service import AuthTokenService
from app.routes.mfa_routes import issue_mfa_challenge_payload
from app.routes.authz_routes import me_permissions_router
from app.routes.mfa_routes import router as mfa_router
from app.routes.passkey_routes import router as passkey_router
from app.schemas.user_schema import (
    AcceptAdminInviteSchema,
    AdminLoginSchema,
    ChangePasswordSchema,
    EmailChangeConfirmSchema,
    EmailChangeRequestSchema,
    ForgotPasswordSchema,
    LoginSchema,
    MagicLinkRequestSchema,
    MagicLinkVerifySchema,
    OAuthExchangeSchema,
    RegisterSchema,
    ResendOtpSchema,
    ResetPasswordSchema,
    VerifyOtpSchema,
)
from app.services.otp_auth_service import register as secure_register
from app.services.otp_auth_service import resend as secure_resend
from app.services.otp_auth_service import verify as secure_verify
from app.shared.errors import (
    AuthenticationError,
    AuthorizationError,
    ConflictError,
    RateLimitError,
    ValidationError,
)
from app.utils.auth import (
    extract_access_token,
    get_current_user,
    hash_password,
    require_recent_auth,
    verify_access_token_string,
    verify_dummy_password,
    verify_password_with_rehash,
)
from app.utils.helpers import send_email, serialize_user
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse, RedirectResponse
from pymongo.errors import DuplicateKeyError
from slowapi import Limiter
from slowapi.util import get_remote_address

logger = logging.getLogger(__name__)
settings = default_settings

router = APIRouter(prefix="/auth", tags=["Authentication"])
limiter = Limiter(key_func=get_remote_address)


def _resolve_active_db():
    db_obj = getattr(users_collection, "database", None)
    if db_obj is not None:
        return db_obj
    return default_db_manager.get_database()


def _auth_token_service(cfg: Optional[EnterpriseSettings] = None) -> AuthTokenService:
    active_cfg = cfg or settings
    return AuthTokenService(
        MongoAuthTokenRepository(_resolve_active_db()),
        pepper=active_cfg.OTP_PEPPER,
    )


def _purpose_from_legacy_label(label: str) -> AuthTokenPurpose:
    if label == AuthTokenPurpose.MAGIC_LOGIN.value or label == "magic":
        return AuthTokenPurpose.MAGIC_LOGIN
    return AuthTokenPurpose.CREDENTIAL_RECOVERY


# ── OTP helpers ───────────────────────────────────────────────────────────────
# ── Token helpers (HMAC-hashed & single-use in auth_tokens) ───────────────────
def _store_token(
    email: str,
    token_type: str,
    *,
    cfg: Optional[EnterpriseSettings] = None,
    user_id: Optional[str] = None,
) -> str:
    """Issue a high-entropy HMAC-hashed one-time token in ``auth_tokens``."""
    active_cfg = cfg or settings
    purpose = _purpose_from_legacy_label(token_type)
    ttl_minutes = (
        active_cfg.MAGIC_LINK_EXPIRE_MINUTES
        if purpose == AuthTokenPurpose.MAGIC_LOGIN
        else active_cfg.RESET_TOKEN_EXPIRE_MINUTES
    )
    issued = _auth_token_service(active_cfg).issue_secret_token(
        purpose=purpose,
        destination=email,
        ttl_minutes=ttl_minutes,
        user_id=user_id,
    )
    return issued.plaintext_value


def _consume_token(token: str, token_type: str, *, cfg: Optional[EnterpriseSettings] = None) -> dict:
    """Atomically validate and consume a hashed one-time token from ``auth_tokens``."""
    purpose = _purpose_from_legacy_label(token_type)
    try:
        entity = _auth_token_service(cfg).consume_secret_token(
            purpose=purpose,
            raw_value=token,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc
    return {"email": entity.destination, "user_id": entity.user_id, "purpose": entity.purpose.value}


def _client_ip_for_limits(request: Request) -> str:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else "unknown"


def _enforce_rate_limits(
    request: Request,
    checks: list[tuple[RateLimitPolicy, str]],
) -> None:
    try:
        AuthRateLimitService(MongoAuthRateLimiter(_resolve_active_db())).enforce(checks)
    except RateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=exc.message,
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc


# ── REGISTER ──────────────────────────────────────────────────────────────────
@router.post("/register")
def register_user(data: RegisterSchema, request: Request):
    cfg = _resolve_active_settings(request)
    rl = cfg.rate_limits
    _enforce_rate_limits(
        request,
        [(RateLimitPolicy("register_ip", rl.register_per_ip, rl.window_seconds), _client_ip_for_limits(request))],
    )
    return secure_register(data)


# ── VERIFY OTP ────────────────────────────────────────────────────────────────
@router.post("/verify-otp")
def verify_otp(data: VerifyOtpSchema, request: Request):
    cfg = _resolve_active_settings(request)
    rl = cfg.rate_limits
    email = str(data.email).strip().lower()
    _enforce_rate_limits(
        request,
        [
            (RateLimitPolicy("otp_target", rl.otp_per_target, rl.window_seconds), email),
            (RateLimitPolicy("otp_ip", rl.login_per_ip, rl.window_seconds), _client_ip_for_limits(request)),
        ],
    )
    try:
        result = secure_verify(data)
    except HTTPException as exc:
        if exc.status_code == 423:
            user_doc = _find_user_for_login(email)
            record_auth_event(
                db=_resolve_active_db(),
                event_type=AuthAuditEventType.OTP_LOCKED,
                outcome=AuthAuditOutcome.BLOCKED,
                request=request,
                user_id=str(user_doc["_id"]) if user_doc else None,
                email=email,
            )
        raise

    verified_user = result.get("user") or {}
    record_auth_event(
        db=_resolve_active_db(),
        event_type=AuthAuditEventType.OTP_VERIFIED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=str(verified_user.get("id") or "") or None,
        actor_role=str(verified_user.get("role") or ""),
        email=email,
    )
    return result


# ── RESEND OTP ────────────────────────────────────────────────────────────────
@router.post("/resend-otp")
def resend_otp(data: ResendOtpSchema, request: Request):
    cfg = _resolve_active_settings(request)
    rl = cfg.rate_limits
    _enforce_rate_limits(
        request,
        [(RateLimitPolicy("otp_resend_ip", rl.register_per_ip, rl.window_seconds), _client_ip_for_limits(request))],
    )
    return secure_resend(data)


def _cas_rehash_password_if_needed(
    user: dict,
    plain_password: str,
    stored_hash: str,
    needs_rehash: bool,
) -> bool:
    """Atomically upgrade legacy/weak hashes to Argon2id using compare-and-swap on stored hash."""
    if not needs_rehash or not stored_hash:
        return False
    new_hash = hash_password(plain_password)
    ts = datetime.now(timezone.utc)
    result = users_collection.update_one(
        {"_id": user["_id"], "password": stored_hash},
        {
            "$set": {
                "password": new_hash,
                "password_scheme": HashScheme.ARGON2ID.value,
                "password_updated_at": ts,
                "password_rehashed_at": ts,
                "updated_at": ts,
            }
        },
    )
    if getattr(result, "modified_count", 0) == 1:
        user["password_scheme"] = HashScheme.ARGON2ID.value
        return True
    return False


def _resolve_active_settings(request: Request) -> EnterpriseSettings:
    if settings is not default_settings:
        return settings
    app_obj = getattr(request, "app", None)
    state_obj = getattr(app_obj, "state", None)
    app_cfg = getattr(state_obj, "settings", None)
    if isinstance(app_cfg, EnterpriseSettings):
        return app_cfg
    return settings


def _find_user_for_login(email: str) -> Optional[dict]:
    return users_collection.find_one({"$or": [{"normalized_email": email}, {"email": email}]})


def _as_utc_dt(value: object) -> Optional[datetime]:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _active_login_lock_expiry(user: Optional[dict], *, now: datetime) -> Optional[datetime]:
    if not user:
        return None
    candidates = [
        ts
        for ts in (_as_utc_dt(user.get("login_locked_until")), _as_utc_dt(user.get("locked_until")))
        if ts is not None and ts > now
    ]
    return max(candidates) if candidates else None


def _raise_if_login_locked(
    user: Optional[dict],
    *,
    now: datetime,
    request: Optional[Request] = None,
    email: str = "",
) -> None:
    lock_until = _active_login_lock_expiry(user, now=now)
    if lock_until is None:
        return
    retry_seconds = max(1, int((lock_until - now).total_seconds()))
    mins_left = max(1, (retry_seconds + 59) // 60)
    record_auth_event(
        db=_resolve_active_db(),
        event_type=AuthAuditEventType.LOGIN_LOCKED,
        outcome=AuthAuditOutcome.BLOCKED,
        request=request,
        user_id=str(user["_id"]) if user and user.get("_id") else None,
        actor_role=str(user.get("role") or "") if user else "",
        email=email or (str(user.get("email") or "") if user else None),
        metadata={"retry_after_seconds": retry_seconds},
        now=now,
    )
    raise HTTPException(
        status_code=423,
        detail=(
            "Account is temporarily locked due to consecutive failed attempts. "
            f"Please try again in {mins_left} minutes."
        ),
        headers={"Retry-After": str(retry_seconds)},
    )


def _record_login_failure(
    user: Optional[dict],
    *,
    now: datetime,
    active_cfg: EnterpriseSettings,
) -> Optional[LoginThrottleState]:
    if not user or not user.get("_id"):
        return None
    rl = active_cfg.rate_limits
    return MongoUserRepository(_resolve_active_db()).record_failed_login(
        str(user["_id"]),
        now=now,
        max_attempts=rl.login_max_attempts,
        lock_minutes=rl.login_lock_minutes,
    )


def _clear_login_throttle(user: Optional[dict], *, now: datetime) -> None:
    if not user or not user.get("_id"):
        return
    MongoUserRepository(_resolve_active_db()).reset_login_throttle(str(user["_id"]), now=now)


# ── LOGIN ─────────────────────────────────────────────────────────────────────
@router.post("/login")
def login_user(data: LoginSchema, request: Request, response: Response):
    active_cfg = _resolve_active_settings(request)
    rl = active_cfg.rate_limits
    email = str(data.email).strip().lower()
    _enforce_rate_limits(
        request,
        [
            (RateLimitPolicy("login_ip", rl.login_per_ip, rl.window_seconds), _client_ip_for_limits(request)),
            (RateLimitPolicy("login_acct", rl.login_per_account, rl.window_seconds), email),
        ],
    )
    now = datetime.now(timezone.utc)
    user = _find_user_for_login(email)
    _raise_if_login_locked(user, now=now, request=request, email=email)

    stored_hash = (user.get("password") or "") if user else ""
    if user and stored_hash:
        verification = verify_password_with_rehash(data.password, stored_hash)
    else:
        verify_dummy_password(data.password)
        verification = None

    # Use generic message to avoid user enumeration
    if not user or verification is None or not verification.valid:
        throttle_state = _record_login_failure(user, now=now, active_cfg=active_cfg)
        just_locked = bool(throttle_state and throttle_state.is_throttled(now))
        if just_locked:
            logger.warning(
                "Account temporarily locked after %s failed login attempts.",
                throttle_state.failed_attempts if throttle_state else 0,
            )
        record_auth_event(
            db=_resolve_active_db(),
            event_type=AuthAuditEventType.LOGIN_FAILED,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=str(user["_id"]) if user and user.get("_id") else None,
            actor_role=str(user.get("role") or "") if user else "",
            email=email,
            metadata={"locked": just_locked},
            now=now,
        )
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.get("email_verified"):
        raise HTTPException(
            status_code=403,
            detail="Please verify your email before logging in. Check your inbox or use /auth/resend-otp",
        )

    status_value = str(user.get("status") or "")
    if status_value == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended. Contact support.")
    if status_value == "Disabled":
        raise HTTPException(status_code=403, detail="Your account has been disabled. Contact support.")

    prior_failed_attempts = int(user.get("failed_login_attempts") or 0)
    _cas_rehash_password_if_needed(
        user,
        data.password,
        stored_hash,
        verification.needs_rehash,
    )
    _clear_login_throttle(user, now=now)

    active_db = _resolve_active_db()
    if user.get("mfa_enabled"):
        return issue_mfa_challenge_payload(
            user=user,
            role=user["role"],
            cfg=active_cfg,
            db=active_db,
            amr=("pwd",),
        )

    issued = issue_login_session(
        request,
        response,
        user=user,
        role=user["role"],
        cfg=active_cfg,
        db=active_db,
        amr=("pwd",),
        prior_failed_attempts=prior_failed_attempts,
    )
    return {
        "message": "Login successful",
        "token": issued.access_token,
        "access_token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
        "user": serialize_user(user),
    }


# ── REFRESH SESSION ──────────────────────────────────────────────────────────
@router.post("/refresh", response_model=RefreshSessionResponse)
def refresh_access_session(request: Request, response: Response):
    """Rotate the HttpOnly refresh credential and return a fresh short-lived access JWT."""
    active_cfg = _resolve_active_settings(request)
    rl = active_cfg.rate_limits
    _enforce_rate_limits(
        request,
        [(RateLimitPolicy("refresh_ip", rl.refresh_per_ip, rl.window_seconds), _client_ip_for_limits(request))],
    )
    try:
        issued = rotate_login_session(
            request,
            response,
            cfg=active_cfg,
            db=_resolve_active_db(),
            users_col=users_collection,
        )
    except AuthorizationError as exc:
        err = JSONResponse(status_code=403, content={"detail": exc.message})
        clear_session_cookies(err, cookie_settings=active_cfg.cookies)
        return err
    except AuthenticationError as exc:
        err = JSONResponse(status_code=401, content={"detail": exc.message})
        clear_session_cookies(err, cookie_settings=active_cfg.cookies)
        return err

    return {
        "access_token": issued.access_token,
        "token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
    }


# ── LOGOUT & LOGOUT-ALL ──────────────────────────────────────────────────────
@router.post("/logout", response_model=LogoutResponse)
def logout_session(
    request: Request,
    response: Response,
    authorization: Optional[str] = Header(None),
):
    """Revoke the active session (by JWT or refresh cookie) and expire browser cookies."""
    active_cfg = _resolve_active_settings(request)
    revoked = revoke_current_session(
        request,
        response,
        authorization=authorization,
        cfg=active_cfg,
        db=_resolve_active_db(),
    )
    return {"message": "Logged out successfully", "revoked": revoked}


def _extract_current_session_id(
    request: Request,
    active_cfg: EnterpriseSettings,
) -> Optional[str]:
    try:
        raw_access = extract_access_token(
            request,
            request.headers.get("authorization"),
            cfg=active_cfg,
        )
        return verify_access_token_string(raw_access, cfg=active_cfg).session_id
    except HTTPException:
        return None


@router.post("/logout-all", response_model=LogoutAllResponse)
def logout_all_sessions(
    request: Request,
    response: Response,
    keep_current: bool = False,
    current_user: dict = Depends(get_current_user),
):
    """Revoke all device sessions (or all other sessions when ``keep_current=true``)."""
    active_cfg = _resolve_active_settings(request)
    current_sid = _extract_current_session_id(request, active_cfg)

    revoked_count = revoke_all_user_sessions(
        response,
        user_id=str(current_user["_id"]),
        current_session_id=current_sid,
        keep_current=keep_current,
        cfg=active_cfg,
        db=_resolve_active_db(),
    )
    return {
        "message": (
            "Other sessions revoked successfully"
            if keep_current and current_sid
            else "All sessions revoked successfully"
        ),
        "revoked_count": revoked_count,
        "kept_current": bool(keep_current and current_sid),
    }


@router.get("/sessions", response_model=ActiveSessionsResponse)
def list_active_device_sessions(
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Return all active authenticated device sessions belonging to the current user."""
    active_cfg = _resolve_active_settings(request)
    current_sid = _extract_current_session_id(request, active_cfg)
    views = list_user_sessions(
        user_id=str(current_user["_id"]),
        current_session_id=current_sid,
        db=_resolve_active_db(),
    )
    items = [
        ActiveSessionResponse(
            session_id=v.session_id,
            device_label=v.device_label,
            ip_prefix=v.ip_prefix,
            amr=v.amr,
            created_at=v.created_at,
            last_seen_at=v.last_seen_at,
            expires_at=v.expires_at,
            is_current=v.is_current,
        )
        for v in views
    ]
    return ActiveSessionsResponse(sessions=items, total=len(items))


@router.delete("/sessions/{session_id}", response_model=RevokeSessionResponse)
def revoke_device_session(
    session_id: str,
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
):
    """Remotely revoke a specific active session owned by the current user."""
    active_cfg = _resolve_active_settings(request)
    current_sid = _extract_current_session_id(request, active_cfg)
    revoked = revoke_target_session(
        response,
        user_id=str(current_user["_id"]),
        target_session_id=session_id,
        current_session_id=current_sid,
        cfg=active_cfg,
        db=_resolve_active_db(),
    )
    if not revoked:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "message": "Session revoked successfully",
        "session_id": session_id,
        "is_current": bool(current_sid and session_id == current_sid),
    }


@router.get("/security-activity", response_model=SecurityActivityResponse)
def list_my_security_activity(
    limit: int = Query(20, ge=1, le=50),
    current_user: dict = Depends(get_current_user),
):
    """Return recent authentication and security events strictly scoped to the caller."""
    events = AuthAuditService(MongoAuthAuditRepository(_resolve_active_db())).list_user_activity(
        str(current_user["_id"]),
        limit=limit,
    )
    items = [
        SecurityActivityEventResponse(
            event_id=ev.event_id,
            event_type=ev.event_type.value,
            outcome=ev.outcome.value,
            device_label=ev.device_label,
            ip_prefix=ev.ip_prefix,
            created_at=ev.created_at,
        )
        for ev in events
    ]
    return SecurityActivityResponse(events=items, total=len(items))


# ── CURRENT USER ──────────────────────────────────────────────────────────────
@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return serialize_user(current_user)


# ── SEND MAGIC LINK ───────────────────────────────────────────────────────────
@router.post("/send-magic-link")
def send_magic_link(data: MagicLinkRequestSchema, request: Request):
    email = str(data.email).strip().lower()
    active_cfg = _resolve_active_settings(request)
    rl = active_cfg.rate_limits
    _enforce_rate_limits(
        request,
        [
            (RateLimitPolicy("recovery_target", rl.recovery_per_target, rl.window_seconds), email),
            (RateLimitPolicy("recovery_ip", rl.login_per_ip, rl.window_seconds), _client_ip_for_limits(request)),
        ],
    )
    user = users_collection.find_one({"$or": [{"normalized_email": email}, {"email": email}]})

    # Always return success to avoid enumeration
    if not user or not user.get("email_verified"):
        return {"message": "If this email is registered and verified, a magic link has been sent."}

    if user.get("status") in ("Suspended", "Disabled"):
        raise HTTPException(status_code=403, detail="Your account is unavailable.")

    active_cfg = _resolve_active_settings(request)
    token = _store_token(email, AuthTokenPurpose.MAGIC_LOGIN.value, cfg=active_cfg)
    magic_link = f"{active_cfg.FRONTEND_URL}/magic-login?token={token}"

    send_email(
        email,
        "IWS.LK — Magic Login Link",
        (
            f"Hello,\n\nClick the link below to log in:\n\n"
            f"  {magic_link}\n\n"
            f"This link expires in {settings.MAGIC_LINK_EXPIRE_MINUTES} minutes and can only be used once.\n\n"
            f"If you did not request this, please ignore this email.\n\nIWS.LK Team"
        ),
        raise_on_error=False,
    )
    return {"message": "If this email is registered and verified, a magic link has been sent."}


# ── VERIFY MAGIC LINK ────────────────────────────────────────────────────────
@router.post("/verify-magic-link")
def verify_magic_link(data: MagicLinkVerifySchema, request: Request, response: Response):
    active_cfg = _resolve_active_settings(request)
    record = _consume_token(data.token.strip(), AuthTokenPurpose.MAGIC_LOGIN.value, cfg=active_cfg)
    user = users_collection.find_one(
        {"$or": [{"normalized_email": record["email"]}, {"email": record["email"]}]}
    )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    magic_status = str(user.get("status") or "")
    if magic_status == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended. Contact support.")
    if magic_status == "Disabled":
        raise HTTPException(status_code=403, detail="Your account has been disabled. Contact support.")

    active_cfg = _resolve_active_settings(request)
    active_db = _resolve_active_db()
    if user.get("mfa_enabled"):
        return issue_mfa_challenge_payload(
            user=user,
            role=user["role"],
            cfg=active_cfg,
            db=active_db,
            amr=("magic_link",),
        )

    issued = issue_login_session(
        request,
        response,
        user=user,
        role=user["role"],
        cfg=active_cfg,
        db=active_db,
        amr=("magic_link",),
    )
    return {
        "message": "Magic link login successful",
        "token": issued.access_token,
        "access_token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
        "user": serialize_user(user),
    }


# ── FORGOT PASSWORD ───────────────────────────────────────────────────────────
@router.post("/forgot-password", response_model=AuthMessageResponse)
def forgot_password(data: ForgotPasswordSchema, request: Request):
    """Issue a user-bound recovery token when eligible while returning uniform responses."""
    email = str(data.email).strip().lower()
    active_cfg = _resolve_active_settings(request)
    rl = active_cfg.rate_limits
    _enforce_rate_limits(
        request,
        [
            (RateLimitPolicy("recovery_target", rl.recovery_per_target, rl.window_seconds), email),
            (RateLimitPolicy("recovery_ip", rl.login_per_ip, rl.window_seconds), _client_ip_for_limits(request)),
        ],
    )
    user = users_collection.find_one({"$or": [{"normalized_email": email}, {"email": email}]})
    active_db = _resolve_active_db()
    now = datetime.now(timezone.utc)
    status_value = str((user or {}).get("status") or "")
    is_available = status_value not in ("Suspended", "Disabled")
    is_eligible = bool(user and user.get("email_verified") and is_available)

    if is_eligible and user is not None:
        user_id = str(user["_id"])
        token = _store_token(
            email,
            AuthTokenPurpose.CREDENTIAL_RECOVERY.value,
            cfg=active_cfg,
            user_id=user_id,
        )
        reset_link = f"{active_cfg.FRONTEND_URL}/reset-password?token={token}"
        send_email(
            email,
            "IWS.LK — Password Reset Link",
            (
                f"Hello,\n\nClick the link below to reset your password:\n\n"
                f"  {reset_link}\n\n"
                f"This link expires in {active_cfg.RESET_TOKEN_EXPIRE_MINUTES} minutes.\n\n"
                f"If you did not request this, please ignore this email.\n\nIWS.LK Team"
            ),
            raise_on_error=False,
        )
        record_auth_event(
            db=active_db,
            event_type=AuthAuditEventType.CREDENTIAL_RECOVERY_REQUESTED,
            outcome=AuthAuditOutcome.SUCCESS,
            request=request,
            user_id=user_id,
            actor_role=str(user.get("role") or ""),
            email=email,
            now=now,
        )
    else:
        _auth_token_service(active_cfg).simulate_secret_token_work(
            purpose=AuthTokenPurpose.CREDENTIAL_RECOVERY
        )
        if user is not None:
            record_auth_event(
                db=active_db,
                event_type=AuthAuditEventType.CREDENTIAL_RECOVERY_REQUESTED,
                outcome=AuthAuditOutcome.BLOCKED,
                request=request,
                user_id=str(user["_id"]),
                actor_role=str(user.get("role") or ""),
                email=email,
                metadata={"reason": "account_unavailable" if not is_available else "email_unverified"},
                now=now,
            )

    return AuthMessageResponse(
        message="If an account with this email exists, a password reset link has been sent."
    )


# ── RESET PASSWORD ───────────────────────────────────────────────────────────
@router.post("/reset-password", response_model=AuthMessageResponse)
def reset_password(data: ResetPasswordSchema, request: Request, response: Response):
    """Consume single-use recovery token, update password to Argon2id, revoke sessions & keep MFA."""
    active_cfg = _resolve_active_settings(request)
    rl = active_cfg.rate_limits
    _enforce_rate_limits(
        request,
        [
            (
                RateLimitPolicy("recovery_reset_ip", rl.login_per_ip, rl.window_seconds),
                _client_ip_for_limits(request),
            )
        ],
    )
    record = _consume_token(
        data.token.strip(),
        AuthTokenPurpose.CREDENTIAL_RECOVERY.value,
        cfg=active_cfg,
    )
    raw_user_id = str(record.get("user_id") or "").strip()
    user = None
    if raw_user_id and ObjectId.is_valid(raw_user_id):
        user = users_collection.find_one({"_id": ObjectId(raw_user_id)})
    if user is None:
        user = users_collection.find_one(
            {"$or": [{"normalized_email": record["email"]}, {"email": record["email"]}]}
        )
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    active_db = _resolve_active_db()
    now = datetime.now(timezone.utc)
    user_id = str(user["_id"])
    status_value = str(user.get("status") or "")
    if status_value in ("Suspended", "Disabled"):
        record_auth_event(
            db=active_db,
            event_type=AuthAuditEventType.CREDENTIAL_RESET,
            outcome=AuthAuditOutcome.BLOCKED,
            request=request,
            user_id=user_id,
            actor_role=str(user.get("role") or ""),
            email=str(user.get("email") or ""),
            metadata={"reason": "account_unavailable"},
            now=now,
        )
        raise HTTPException(status_code=403, detail="Your account is unavailable. Contact support.")

    if not user.get("email_verified"):
        raise HTTPException(status_code=403, detail="Account email is not verified.")

    users_collection.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password": hash_password(data.password),
                "password_scheme": HashScheme.ARGON2ID.value,
                "password_updated_at": now,
                "failed_login_attempts": 0,
                "locked_until": None,
                "last_failed_login_at": None,
                "updated_at": now,
            }
        },
    )
    revoked_sessions = revoke_user_sessions_on_credential_update(
        user_id=user_id,
        reason=SessionRevocationReason.CREDENTIAL_RESET,
        cfg=active_cfg,
        db=active_db,
        response=response,
        keep_session_id=None,
        now=now,
    )
    record_auth_event(
        db=active_db,
        event_type=AuthAuditEventType.CREDENTIAL_RESET,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(user.get("role") or ""),
        email=str(user.get("email") or ""),
        metadata={
            "revoked_sessions": revoked_sessions,
            "mfa_preserved": bool(user.get("mfa_enabled")),
        },
        now=now,
    )
    notify_security_event(
        db=active_db,
        user=user,
        event_code=AuthAuditEventType.CREDENTIAL_RESET.value,
        subject="IWS.LK Security Alert: Account Recovery Completed",
        message="Your account sign-in credentials were reset and active sessions were signed out.",
        device=DeviceMetadata.from_request(
            user_agent=request.headers.get("user-agent"),
            ip_address=_client_ip_for_limits(request),
        ),
        now=now,
    )
    return AuthMessageResponse(
        message="Password reset successfully. You can now log in with your new password."
    )


def _verify_totp_step_up_for_user(
    *,
    current_user: dict,
    raw_code: str,
    cfg: EnterpriseSettings,
    db: Any,
    now: datetime,
) -> bool:
    envelope = str(current_user.get("mfa_totp_envelope") or "").strip()
    if not envelope:
        return False
    user_id = str(current_user["_id"])
    try:
        slot = TotpService(cfg.MFA_ENCRYPTION_KEY).verify_matching_slot(
            user_id=user_id,
            encrypted_envelope=envelope,
            raw_code=raw_code,
            used_slots=list(current_user.get("mfa_used_totp_slots") or ()),
            now=now,
        )
    except ValidationError:
        return False
    if slot is None:
        return False
    return MongoMfaRepository(db).claim_totp_slot(user_id, slot, now=now)


def perform_change_password(
    *,
    data: ChangePasswordSchema,
    request: Request,
    response: Response,
    current_user: dict,
) -> ChangePasswordResponse:
    """Shared hardened password change flow enforcing verification, Argon2id & session invalidation."""
    active_cfg = _resolve_active_settings(request)
    active_db = _resolve_active_db()
    user_id = str(current_user["_id"])
    rl = active_cfg.rate_limits
    _enforce_rate_limits(
        request,
        [
            (RateLimitPolicy("change_password_user", rl.mfa_per_user, rl.window_seconds), user_id),
            (
                RateLimitPolicy("change_password_ip", rl.login_per_ip, rl.window_seconds),
                _client_ip_for_limits(request),
            ),
        ],
    )

    now = datetime.now(timezone.utc)
    stored_hash = str(current_user.get("password") or "").strip()
    if stored_hash:
        verification = verify_password_with_rehash(data.current_password or "", stored_hash)
        if not verification.valid:
            record_auth_event(
                db=active_db,
                event_type=AuthAuditEventType.CREDENTIAL_CHANGED,
                outcome=AuthAuditOutcome.FAILURE,
                request=request,
                user_id=user_id,
                actor_role=str(current_user.get("role") or ""),
                email=str(current_user.get("email") or ""),
                metadata={"reason": "invalid_current_password"},
                now=now,
            )
            raise HTTPException(status_code=400, detail="Current password is incorrect")

        if data.new_password == data.current_password:
            raise HTTPException(status_code=400, detail="New password must differ from your current password.")

        if data.code is not None and data.code.strip():
            if not _verify_totp_step_up_for_user(
                current_user=current_user,
                raw_code=data.code,
                cfg=active_cfg,
                db=active_db,
                now=now,
            ):
                record_auth_event(
                    db=active_db,
                    event_type=AuthAuditEventType.CREDENTIAL_CHANGED,
                    outcome=AuthAuditOutcome.FAILURE,
                    request=request,
                    user_id=user_id,
                    actor_role=str(current_user.get("role") or ""),
                    email=str(current_user.get("email") or ""),
                    metadata={"reason": "invalid_mfa_stepup"},
                    now=now,
                )
                raise HTTPException(status_code=401, detail="Invalid verification code.")
    else:
        if not current_user.get("mfa_enabled"):
            record_auth_event(
                db=active_db,
                event_type=AuthAuditEventType.CREDENTIAL_CHANGED,
                outcome=AuthAuditOutcome.BLOCKED,
                request=request,
                user_id=user_id,
                actor_role=str(current_user.get("role") or ""),
                email=str(current_user.get("email") or ""),
                metadata={"reason": "step_up_required"},
                now=now,
            )
            raise HTTPException(
                status_code=400,
                detail="Accounts without a local password must set one via /auth/forgot-password or enable MFA first.",
            )
        if not (data.code or "").strip():
            raise HTTPException(
                status_code=401,
                detail="TOTP verification code is required for passwordless account updates.",
            )
        if not _verify_totp_step_up_for_user(
            current_user=current_user,
            raw_code=data.code or "",
            cfg=active_cfg,
            db=active_db,
            now=now,
        ):
            record_auth_event(
                db=active_db,
                event_type=AuthAuditEventType.CREDENTIAL_CHANGED,
                outcome=AuthAuditOutcome.FAILURE,
                request=request,
                user_id=user_id,
                actor_role=str(current_user.get("role") or ""),
                email=str(current_user.get("email") or ""),
                metadata={"reason": "invalid_mfa_stepup"},
                now=now,
            )
            raise HTTPException(status_code=401, detail="Invalid verification code.")

    users_collection.update_one(
        {"_id": current_user["_id"]},
        {
            "$set": {
                "password": hash_password(data.new_password),
                "password_scheme": HashScheme.ARGON2ID.value,
                "password_updated_at": now,
                "updated_at": now,
            }
        },
    )

    current_sid = _extract_current_session_id(request, active_cfg)
    keep_sid = current_sid if (data.keep_current_session and current_sid) else None
    revoked_sessions = revoke_user_sessions_on_credential_update(
        user_id=user_id,
        reason=SessionRevocationReason.CREDENTIAL_CHANGE,
        cfg=active_cfg,
        db=active_db,
        response=response,
        keep_session_id=keep_sid,
        now=now,
    )
    record_auth_event(
        db=active_db,
        event_type=AuthAuditEventType.CREDENTIAL_CHANGED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(current_user.get("role") or ""),
        email=str(current_user.get("email") or ""),
        session_id=current_sid,
        metadata={"revoked_sessions": revoked_sessions, "keep_current_session": bool(keep_sid)},
        now=now,
    )
    notify_security_event(
        db=active_db,
        user=current_user,
        event_code=AuthAuditEventType.CREDENTIAL_CHANGED.value,
        subject="IWS.LK Security Alert: Account Credentials Updated",
        message="Your account sign-in credentials were updated cleanly.",
        device=DeviceMetadata.from_request(
            user_agent=request.headers.get("user-agent"),
            ip_address=_client_ip_for_limits(request),
        ),
        now=now,
    )
    return ChangePasswordResponse(
        message="Password changed successfully",
        revoked_sessions=revoked_sessions,
    )


@router.post("/change-password", response_model=ChangePasswordResponse)
@router.put("/change-password", response_model=ChangePasswordResponse)
def change_password_route(
    data: ChangePasswordSchema,
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
):
    """Change authenticated user password with re-verification and session invalidation."""
    return perform_change_password(
        data=data,
        request=request,
        response=response,
        current_user=current_user,
    )


# ── EMAIL CHANGE VERIFICATION ─────────────────────────────────────────────────
@router.post("/request-email-change")
def request_email_change(
    data: EmailChangeRequestSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Send a 6-digit OTP bound to the authenticated user and new email address."""
    new_email = str(data.new_email).strip().lower()
    current_email = str(current_user.get("email") or "").strip().lower()
    if new_email == current_email:
        raise HTTPException(status_code=400, detail="New email must differ from your current email.")

    stored_hash = str(current_user.get("password") or "")
    if stored_hash:
        verification = verify_password_with_rehash(data.current_password or "", stored_hash)
        if not verification.valid:
            raise HTTPException(status_code=401, detail="Current password is invalid.")

    existing = users_collection.find_one(
        {"$or": [{"normalized_email": new_email}, {"email": new_email}]}
    )
    if existing and str(existing["_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    active_cfg = _resolve_active_settings(request)
    issued = _auth_token_service(active_cfg).issue_otp(
        purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
        destination=new_email,
        user_id=str(current_user["_id"]),
        ttl_minutes=active_cfg.OTP_EXPIRE_MINUTES,
        max_attempts=active_cfg.OTP_MAX_ATTEMPTS,
    )
    sent = send_email(
        new_email,
        "IWS.LK — Verify Your New Email Address",
        (
            f"Hello,\n\nYour email change verification code is: {issued.plaintext_value}\n\n"
            f"This code expires in {active_cfg.OTP_EXPIRE_MINUTES} minutes.\n\n"
            "If you did not request an email change, ignore this message.\n\nIWS.LK Security Team"
        ),
        raise_on_error=False,
    )
    if not sent:
        raise HTTPException(
            status_code=503,
            detail="Unable to send verification email. Please try again later.",
        )
    record_auth_event(
        db=_resolve_active_db(),
        event_type=AuthAuditEventType.EMAIL_CHANGE_REQUESTED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=str(current_user["_id"]),
        actor_role=str(current_user.get("role") or ""),
        email=new_email,
    )
    return {
        "message": "Verification OTP sent to your new email address.",
        "new_email": new_email,
    }


@router.post("/confirm-email-change")
def confirm_email_change(
    data: EmailChangeConfirmSchema,
    request: Request,
    current_user: dict = Depends(get_current_user),
):
    """Atomically verify destination- and user-bound OTP and update account email."""
    new_email = str(data.new_email).strip().lower()
    active_cfg = _resolve_active_settings(request)
    try:
        _auth_token_service(active_cfg).verify_and_consume_otp(
            purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
            destination=new_email,
            candidate_code=data.otp,
            user_id=str(current_user["_id"]),
        )
    except (AuthenticationError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc

    existing = users_collection.find_one(
        {"$or": [{"normalized_email": new_email}, {"email": new_email}]}
    )
    if existing and str(existing["_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    now = datetime.now(timezone.utc)
    try:
        users_collection.update_one(
            {"_id": current_user["_id"]},
            {
                "$set": {
                    "email": new_email,
                    "normalized_email": new_email,
                    "email_verified": True,
                    "updated_at": now,
                }
            },
        )
    except DuplicateKeyError as exc:
        raise HTTPException(status_code=409, detail="An account with this email already exists.") from exc

    record_auth_event(
        db=_resolve_active_db(),
        event_type=AuthAuditEventType.EMAIL_CHANGED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=str(current_user["_id"]),
        actor_role=str(current_user.get("role") or ""),
        email=new_email,
        now=now,
    )
    return {
        "message": "Email address updated successfully.",
        "email": new_email,
    }


# ── ADMIN AUTHENTICATION ──────────────────────────────────────────────────────
@router.post("/admin/login")
def admin_login(data: AdminLoginSchema, request: Request, response: Response):
    """
    Dedicated secure login for administrators (SUPER_ADMIN, ADMIN, SUPPORT_ADMIN, VERIFICATION_ADMIN).
    Enforces server-side stored role check, account lockout protection, and audit logging.
    """
    email = str(data.email).strip().lower()
    active_cfg = _resolve_active_settings(request)
    rl = active_cfg.rate_limits
    _enforce_rate_limits(
        request,
        [
            (RateLimitPolicy("admin_login_ip", rl.login_per_ip, rl.window_seconds), _client_ip_for_limits(request)),
            (RateLimitPolicy("admin_login_acct", rl.login_per_account, rl.window_seconds), email),
        ],
    )
    now = datetime.now(timezone.utc)
    user = _find_user_for_login(email)

    ADMIN_ROLES = ("ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN")

    # Enforce bounded temporary account lockout separately from permanent administrative suspension
    _raise_if_login_locked(user, now=now, request=request, email=email)

    # Validate user exists and has an authorized admin role
    is_admin = bool(
        user and (
            str(user.get("role", "")).upper() in ADMIN_ROLES or
            str(user.get("admin_role", "")).upper() in ADMIN_ROLES
        )
    )

    # Constant-time password check or dummy Argon2id verify to mitigate timing enumeration
    stored_hash = (user.get("password") or "") if user else ""
    if user and stored_hash:
        verification = verify_password_with_rehash(data.password, stored_hash)
    else:
        verify_dummy_password(data.password)
        verification = None
    valid_password = bool(verification and verification.valid)

    if not user or not is_admin or not valid_password:
        throttle_state = _record_login_failure(user, now=now, active_cfg=active_cfg)
        just_locked = bool(throttle_state and throttle_state.is_throttled(now))
        if just_locked:
            logger.warning(
                "Admin login temporarily locked after %s consecutive failed attempts.",
                throttle_state.failed_attempts if throttle_state else 0,
            )

        # Record failed audit event without logging credentials
        from app.database import audit_collection
        audit_collection.insert_one({
            "action": "ADMIN_LOGIN_FAILED",
            "email": email,
            "ip": _client_ip_for_limits(request),
            "created_at": now,
        })
        record_auth_event(
            db=_resolve_active_db(),
            event_type=AuthAuditEventType.ADMIN_LOGIN_FAILED,
            outcome=AuthAuditOutcome.FAILURE,
            request=request,
            user_id=str(user["_id"]) if user and user.get("_id") else None,
            actor_role=str(user.get("role") or "") if user else "",
            email=email,
            metadata={"locked": just_locked},
            now=now,
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid admin credentials or account access is unavailable.",
        )

    # Check status
    admin_status = str(user.get("status") or "")
    if admin_status == "Suspended":
        raise HTTPException(status_code=403, detail="Your administrative account has been suspended.")
    if admin_status == "Disabled":
        raise HTTPException(status_code=403, detail="Your administrative account has been disabled.")

    prior_failed_attempts = int(user.get("failed_login_attempts") or 0)
    _cas_rehash_password_if_needed(
        user,
        data.password,
        stored_hash,
        bool(verification and verification.needs_rehash),
    )
    _clear_login_throttle(user, now=now)

    admin_role = str(user.get("admin_role") or user.get("role") or "ADMIN").upper()
    active_cfg = _resolve_active_settings(request)
    active_db = _resolve_active_db()
    if user.get("mfa_enabled"):
        return issue_mfa_challenge_payload(
            user=user,
            role="ADMIN",
            cfg=active_cfg,
            db=active_db,
            amr=("pwd",),
        )

    issued = issue_login_session(
        request,
        response,
        user=user,
        role=str("ADMIN"),
        cfg=active_cfg,
        db=active_db,
        amr=("pwd",),
        prior_failed_attempts=prior_failed_attempts,
    )

    # Record successful login in audit log
    from app.database import audit_collection
    audit_collection.insert_one({
        "admin_id": str(user["_id"]),
        "action": "ADMIN_LOGIN_SUCCESS",
        "email": email,
        "role": admin_role,
        "session_id": issued.session_id,
        "created_at": now,
    })

    return {
        "message": "Admin authentication successful",
        "token": issued.access_token,
        "access_token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
        "user": {
            **serialize_user(user),
            "admin_role": admin_role,
        },
    }


# ── ACCEPT ADMIN INVITATION ───────────────────────────────────────────────────
@router.post("/admin/accept-invite")
def accept_admin_invite(data: AcceptAdminInviteSchema, request: Request):
    """
    Invited administrator sets their password and activates their account.
    """
    active_cfg = _resolve_active_settings(request)
    raw_invite = data.token.strip()
    invite_email: Optional[str] = None
    try:
        consumed = _auth_token_service(active_cfg).consume_secret_token(
            purpose=AuthTokenPurpose.ADMIN_INVITE,
            raw_value=raw_invite,
        )
        invite_email = consumed.destination
    except AuthenticationError:
        legacy_record = tokens_collection.find_one({"token": raw_invite, "type": "admin_invite"})
        if not legacy_record or legacy_record.get("expires_at") < datetime.utcnow() or legacy_record.get("used"):
            raise HTTPException(status_code=400, detail="Invalid or expired invitation link")
        tokens_collection.delete_one({"_id": legacy_record["_id"]})
        invite_email = str(legacy_record["email"]).strip().lower()

    user = users_collection.find_one({"$or": [{"normalized_email": invite_email}, {"email": invite_email}]})
    if not user:
        raise HTTPException(status_code=404, detail="Invited administrator account not found")

    now = datetime.now(timezone.utc)
    users_collection.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password": hash_password(data.password),
                "password_scheme": HashScheme.ARGON2ID.value,
                "password_updated_at": now,
                "phone": data.phone or user.get("phone", "0770000000"),
                "status": "Active",
                "email_verified": True,
                "updated_at": now,
            }
        },
    )

    from app.database import audit_collection
    audit_collection.insert_one({
        "admin_id": str(user["_id"]),
        "action": "ADMIN_INVITE_ACCEPTED",
        "email": user["email"],
        "created_at": datetime.utcnow(),
    })

    return {"message": "Admin account activated successfully! You can now log in at /admin/login"}


# ── GOOGLE OAUTH (OIDC + PKCE + Single-Use Exchange) ───────────────────────────
_google_jwk_resolver = None


def _google_oidc_service(cfg: EnterpriseSettings) -> GoogleOidcService:
    return GoogleOidcService(
        cfg=cfg,
        token_repo=MongoAuthTokenRepository(_resolve_active_db()),
        jwk_resolver=_google_jwk_resolver,
    )


def _exchange_google_code(
    cfg: EnterpriseSettings,
    *,
    code: str,
    pkce_verifier: str,
) -> dict:
    import requests

    res = requests.post(
        GOOGLE_EXCHANGE_ENDPOINT,
        data={
            "client_id": cfg.GOOGLE_CLIENT_ID,
            "client_secret": cfg.GOOGLE_CLIENT_SECRET,
            "code": code,
            "code_verifier": pkce_verifier,
            "grant_type": "authorization_code",
            "redirect_uri": cfg.GOOGLE_REDIRECT_URI,
        },
        timeout=10,
    )
    return res.json()


def _set_oauth_tx_cookie(resp: Response, tx: OAuthTransactionStart, cfg: EnterpriseSettings) -> None:
    resp.set_cookie(
        key=OAUTH_TX_COOKIE_NAME,
        value=tx.cookie_binding,
        max_age=tx.max_age_seconds,
        path="/",
        domain=cfg.cookies.domain,
        secure=cfg.cookies.secure,
        httponly=True,
        samesite="lax",
    )


def _clear_oauth_tx_cookie(resp: Response, cfg: EnterpriseSettings) -> None:
    resp.delete_cookie(
        key=OAUTH_TX_COOKIE_NAME,
        path="/",
        domain=cfg.cookies.domain,
        secure=cfg.cookies.secure,
        httponly=True,
        samesite="lax",
    )


def _oauth_error_redirect(frontend_url: str, err_code: str, cfg: EnterpriseSettings) -> RedirectResponse:
    resp = RedirectResponse(f"{frontend_url}/login?error={err_code}")
    _clear_oauth_tx_cookie(resp, cfg)
    return resp


@router.get("/google/url")
def get_google_auth_url(request: Request, response: Response):
    """Initialize a CSRF/PKCE/nonce OAuth transaction and return Google's authorize URL."""
    active_cfg = _resolve_active_settings(request)
    try:
        tx = _google_oidc_service(active_cfg).start_transaction(flow_mode="login")
    except AuthenticationError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    _set_oauth_tx_cookie(response, tx, active_cfg)
    return {"url": tx.authorize_url}


@router.get("/google/login")
def google_login_redirect(request: Request):
    """Initialize OIDC PKCE/state/nonce transaction, bind cookie, and redirect to Google."""
    active_cfg = _resolve_active_settings(request)
    try:
        tx = _google_oidc_service(active_cfg).start_transaction(flow_mode="login")
    except AuthenticationError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    redirect = RedirectResponse(tx.authorize_url)
    _set_oauth_tx_cookie(redirect, tx, active_cfg)
    return redirect


@router.get("/google/callback")
def google_oauth_callback(
    request: Request,
    code: Optional[str] = None,
    state: Optional[str] = None,
    error: Optional[str] = None,
):
    """Verify OAuth state, exchange PKCE code, validate OIDC assertion, and redirect with one-time code."""
    active_cfg = _resolve_active_settings(request)
    if error or not code:
        logger.warning("Google OAuth error or cancelled: %s", error)
        return _oauth_error_redirect(active_cfg.FRONTEND_URL, "google_oauth_cancelled", active_cfg)

    oidc_svc = _google_oidc_service(active_cfg)
    try:
        tx = oidc_svc.verify_and_consume_transaction(
            state=state,
            cookie_binding=request.cookies.get(OAUTH_TX_COOKIE_NAME),
            require_cookie=True,
        )
    except AuthenticationError as exc:
        logger.warning("Google OAuth state check failed: %s", exc.message)
        return _oauth_error_redirect(active_cfg.FRONTEND_URL, "google_state_invalid", active_cfg)

    try:
        exchange_payload = _exchange_google_code(
            active_cfg,
            code=code,
            pkce_verifier=tx.pkce_verifier,
        )
        id_assertion = str(exchange_payload.get("id_token") or "")
        if not id_assertion:
            return _oauth_error_redirect(active_cfg.FRONTEND_URL, "google_token_failed", active_cfg)

        profile = oidc_svc.verify_id_assertion(
            id_assertion=id_assertion,
            expected_nonce=tx.expected_nonce,
        )
    except AuthenticationError as exc:
        logger.warning("Google OIDC verification failed: %s", exc.message)
        return _oauth_error_redirect(active_cfg.FRONTEND_URL, "google_auth_failed", active_cfg)
    except Exception as exc:
        logger.error("Google OAuth callback network/processing error: %s", exc)
        return _oauth_error_redirect(active_cfg.FRONTEND_URL, "google_auth_failed", active_cfg)

    if tx.flow_mode == "link" and tx.owner_user_id:
        owner = users_collection.find_one({"_id": ObjectId(tx.owner_user_id)}) if ObjectId.is_valid(tx.owner_user_id) else None
        if not owner or is_privileged_role(str(owner.get("role") or "")) or is_privileged_role(str(owner.get("admin_role") or "")):
            return _oauth_error_redirect(active_cfg.FRONTEND_URL, "oauth_admin_blocked", active_cfg)
        repo = MongoUserRepository(_resolve_active_db())
        try:
            repo.link_external_identity(
                tx.owner_user_id,
                ExternalIdentity(
                    provider=ExternalProvider.GOOGLE,
                    provider_subject=profile.provider_subject,
                    email=EmailAddress(profile.email),
                    email_verified=True,
                    linked_at=datetime.now(timezone.utc),
                ),
            )
        except ConflictError:
            resp = RedirectResponse(f"{active_cfg.FRONTEND_URL}/profile?oauth_link=conflict")
            _clear_oauth_tx_cookie(resp, active_cfg)
            return resp
        record_auth_event(
            db=_resolve_active_db(),
            event_type=AuthAuditEventType.OAUTH_LINKED,
            outcome=AuthAuditOutcome.SUCCESS,
            request=request,
            user_id=tx.owner_user_id,
            actor_role=str(owner.get("role") or ""),
            email=profile.email,
            metadata={"provider": ExternalProvider.GOOGLE.value},
        )
        link_resp = RedirectResponse(f"{active_cfg.FRONTEND_URL}/profile?oauth_link=success")
        _clear_oauth_tx_cookie(link_resp, active_cfg)
        return link_resp

    user_by_subject = users_collection.find_one(
        {
            "$or": [
                {
                    "external_identities": {
                        "$elemMatch": {
                            "provider": "google",
                            "provider_subject": profile.provider_subject,
                        }
                    }
                },
                {"google_id": profile.provider_subject},
            ]
        }
    )
    user_by_email = users_collection.find_one(
        {"$or": [{"normalized_email": profile.email}, {"email": profile.email}]}
    )

    try:
        action, target_user = evaluate_oauth_login_policy(
            profile=profile,
            user_by_subject=user_by_subject,
            user_by_email=user_by_email,
        )
    except AuthorizationError as exc:
        err_key = (
            "oauth_admin_blocked"
            if "administrative" in exc.message.lower()
            else "account_suspended"
        )
        return _oauth_error_redirect(active_cfg.FRONTEND_URL, err_key, active_cfg)
    except ConflictError:
        return _oauth_error_redirect(active_cfg.FRONTEND_URL, "oauth_link_required", active_cfg)
    except ValidationError:
        return _oauth_error_redirect(active_cfg.FRONTEND_URL, "google_email_missing", active_cfg)

    now = datetime.now(timezone.utc)
    if action in (OAuthActionKind.LOGIN_EXISTING, OAuthActionKind.LINK_LEGACY_SOCIAL) and target_user is not None:
        user_id = str(target_user["_id"])
        existing_links = list(target_user.get("external_identities") or [])
        already_has_link = any(
            isinstance(link, dict)
            and link.get("provider") == "google"
            and link.get("provider_subject") == profile.provider_subject
            for link in existing_links
        )
        if not already_has_link:
            existing_links.append(
                {
                    "provider": "google",
                    "provider_subject": profile.provider_subject,
                    "email": profile.email,
                    "linked_at": now,
                }
            )
        users_collection.update_one(
            {"_id": target_user["_id"]},
            {
                "$set": {
                    "normalized_email": str(target_user.get("email") or profile.email).strip().lower(),
                    "google_id": profile.provider_subject,
                    "external_identities": existing_links,
                    "email_verified": True,
                    "avatar_url": target_user.get("avatar_url") or profile.picture_url,
                    "last_login_at": now,
                    "updated_at": now,
                }
            },
        )
    else:
        first_name = profile.given_name or "Google"
        last_name = profile.family_name or "User"
        new_user = {
            "email": profile.email,
            "normalized_email": profile.email,
            "first_name": first_name,
            "last_name": last_name,
            "name": f"{first_name} {last_name}".strip(),
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
            "auth_provider": "google",
            "google_id": profile.provider_subject,
            "external_identities": [
                {
                    "provider": "google",
                    "provider_subject": profile.provider_subject,
                    "email": profile.email,
                    "linked_at": now,
                }
            ],
            "avatar_url": profile.picture_url,
            "district": "Colombo",
            "town": "Colombo",
            "created_at": now,
            "last_login_at": now,
        }
        try:
            insert_res = users_collection.insert_one(new_user)
            user_id = str(insert_res.inserted_id)
        except DuplicateKeyError:
            return _oauth_error_redirect(active_cfg.FRONTEND_URL, "oauth_link_required", active_cfg)

    exchange = _auth_token_service(active_cfg).issue_secret_token(
        purpose=AuthTokenPurpose.OAUTH_EXCHANGE,
        destination=profile.email,
        user_id=user_id,
        ttl_minutes=2,
        metadata={"amr": ["federated", "google"]},
    )
    redirect_resp = RedirectResponse(
        f"{active_cfg.FRONTEND_URL}/login?oauth_code={exchange.plaintext_value}"
    )
    _clear_oauth_tx_cookie(redirect_resp, active_cfg)
    return redirect_resp


@router.post("/oauth/exchange")
def exchange_oauth_login_code(
    data: OAuthExchangeSchema,
    request: Request,
    response: Response,
):
    """Consume a short-lived single-use OAuth exchange code and establish HttpOnly session cookies."""
    active_cfg = _resolve_active_settings(request)
    try:
        consumed = _auth_token_service(active_cfg).consume_secret_token(
            purpose=AuthTokenPurpose.OAUTH_EXCHANGE,
            raw_value=data.code,
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=401, detail=exc.message) from exc

    if not consumed.user_id:
        raise HTTPException(status_code=401, detail="Invalid OAuth session exchange")

    try:
        user_oid = ObjectId(consumed.user_id)
    except InvalidId as exc:
        raise HTTPException(status_code=401, detail="Invalid OAuth account subject") from exc

    user = users_collection.find_one({"_id": user_oid})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    if is_privileged_role(str(user.get("role") or "")) or is_privileged_role(
        str(user.get("admin_role") or "")
    ):
        raise HTTPException(
            status_code=403,
            detail="Privileged administrative accounts cannot sign in via OAuth.",
        )

    status_val = str(user.get("status") or "")
    if status_val == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended. Contact support.")
    if status_val == "Disabled":
        raise HTTPException(status_code=403, detail="Your account has been disabled. Contact support.")

    active_db = _resolve_active_db()
    if user.get("mfa_enabled"):
        return issue_mfa_challenge_payload(
            user=user,
            role=str(user.get("role") or "CLIENT"),
            cfg=active_cfg,
            db=active_db,
            amr=("federated", "google"),
        )

    issued = issue_login_session(
        request,
        response,
        user=user,
        role=str(user.get("role") or "CLIENT"),
        cfg=active_cfg,
        db=active_db,
        amr=("federated", "google"),
    )
    return {
        "message": "Google authentication successful",
        "token": issued.access_token,
        "access_token": issued.access_token,
        "token_type": issued.scheme,
        "expires_in": issued.expires_in,
        "session_id": issued.session_id,
        "user": serialize_user(user),
    }


@router.get("/oauth/links")
def list_oauth_links(current_user: dict = Depends(get_current_user)):
    """Return linked external OAuth providers and local-credential availability."""
    raw_links = list(current_user.get("external_identities") or [])
    providers = []
    seen = set()
    for item in raw_links:
        if not isinstance(item, dict):
            continue
        prov = str(item.get("provider") or "").lower()
        if not prov:
            continue
        seen.add(prov)
        providers.append(
            {
                "provider": prov,
                "email": item.get("email") or current_user.get("email"),
                "linked_at": item.get("linked_at"),
            }
        )
    if current_user.get("google_id") and "google" not in seen:
        providers.append(
            {
                "provider": "google",
                "email": current_user.get("email"),
                "linked_at": None,
            }
        )
    return {
        "has_password": bool(str(current_user.get("password") or "").strip()),
        "providers": providers,
    }


@router.post("/oauth/google/link-url")
def start_google_link_flow(
    request: Request,
    response: Response,
    current_user: dict = Depends(get_current_user),
):
    """Initialize an authenticated OAuth PKCE transaction to explicitly link Google."""
    if is_privileged_role(str(current_user.get("role") or "")) or is_privileged_role(
        str(current_user.get("admin_role") or "")
    ):
        raise HTTPException(
            status_code=403,
            detail="Administrative accounts cannot link external OAuth providers.",
        )

    active_cfg = _resolve_active_settings(request)
    try:
        tx = _google_oidc_service(active_cfg).start_transaction(
            flow_mode="link",
            owner_user_id=str(current_user["_id"]),
        )
    except AuthenticationError as exc:
        raise HTTPException(status_code=503, detail=exc.message) from exc
    _set_oauth_tx_cookie(response, tx, active_cfg)
    return {"url": tx.authorize_url}


@router.delete("/oauth/links/google")
def unlink_google_account(
    request: Request,
    current_user: dict = Depends(require_recent_auth()),
):
    """Explicitly unlink Google provider while preventing removal of sole authentication factor."""
    active_db = _resolve_active_db()
    user_id = str(current_user["_id"])
    passkey_count = active_db["webauthn_credentials"].count_documents(
        {"user_id": user_id, "revoked_at": None}
    )
    try:
        ensure_unlink_keeps_auth_factor(
            current_user,
            provider="google",
            active_passkey_count=passkey_count,
        )
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=exc.message) from exc

    has_google = bool(current_user.get("google_id")) or any(
        isinstance(item, dict) and str(item.get("provider") or "").lower() == "google"
        for item in (current_user.get("external_identities") or [])
    )
    if not has_google:
        raise HTTPException(status_code=404, detail="Google account is not linked.")

    MongoUserRepository(active_db).unlink_external_identity(
        user_id,
        ExternalProvider.GOOGLE,
        updated_at=datetime.now(timezone.utc),
    )
    record_auth_event(
        db=active_db,
        event_type=AuthAuditEventType.OAUTH_UNLINKED,
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=str(current_user.get("role") or ""),
        email=str(current_user.get("email") or ""),
        metadata={"provider": ExternalProvider.GOOGLE.value},
    )
    return {"message": "Google account unlinked successfully.", "provider": "google"}


router.include_router(me_permissions_router)
router.include_router(mfa_router)
router.include_router(passkey_router)


