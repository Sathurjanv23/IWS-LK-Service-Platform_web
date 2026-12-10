"""Unit and security tests for Task 033 OIDC PKCE, state/nonce binding, and OAuth merge policy."""

from datetime import datetime, timedelta, timezone

import jwt
import mongomock
import pytest
from app.core.settings import build_settings
from app.infrastructure.database.repositories import MongoAuthTokenRepository
from app.infrastructure.security.google_oidc import GoogleOidcService
from app.modules.identity.oauth_domain import (
    OAuthActionKind,
    VerifiedOidcProfile,
    evaluate_oauth_login_policy,
    generate_pkce_pair,
)
from app.shared.errors import AuthenticationError, AuthorizationError, ConflictError
from cryptography.hazmat.primitives.asymmetric import rsa


def _rsa_pair():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def _make_service():
    priv, pub = _rsa_pair()
    cfg = build_settings(
        {
            "APP_ENV": "testing",
            "SECRET_KEY": "k" * 64,
            "OTP_PEPPER": "p" * 32,
            "GOOGLE_CLIENT_ID": "test-google-client.apps.googleusercontent.com",
            "GOOGLE_CLIENT_SECRET": "test-client-secret-placeholder",
            "GOOGLE_REDIRECT_URI": "http://127.0.0.1:8000/auth/google/callback",
        }
    )
    db = mongomock.MongoClient().db
    repo = MongoAuthTokenRepository(db)
    svc = GoogleOidcService(
        cfg=cfg,
        token_repo=repo,
        jwk_resolver=lambda _token: pub,
    )
    return svc, cfg, db, priv


def test_pkce_and_oidc_transaction_single_use_and_csrf_binding():
    verifier, challenge = generate_pkce_pair()
    assert len(verifier) >= 43
    assert "=" not in challenge

    svc, _, db, _ = _make_service()
    tx = svc.start_transaction(flow_mode="login")
    assert "state=" in tx.authorize_url
    assert "nonce=" in tx.authorize_url
    assert "code_challenge_method=S256" in tx.authorize_url
    assert tx.state not in str(db["auth_tokens"].find_one({"purpose": "oauth_tx"}))

    # Mismatched browser cookie binding rejected
    with pytest.raises(AuthenticationError, match="browser session"):
        svc.verify_and_consume_transaction(
            state=tx.state,
            cookie_binding="wrong-cookie-binding",
        )

    # Matching binding succeeds once, then single-use replay fails
    consumed = svc.verify_and_consume_transaction(
        state=tx.state,
        cookie_binding=tx.cookie_binding,
    )
    assert consumed.pkce_verifier
    assert consumed.expected_nonce
    with pytest.raises(AuthenticationError):
        svc.verify_and_consume_transaction(
            state=tx.state,
            cookie_binding=tx.cookie_binding,
        )


def test_oidc_id_assertion_verification_enforces_rs256_nonce_aud_iss_and_verified_email():
    svc, cfg, _, priv = _make_service()
    now = datetime.now(timezone.utc)
    tx = svc.start_transaction()
    consumed = svc.verify_and_consume_transaction(
        state=tx.state,
        cookie_binding=tx.cookie_binding,
    )

    valid_claims = {
        "iss": "https://accounts.google.com",
        "aud": cfg.GOOGLE_CLIENT_ID,
        "sub": "google-sub-12345",
        "email": "Verified.User@IWS.LK",
        "email_verified": True,
        "given_name": "Nimali",
        "family_name": "Perera",
        "picture": "https://lh3.googleusercontent.com/avatar.png",
        "nonce": consumed.expected_nonce,
        "iat": now,
        "exp": now + timedelta(minutes=10),
    }
    assertion = jwt.encode(valid_claims, priv, algorithm="RS256", headers={"kid": "g-test-1"})
    profile = svc.verify_id_assertion(
        id_assertion=assertion,
        expected_nonce=consumed.expected_nonce,
    )
    assert profile.provider_subject == "google-sub-12345"
    assert profile.email == "verified.user@iws.lk"
    assert profile.email_verified is True

    # Nonce mismatch rejected
    with pytest.raises(AuthenticationError, match="nonce"):
        svc.verify_id_assertion(id_assertion=assertion, expected_nonce="wrong-nonce")

    # Unverified email rejected
    unverified = jwt.encode(
        {**valid_claims, "email_verified": False},
        priv,
        algorithm="RS256",
    )
    with pytest.raises(AuthenticationError, match="not verified"):
        svc.verify_id_assertion(id_assertion=unverified, expected_nonce=consumed.expected_nonce)

    # Wrong audience rejected
    wrong_aud = jwt.encode({**valid_claims, "aud": "other-app"}, priv, algorithm="RS256")
    with pytest.raises(AuthenticationError):
        svc.verify_id_assertion(id_assertion=wrong_aud, expected_nonce=consumed.expected_nonce)


def test_oauth_merge_policy_blocks_privileged_takeover_and_unlinked_password_accounts():
    profile = VerifiedOidcProfile(
        provider="google",
        provider_subject="sub-999",
        email="target@iws.lk",
        email_verified=True,
    )

    # Privileged account matched by email -> HARD BLOCK
    with pytest.raises(AuthorizationError):
        evaluate_oauth_login_policy(
            profile=profile,
            user_by_subject=None,
            user_by_email={"_id": "a1", "role": "ADMIN", "status": "Active"},
        )

    # Existing password user without explicit link -> Conflict requiring explicit link
    with pytest.raises(ConflictError):
        evaluate_oauth_login_policy(
            profile=profile,
            user_by_subject=None,
            user_by_email={
                "_id": "u1",
                "role": "CLIENT",
                "status": "Active",
                "password": "$argon2id$hashed",
            },
        )

    # Explicitly linked subject logs in existing user
    kind, user = evaluate_oauth_login_policy(
        profile=profile,
        user_by_subject={
            "_id": "u1",
            "role": "CLIENT",
            "status": "Active",
            "external_identities": [{"provider": "google", "provider_subject": "sub-999"}],
        },
        user_by_email=None,
    )
    assert kind == OAuthActionKind.LOGIN_EXISTING
    assert user["_id"] == "u1"

    # Brand new verified Google identity creates new user cleanly
    new_kind, new_user = evaluate_oauth_login_policy(
        profile=profile,
        user_by_subject=None,
        user_by_email=None,
    )
    assert new_kind == OAuthActionKind.CREATE_NEW_USER
    assert new_user is None
