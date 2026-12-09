"""Web-layer login session and cookie issuance helper."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Tuple

from fastapi import Request, Response

from app.core.settings import EnterpriseSettings
from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.infrastructure.security.cookies import generate_csrf_value, set_session_cookies
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.identity.session_domain import DeviceMetadata
from app.modules.identity.session_service import SessionLifecycleService, SessionPolicyConfig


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
) -> IssuedLoginTokens:
    """Persist a device session, mint a ``sid``-bound access JWT, and set session/CSRF cookies."""
    device = DeviceMetadata.from_request(
        user_agent=request.headers.get("user-agent"),
        ip_address=_extract_client_ip(request),
    )
    lifecycle = SessionLifecycleService(
        MongoSessionRepository(db),
        SessionPolicyConfig(
            hmac_key=cfg.SESSION_HMAC_KEY,
            refresh_ttl_days=cfg.REFRESH_TOKEN_EXPIRE_DAYS,
            grace_seconds=cfg.SESSION_ROTATION_GRACE_SECONDS,
        ),
    )
    user_id = str(user["_id"])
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
    return IssuedLoginTokens(
        access_token=access_token,
        session_id=bundle.session.session_id,
        expires_in=expires_in,
    )
