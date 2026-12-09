"""Unit tests for Task 021 cookie security settings and Set-Cookie attribute enforcement."""

import pytest
from app.core.settings import build_settings
from app.infrastructure.security.cookies import (
    clear_session_cookies,
    generate_csrf_value,
    set_session_cookies,
)
from fastapi import Response

_PROD_KEY = "k" * 64
_PROD_PEPPER = "p" * 64


def test_cookie_settings_validation_in_production_and_samesite_none():
    cfg_prod = build_settings(
        {
            "APP_ENV": "production",
            "SECRET_KEY": _PROD_KEY,
            "OTP_PEPPER": _PROD_PEPPER,
            "ALLOWED_ORIGINS": "https://app.iws.lk",
        }
    )
    assert cfg_prod.cookies.secure is True
    assert cfg_prod.cookies.samesite == "lax"

    with pytest.raises(ValueError, match="COOKIE_SECURE must be enabled in staging and production"):
        build_settings(
            {
                "APP_ENV": "production",
                "SECRET_KEY": _PROD_KEY,
                "OTP_PEPPER": _PROD_PEPPER,
                "ALLOWED_ORIGINS": "https://app.iws.lk",
                "COOKIE_SECURE": "false",
            }
        )

    with pytest.raises(ValueError, match="COOKIE_SAMESITE is none"):
        build_settings(
            {
                "APP_ENV": "testing",
                "SECRET_KEY": _PROD_KEY,
                "COOKIE_SAMESITE": "none",
                "COOKIE_SECURE": "false",
            }
        )

    with pytest.raises(ValueError, match="COOKIE_SAMESITE must be"):
        build_settings(
            {
                "APP_ENV": "testing",
                "SECRET_KEY": _PROD_KEY,
                "COOKIE_SAMESITE": "invalid",
            }
        )


def test_set_and_clear_session_cookies_emit_expected_flags():
    cfg = build_settings(
        {
            "APP_ENV": "production",
            "SECRET_KEY": _PROD_KEY,
            "OTP_PEPPER": _PROD_PEPPER,
            "ALLOWED_ORIGINS": "https://app.iws.lk",
        }
    )
    res = Response()
    csrf_val = generate_csrf_value()
    assert len(csrf_val) >= 32

    set_session_cookies(
        res,
        cookie_settings=cfg.cookies,
        refresh_value="opaque-refresh-value-example",
        csrf_value=csrf_val,
        refresh_max_age_seconds=1209600,
        access_value="jwt-access-example",
        access_max_age_seconds=900,
    )
    set_cookies = res.headers.getlist("set-cookie")
    assert len(set_cookies) == 3

    refresh_hdr = next(h for h in set_cookies if h.startswith("iws_refresh="))
    access_hdr = next(h for h in set_cookies if h.startswith("iws_access="))
    csrf_hdr = next(h for h in set_cookies if h.startswith("iws_csrf="))

    assert "HttpOnly" in refresh_hdr and "Secure" in refresh_hdr and "SameSite=lax" in refresh_hdr
    assert "HttpOnly" in access_hdr and "Secure" in access_hdr
    assert "HttpOnly" not in csrf_hdr and "Secure" in csrf_hdr and "SameSite=lax" in csrf_hdr

    res_clear = Response()
    clear_session_cookies(res_clear, cookie_settings=cfg.cookies)
    cleared = res_clear.headers.getlist("set-cookie")
    assert len(cleared) == 3
    assert all("Max-Age=0" in h for h in cleared)
