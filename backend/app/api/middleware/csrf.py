"""Origin/Referer validation and double-submit CSRF protection middleware."""

from __future__ import annotations

import hmac
import uuid
from urllib.parse import urlsplit

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import settings as default_settings
from app.core.settings import EnterpriseSettings

SAFE_HTTP_METHODS: frozenset[str] = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
CSRF_HEADER_NAME: str = "X-CSRF-Token"
CSRF_ERROR_CODE: str = "csrf_validation_failed"
PRE_AUTH_DOUBLE_SUBMIT_EXEMPT_PATHS: frozenset[str] = frozenset(
    {
        "/auth/login",
        "/api/v1/auth/login",
        "/auth/admin/login",
        "/api/v1/auth/admin/login",
        "/auth/register",
        "/api/v1/auth/register",
        "/auth/verify-otp",
        "/api/v1/auth/verify-otp",
        "/auth/resend-otp",
        "/api/v1/auth/resend-otp",
        "/auth/send-magic-link",
        "/api/v1/auth/send-magic-link",
        "/auth/verify-magic-link",
        "/api/v1/auth/verify-magic-link",
        "/auth/forgot-password",
        "/api/v1/auth/forgot-password",
        "/auth/reset-password",
        "/api/v1/auth/reset-password",
        "/auth/admin/accept-invite",
        "/api/v1/auth/admin/accept-invite",
        "/auth/oauth/exchange",
        "/api/v1/auth/oauth/exchange",
        "/auth/mfa/verify",
        "/api/v1/auth/mfa/verify",
        "/auth/passkeys/login/options",
        "/api/v1/auth/passkeys/login/options",
        "/auth/passkeys/login/verify",
        "/api/v1/auth/passkeys/login/verify",
    }
)


def _normalize_origin(raw: str | None) -> str | None:
    """Normalize an Origin or Referer URL into lowercase ``scheme://host[:port]``."""
    value = (raw or "").strip()
    if not value or value.lower() == "null":
        return None
    try:
        parsed = urlsplit(value)
        scheme = parsed.scheme.lower()
        if scheme not in {"http", "https"} or not parsed.netloc:
            return None
        host = (parsed.hostname or "").lower()
        if not host:
            return None
        port = parsed.port
    except ValueError:
        return None
    rendered_host = f"[{host}]" if ":" in host else host
    if port is None or (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
        return f"{scheme}://{rendered_host}"
    return f"{scheme}://{rendered_host}:{port}"


def _allowed_origins(request: Request, cfg: EnterpriseSettings) -> set[str]:
    allowed: set[str] = set()
    for entry in cfg.ALLOWED_ORIGINS:
        normalized = _normalize_origin(entry)
        if normalized:
            allowed.add(normalized)
    req_origin = _normalize_origin(f"{request.url.scheme}://{request.url.netloc}")
    if req_origin:
        allowed.add(req_origin)
    return allowed


def _csrf_error(request: Request, detail: str) -> JSONResponse:
    trace_id = getattr(request.state, "correlation_id", None) or str(uuid.uuid4())
    return JSONResponse(
        status_code=403,
        content={
            "type": f"https://iws.lk/errors/{CSRF_ERROR_CODE}",
            "title": "Csrf Validation Failed",
            "status": 403,
            "code": CSRF_ERROR_CODE,
            "detail": detail,
            "trace_id": trace_id,
        },
        media_type="application/problem+json",
    )


class CsrfProtectionMiddleware(BaseHTTPMiddleware):
    """Enforce Origin/Referer trust and double-submit CSRF checks on cookie-backed mutations."""

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method.upper() in SAFE_HTTP_METHODS:
            return await call_next(request)

        cfg: EnterpriseSettings = getattr(request.app.state, "settings", None) or default_settings
        allowed = _allowed_origins(request, cfg)

        raw_origin = request.headers.get("origin")
        if raw_origin is not None:
            normalized_origin = _normalize_origin(raw_origin)
            if normalized_origin is None or normalized_origin not in allowed:
                return _csrf_error(request, "Untrusted or invalid request Origin.")
        else:
            raw_referer = request.headers.get("referer")
            if raw_referer is not None:
                normalized_referer = _normalize_origin(raw_referer)
                if normalized_referer is None or normalized_referer not in allowed:
                    return _csrf_error(request, "Untrusted or invalid request Referer.")

        cookie_cfg = cfg.cookies
        has_cookie_credentials = any(
            name in request.cookies
            for name in (
                cookie_cfg.access_cookie_name,
                cookie_cfg.refresh_cookie_name,
                cookie_cfg.csrf_cookie_name,
            )
        )
        if has_cookie_credentials and request.url.path.rstrip("/") not in PRE_AUTH_DOUBLE_SUBMIT_EXEMPT_PATHS:
            csrf_cookie = request.cookies.get(cookie_cfg.csrf_cookie_name, "")
            csrf_header = request.headers.get(CSRF_HEADER_NAME, "")
            if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
                return _csrf_error(request, "Missing or invalid CSRF protection header.")

        return await call_next(request)
