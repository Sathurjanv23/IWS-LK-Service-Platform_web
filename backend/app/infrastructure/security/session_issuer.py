"""Web-layer login session and cookie issuance helper."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, List, Optional, Tuple

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Request, Response

from app.core.settings import EnterpriseSettings
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.database.repositories.user_repository import MongoUserRepository
from app.infrastructure.security.audit_logger import record_auth_event
from app.infrastructure.security.cookies import (
    clear_session_cookies,
    generate_csrf_value,
    set_access_cookie,
    set_session_cookies,
)
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.infrastructure.security.security_alerts import assess_and_notify_login
from app.modules.identity.audit_domain import AuthAuditEventType, AuthAuditOutcome
from app.modules.identity.domain import AccountStatus
from app.modules.identity.session_domain import DeviceMetadata, SessionRevocationReason
from app.modules.identity.session_service import (
    ActiveSessionView,
    SessionLifecycleService,
    SessionPolicyConfig,
    SessionRevocationService,
    digest_refresh_secret,
)
from app.shared.errors import AuthenticationError, AuthorizationError

logger = logging.getLogger(__name__)


class AuthScheme(str, Enum):
    """OAuth2/OIDC HTTP authorization scheme."""

    BEARER = "bearer"


@dataclass(frozen=True)
class IssuedLoginTokens:
    """Short-lived access JWT and session identifier created during login."""

    access_token: str
    session_id: str
    expires_in: int
    scheme: str = AuthScheme.BEARER.value


def _extract_client_ip(request: Request) -> str | None:
    forwarded = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    if forwarded:
        return forwarded
    return request.client.host if request.client else None


def issue_login_session(
    request: Request,
    response: Response,
    *,
    user: dict[str, Any],
    role: str,
    cfg: EnterpriseSettings,
    db: Any,
    amr: Tuple[str, ...] = ("pwd",),
    prior_failed_attempts: int = 0,
) -> IssuedLoginTokens:
    """Persist a device session, mint a ``sid``-bound access JWT, and set session/CSRF cookies."""
    device = DeviceMetadata.from_request(
        user_agent=request.headers.get("user-agent"),
        ip_address=_extract_client_ip(request),
    )
    user_id = str(user["_id"])
    suspicious_flag = False
    suspicious_reasons: List[str] = []
    try:
        assessment = assess_and_notify_login(
            db=db,
            user=user,
            role=role,
            device=device,
            prior_failed_attempts=prior_failed_attempts,
        )
        suspicious_flag = assessment.suspicious
        suspicious_reasons = [r.value for r in assessment.reasons]
    except Exception as exc:
        logger.warning("Suspicious login assessment failed cleanly for user %s: %s", user_id, exc)
    lifecycle = SessionLifecycleService(
        MongoSessionRepository(db),
        SessionPolicyConfig(
            hmac_key=cfg.SESSION_HMAC_KEY,
            refresh_ttl_days=cfg.REFRESH_TOKEN_EXPIRE_DAYS,
            grace_seconds=cfg.SESSION_ROTATION_GRACE_SECONDS,
        ),
    )
    bundle = lifecycle.issue_session(
        user_id=user_id,
        device=device,
        amr=amr,
    )
    expires_in = cfg.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    access_token = AccessTokenService(cfg.auth).create_access_token(
        user_id=user_id,
        email=str(user["email"]),
        role=role,
        session_id=bundle.session.session_id,
        amr=amr,
    )
    csrf_value = generate_csrf_value()
    set_session_cookies(
        response,
        cookie_settings=cfg.cookies,
        refresh_value=bundle.raw_refresh_value,
        csrf_value=csrf_value,
        refresh_max_age_seconds=cfg.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        access_value=access_token,
        access_max_age_seconds=expires_in,
    )
    is_admin = role.upper() in _ADMIN_ROLE_SET
    record_auth_event(
        db=db,
        event_type=(
            AuthAuditEventType.ADMIN_LOGIN_SUCCESS if is_admin else AuthAuditEventType.LOGIN_SUCCESS
        ),
        outcome=AuthAuditOutcome.SUCCESS,
        request=request,
        user_id=user_id,
        actor_role=role,
        session_id=bundle.session.session_id,
        device_label=device.device_label,
        ip_prefix=device.ip_prefix,
        email=str(user.get("email") or ""),
        metadata={"amr": list(amr), "suspicious": suspicious_flag},
    )
    if suspicious_flag:
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.SUSPICIOUS_LOGIN,
            outcome=AuthAuditOutcome.ALERT,
            request=request,
            user_id=user_id,
            actor_role=role,
            session_id=bundle.session.session_id,
            device_label=device.device_label,
            ip_prefix=device.ip_prefix,
            email=str(user.get("email") or ""),
            metadata={"reasons": suspicious_reasons},
        )
    return IssuedLoginTokens(
        access_token=access_token,
        session_id=bundle.session.session_id,
        expires_in=expires_in,
    )


def _utc_or_none(ts: Any) -> datetime | None:
    if not isinstance(ts, datetime):
        return None
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


_ADMIN_ROLE_SET = frozenset({"ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"})


def rotate_login_session(
    request: Request,
    response: Response,
    *,
    cfg: EnterpriseSettings,
    db: Any,
    users_col: Any,
) -> IssuedLoginTokens:
    """Rotate the cookie-backed refresh credential and issue a fresh ``sid``-bound access JWT."""
    raw_refresh = (request.cookies.get(cfg.cookies.refresh_cookie_name) or "").strip()
    if not raw_refresh:
        raise AuthenticationError("Refresh session missing")

    session_repo = MongoSessionRepository(db)
    user_repo = MongoUserRepository(db)
    lifecycle = SessionLifecycleService(
        session_repo,
        SessionPolicyConfig(
            hmac_key=cfg.SESSION_HMAC_KEY,
            refresh_ttl_days=cfg.REFRESH_TOKEN_EXPIRE_DAYS,
            grace_seconds=cfg.SESSION_ROTATION_GRACE_SECONDS,
        ),
    )
    revoker = SessionRevocationService(session_repo, user_repo)

    try:
        rotated = lifecycle.rotate_session(raw_refresh)
    except AuthenticationError as exc:
        if "reuse detected" in exc.message.lower() and db is not None:
            digest = digest_refresh_secret(raw_refresh, hmac_key=cfg.SESSION_HMAC_KEY)
            suspect = db["auth_sessions"].find_one(
                {"$or": [{"refresh_token_digest": digest}, {"previous_refresh_digest": digest}]}
            )
            record_auth_event(
                db=db,
                event_type=AuthAuditEventType.REFRESH_REUSE_DETECTED,
                outcome=AuthAuditOutcome.BLOCKED,
                request=request,
                user_id=str(suspect.get("user_id")) if suspect else None,
                session_id=str(suspect.get("session_id")) if suspect else None,
                metadata={"family_revoked": True},
            )
        raise

    try:
        user_oid = ObjectId(rotated.session.user_id)
    except InvalidId as exc:
        raise AuthenticationError("Invalid session subject") from exc

    user = users_col.find_one({"_id": user_oid})
    if not user:
        revoker.revoke_single_session(
            session_id=rotated.session.session_id,
            reason=SessionRevocationReason.ACCOUNT_DISABLED,
        )
        raise AuthenticationError("User account not found")

    status_value = str(user.get("status") or "")
    if status_value in {AccountStatus.SUSPENDED.value, AccountStatus.DISABLED.value}:
        target_status = (
            AccountStatus.DISABLED
            if status_value == AccountStatus.DISABLED.value
            else AccountStatus.SUSPENDED
        )
        revoker.revoke_on_account_lock(
            user_id=rotated.session.user_id,
            target_status=target_status,
        )
        raise AuthorizationError(f"Your account has been {status_value.lower()}.")

    tokens_valid_after = _utc_or_none(user.get("tokens_valid_after"))
    if tokens_valid_after is not None and rotated.session.created_at < tokens_valid_after:
        revoker.revoke_single_session(
            session_id=rotated.session.session_id,
            user_id=rotated.session.user_id,
            reason=SessionRevocationReason.CREDENTIAL_CHANGE,
        )
        raise AuthenticationError("Session has been invalidated")

    raw_role = str(user.get("role") or "CLIENT")
    effective_role = "ADMIN" if raw_role.upper() in _ADMIN_ROLE_SET else raw_role
    expires_in = cfg.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    access_token = AccessTokenService(cfg.auth).create_access_token(
        user_id=rotated.session.user_id,
        email=str(user["email"]),
        role=effective_role,
        session_id=rotated.session.session_id,
        amr=rotated.session.amr,
    )

    if rotated.new_refresh_value is not None:
        set_session_cookies(
            response,
            cookie_settings=cfg.cookies,
            refresh_value=rotated.new_refresh_value,
            csrf_value=generate_csrf_value(),
            refresh_max_age_seconds=cfg.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
            access_value=access_token,
            access_max_age_seconds=expires_in,
        )
    else:
        set_access_cookie(
            response,
            cookie_settings=cfg.cookies,
            access_value=access_token,
            access_max_age_seconds=expires_in,
        )

    if not rotated.grace_replay:
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.SESSION_REFRESHED,
            outcome=AuthAuditOutcome.SUCCESS,
            request=request,
            user_id=rotated.session.user_id,
            actor_role=effective_role,
            session_id=rotated.session.session_id,
            device_label=rotated.session.device.device_label,
            ip_prefix=rotated.session.device.ip_prefix,
            email=str(user.get("email") or ""),
            metadata={"generation": rotated.session.rotation_generation},
        )

    return IssuedLoginTokens(
        access_token=access_token,
        session_id=rotated.session.session_id,
        expires_in=expires_in,
    )


def revoke_current_session(
    request: Request,
    response: Response,
    *,
    authorization: Optional[str],
    cfg: EnterpriseSettings,
    db: Any,
) -> bool:
    """Revoke the caller's current session (via JWT ``sid`` or refresh cookie) and clear cookies."""
    session_repo = MongoSessionRepository(db)
    user_repo = MongoUserRepository(db)
    revoker = SessionRevocationService(session_repo, user_repo)

    revoked = False
    revoked_user_id: Optional[str] = None
    revoked_session_id: Optional[str] = None
    revoked_role: str = ""
    raw_access: Optional[str] = None
    if authorization and authorization.startswith("Bearer "):
        candidate = authorization.split(" ", 1)[1].strip()
        if candidate:
            raw_access = candidate
    if raw_access is None:
        cookie_access = (request.cookies.get(cfg.cookies.access_cookie_name) or "").strip()
        if cookie_access:
            raw_access = cookie_access

    if raw_access:
        try:
            decoded = AccessTokenService(cfg.auth).verify_token(
                raw_access,
                expected_use=TokenUse.ACCESS,
            )
            if decoded.session_id:
                revoked = revoker.revoke_single_session(
                    session_id=decoded.session_id,
                    user_id=decoded.subject,
                    reason=SessionRevocationReason.LOGOUT,
                )
                if revoked:
                    revoked_user_id = decoded.subject
                    revoked_session_id = decoded.session_id
                    revoked_role = decoded.role
        except AuthenticationError:
            revoked = False

    if not revoked:
        raw_refresh = (request.cookies.get(cfg.cookies.refresh_cookie_name) or "").strip()
        if len(raw_refresh) >= 32:
            digest = digest_refresh_secret(raw_refresh, hmac_key=cfg.SESSION_HMAC_KEY)
            session = session_repo.get_by_refresh_digest(digest)
            if session is not None:
                revoked = revoker.revoke_single_session(
                    session_id=session.session_id,
                    user_id=session.user_id,
                    reason=SessionRevocationReason.LOGOUT,
                )
                if revoked:
                    revoked_user_id = session.user_id
                    revoked_session_id = session.session_id

    clear_session_cookies(response, cookie_settings=cfg.cookies)
    if revoked and revoked_user_id:
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.LOGOUT,
            outcome=AuthAuditOutcome.SUCCESS,
            request=request,
            user_id=revoked_user_id,
            actor_role=revoked_role,
            session_id=revoked_session_id,
        )
    return revoked


