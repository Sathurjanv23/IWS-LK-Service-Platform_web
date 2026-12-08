"""Unit tests for environment-aware enterprise configuration and production safeguards."""

import pytest
from app.core.settings import Environment, build_settings


_VALID_PROD_KEY = "a" * 64
_VALID_PROD_PEPPER = "b" * 64


def test_production_rejects_test_secret_and_localhost_cors():
    with pytest.raises(ValueError, match="Test SECRET_KEY"):
        build_settings({
            "APP_ENV": "production",
            "SECRET_KEY": "test-secret-key-that-is-longer-than-32-characters",
            "OTP_PEPPER": _VALID_PROD_PEPPER,
            "ALLOWED_ORIGINS": "https://app.iws.lk",
        })

    with pytest.raises(ValueError, match="Localhost CORS"):
        build_settings({
            "APP_ENV": "production",
            "SECRET_KEY": _VALID_PROD_KEY,
            "OTP_PEPPER": _VALID_PROD_PEPPER,
            "ALLOWED_ORIGINS": "http://localhost:5173",
        })

    with pytest.raises(ValueError, match="OTP_PEPPER must be set separately"):
        build_settings({
            "APP_ENV": "production",
            "SECRET_KEY": _VALID_PROD_KEY,
            "ALLOWED_ORIGINS": "https://app.iws.lk",
        })


def test_production_valid_config_and_redacted_summary():
    cfg = build_settings({
        "APP_ENV": "production",
        "SECRET_KEY": _VALID_PROD_KEY,
        "OTP_PEPPER": _VALID_PROD_PEPPER,
        "ALLOWED_ORIGINS": "https://app.iws.lk",
        "GOOGLE_CLIENT_SECRET": "super-secret-value",
    })
    assert cfg.APP_ENV == Environment.PRODUCTION
    assert cfg.logging.json_format is True
    summary = cfg.redacted_summary()
    assert summary["secret_key"] == "***REDACTED***"
    assert summary["otp_pepper"] == "***REDACTED***"
    assert "super-secret-value" not in str(summary)
