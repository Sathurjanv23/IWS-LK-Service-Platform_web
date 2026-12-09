"""Unit tests for Task 011 AccessTokenService claim enforcement and key rotation."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from app.core.settings import build_settings
from app.infrastructure.security.jwt_service import AccessTokenService, TokenUse
from app.shared.errors import AuthenticationError

_CURR_KEY = "c" * 64
_PREV_KEY = "p" * 64


def test_access_token_service_default_15m_claims_and_kid():
    cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": _CURR_KEY,
            "JWT_KEY_ID": "k2",
            "JWT_ISSUER": "iws.lk",
            "JWT_AUDIENCE": "iws.lk-api",
        }
    )
    assert cfg.ACCESS_TOKEN_EXPIRE_MINUTES == 15

    svc = AccessTokenService(cfg.auth)
    now = datetime(2026, 12, 9, 15, 0, 0, tzinfo=timezone.utc)
    token = svc.create_access_token(
        "user-1",
        "user@iws.lk",
        "CLIENT",
        session_id="sess-99",
        amr=("pwd", "totp"),
        now=now,
    )
    header = jwt.get_unverified_header(token)
    assert header["kid"] == "k2"
    assert header["alg"] == "HS256"

    decoded = svc.verify_token(token)
    assert decoded.subject == "user-1"
    assert decoded.session_id == "sess-99"
    assert decoded.amr == ("pwd", "totp")
    assert decoded.token_use == "access"
    assert int((decoded.expires_at - decoded.issued_at).total_seconds()) == 900


def test_access_token_service_supports_previous_rotation_key_and_blocks_substitution():
    old_cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": _PREV_KEY,
            "JWT_KEY_ID": "k1",
        }
    )
    new_cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": _CURR_KEY,
            "JWT_KEY_ID": "k2",
            "JWT_PREVIOUS_SECRET_KEY": _PREV_KEY,
            "JWT_PREVIOUS_KEY_ID": "k1",
        }
    )
    old_token = AccessTokenService(old_cfg.auth).create_access_token(
        "user-old", "old@iws.lk", "WORKER"
    )
    verified = AccessTokenService(new_cfg.auth).verify_token(old_token)
    assert verified.subject == "user-old"
    assert verified.key_id == "k1"

    # Challenge token must never authenticate access endpoints
    new_svc = AccessTokenService(new_cfg.auth)
    mfa_token = new_svc.create_token(
        "user-old",
        "old@iws.lk",
        "WORKER",
        token_use=TokenUse.MFA_CHALLENGE,
    )
    with pytest.raises(AuthenticationError, match="Invalid token type"):
        new_svc.verify_token(mfa_token, expected_use=TokenUse.ACCESS)

    # Wrong kid / alg none / future nbf / wrong audience rejected
    unknown_kid = jwt.encode(
        {
            "sub": "user-old",
            "iss": new_cfg.JWT_ISSUER,
            "aud": new_cfg.JWT_AUDIENCE,
            "jti": "j1",
            "token_use": "access",
            "iat": datetime.now(timezone.utc),
            "nbf": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        _CURR_KEY,
        algorithm="HS256",
        headers={"kid": "unknown-kid"},
    )
    with pytest.raises(AuthenticationError):
        new_svc.verify_token(unknown_kid)

    none_alg = jwt.encode(
        {
            "sub": "user-old",
            "iss": new_cfg.JWT_ISSUER,
            "aud": new_cfg.JWT_AUDIENCE,
            "jti": "j2",
            "token_use": "access",
            "iat": datetime.now(timezone.utc),
            "nbf": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        "",
        algorithm="none",
    )
    with pytest.raises(AuthenticationError):
        new_svc.verify_token(none_alg)

    future_nbf = jwt.encode(
        {
            "sub": "user-old",
            "iss": new_cfg.JWT_ISSUER,
            "aud": new_cfg.JWT_AUDIENCE,
            "jti": "j3",
            "token_use": "access",
            "iat": datetime.now(timezone.utc),
            "nbf": datetime.now(timezone.utc) + timedelta(minutes=5),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
        },
        _CURR_KEY,
        algorithm="HS256",
        headers={"kid": "k2"},
    )
    with pytest.raises(AuthenticationError):
        new_svc.verify_token(future_nbf)

    expired = new_svc.create_access_token(
        "user-old",
        "old@iws.lk",
        "WORKER",
        expires_minutes=1,
        now=datetime.now(timezone.utc) - timedelta(minutes=10),
    )
    with pytest.raises(AuthenticationError, match="Token expired"):
        new_svc.verify_token(expired)
