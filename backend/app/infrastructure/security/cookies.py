"""HTTP cookie helpers enforcing HttpOnly, Secure, SameSite, and CSRF double-submit cookies."""

import secrets
from typing import Optional

from fastapi import Response

from app.core.settings import CookieSettings


def generate_csrf_value() -> str:
    """Generate a high-entropy CSPRNG value for double-submit CSRF verification."""
    return secrets.token_urlsafe(32)


def set_session_cookies(
    response: Response,
    *,
    cookie_settings: CookieSettings,
    refresh_value: str,
    csrf_value: str,
    refresh_max_age_seconds: int,
    access_value: Optional[str] = None,
    access_max_age_seconds: Optional[int] = None,
) -> None:
    """Attach HttpOnly session cookies plus JS-readable CSRF double-submit cookie."""
    response.set_cookie(
        key=cookie_settings.refresh_cookie_name,
        value=refresh_value,
        max_age=refresh_max_age_seconds,
        path=cookie_settings.refresh_path,
        domain=cookie_settings.domain,
        secure=cookie_settings.secure,
        httponly=True,
        samesite=cookie_settings.samesite,
    )
    if access_value is not None and access_max_age_seconds is not None:
        response.set_cookie(
            key=cookie_settings.access_cookie_name,
            value=access_value,
            max_age=access_max_age_seconds,
            path="/",
            domain=cookie_settings.domain,
            secure=cookie_settings.secure,
            httponly=True,
            samesite=cookie_settings.samesite,
        )
    response.set_cookie(
        key=cookie_settings.csrf_cookie_name,
        value=csrf_value,
        max_age=refresh_max_age_seconds,
        path="/",
        domain=cookie_settings.domain,
        secure=cookie_settings.secure,
        httponly=False,
        samesite=cookie_settings.samesite,
    )


def set_access_cookie(
    response: Response,
    *,
    cookie_settings: CookieSettings,
    access_value: str,
    access_max_age_seconds: int,
) -> None:
    """Attach or update only the HttpOnly access cookie (e.g. grace-window refresh)."""
    response.set_cookie(
        key=cookie_settings.access_cookie_name,
        value=access_value,
        max_age=access_max_age_seconds,
        path="/",
        domain=cookie_settings.domain,
        secure=cookie_settings.secure,
        httponly=True,
        samesite=cookie_settings.samesite,
    )


def clear_session_cookies(
    response: Response,
    *,
    cookie_settings: CookieSettings,
) -> None:
    """Expire authentication and CSRF cookies across configured paths."""
    response.delete_cookie(
        key=cookie_settings.refresh_cookie_name,
        path=cookie_settings.refresh_path,
        domain=cookie_settings.domain,
        secure=cookie_settings.secure,
        httponly=True,
        samesite=cookie_settings.samesite,
    )
    response.delete_cookie(
        key=cookie_settings.access_cookie_name,
        path="/",
        domain=cookie_settings.domain,
        secure=cookie_settings.secure,
        httponly=True,
        samesite=cookie_settings.samesite,
    )
    response.delete_cookie(
        key=cookie_settings.csrf_cookie_name,
        path="/",
        domain=cookie_settings.domain,
        secure=cookie_settings.secure,
        httponly=False,
        samesite=cookie_settings.samesite,
    )