def revoke_all_user_sessions(
    response: Response,
    *,
    user_id: str,
    current_session_id: Optional[str],
    keep_current: bool,
    cfg: EnterpriseSettings,
    db: Any,
) -> int:
    """Revoke all sessions (or all other sessions) for an authenticated user."""
    session_repo = MongoSessionRepository(db)
    user_repo = MongoUserRepository(db)
    revoker = SessionRevocationService(session_repo, user_repo)

    if keep_current and current_session_id:
        revoked_others = revoker.revoke_other_sessions(
            user_id=user_id,
            current_session_id=current_session_id,
        )
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.LOGOUT_ALL,
            outcome=AuthAuditOutcome.SUCCESS,
            user_id=user_id,
            session_id=current_session_id,
            metadata={"keep_current": True, "revoked_count": revoked_others},
        )
        return revoked_others

    count = revoker.revoke_all_sessions(
        user_id=user_id,
        reason=SessionRevocationReason.LOGOUT_ALL,
        except_session_id=None,
    )
    clear_session_cookies(response, cookie_settings=cfg.cookies)
    record_auth_event(
        db=db,
        event_type=AuthAuditEventType.LOGOUT_ALL,
        outcome=AuthAuditOutcome.SUCCESS,
        user_id=user_id,
        session_id=current_session_id,
        metadata={"keep_current": False, "revoked_count": count},
    )
    return count


def revoke_user_sessions_on_credential_update(
    *,
    user_id: str,
    reason: SessionRevocationReason,
    cfg: EnterpriseSettings,
    db: Any,
    response: Optional[Response] = None,
    keep_session_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> int:
    """Revoke active user sessions and advance the watermark on password reset/change."""
    revoker = SessionRevocationService(MongoSessionRepository(db), MongoUserRepository(db))
    revoked_count = revoker.revoke_on_credential_change(
        user_id=user_id,
        reason=reason,
        keep_session_id=keep_session_id,
        now=now,
    )
    if keep_session_id is None and response is not None:
        clear_session_cookies(response, cookie_settings=cfg.cookies)
    return revoked_count


def list_user_sessions(
    *,
    user_id: str,
    current_session_id: Optional[str],
    db: Any,
) -> List[ActiveSessionView]:
    """List active non-expired sessions owned by ``user_id`` with privacy-safe device fields."""
    revoker = SessionRevocationService(MongoSessionRepository(db), MongoUserRepository(db))
    return revoker.list_active_sessions(
        user_id=user_id,
        current_session_id=current_session_id,
    )


def revoke_target_session(
    response: Response,
    *,
    user_id: str,
    target_session_id: str,
    current_session_id: Optional[str],
    cfg: EnterpriseSettings,
    db: Any,
) -> bool:
    """Revoke one active session owned by ``user_id``; clears browser cookies if current."""
    revoker = SessionRevocationService(MongoSessionRepository(db), MongoUserRepository(db))
    revoked = revoker.revoke_single_session(
        session_id=target_session_id,
        user_id=user_id,
        reason=SessionRevocationReason.REMOTE_REVOKE,
    )
    if revoked and current_session_id and target_session_id == current_session_id:
        clear_session_cookies(response, cookie_settings=cfg.cookies)
    if revoked:
        record_auth_event(
            db=db,
            event_type=AuthAuditEventType.SESSION_REVOKED,
            outcome=AuthAuditOutcome.SUCCESS,
            user_id=user_id,
            session_id=target_session_id,
        )
    return revoked
