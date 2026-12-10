"""Google OIDC authorization transaction management and cryptographic assertion verification."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional
from urllib.parse import urlencode

import jwt
from jwt import PyJWKClient

from app.core.settings import EnterpriseSettings
from app.modules.identity.oauth_domain import VerifiedOidcProfile, generate_pkce_pair
from app.modules.identity.token_domain import (
    AuthTokenPurpose,
    AuthTokenRepository,
    digest_purpose_secret,
)
from app.modules.identity.token_service import AuthTokenService
from app.shared.errors import AuthenticationError

GOOGLE_AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_EXCHANGE_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
OAUTH_TX_COOKIE_NAME = "iws_oauth_tx"


@dataclass(frozen=True)
class OAuthTransactionStart:
    """Output of initializing an OIDC authorization transaction."""

    authorize_url: str
    state: str
    cookie_binding: str
    max_age_seconds: int = 600


@dataclass(frozen=True)
class ConsumedOAuthTransaction:
    """Validated single-use OIDC transaction parameters retrieved on callback."""

    pkce_verifier: str
    expected_nonce: str
    flow_mode: str
    owner_user_id: Optional[str]


def compute_oauth_cookie_binding(*, state: str, pepper: str) -> str:
    """Bind the callback browser session to the authorization request state."""
    return hmac.new(
        pepper.encode("utf-8"),
        f"oauth_tx:{state}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


class GoogleOidcService:
    """Handles PKCE/state/nonce OAuth flows and RS256 OIDC assertion verification."""

    def __init__(
        self,
        *,
        cfg: EnterpriseSettings,
        token_repo: AuthTokenRepository,
        jwk_resolver: Optional[Callable[[str], Any]] = None,
    ) -> None:
        self._cfg = cfg
        self._tokens = AuthTokenService(token_repo, pepper=cfg.OTP_PEPPER)
        self._token_repo = token_repo
        self._jwk_resolver = jwk_resolver

    def start_transaction(
        self,
        *,
        flow_mode: str = "login",
        owner_user_id: Optional[str] = None,
    ) -> OAuthTransactionStart:
        """Persist single-use state/nonce/PKCE verifier in ``auth_tokens`` and build URL."""
        if not self._cfg.GOOGLE_CLIENT_ID:
            raise AuthenticationError("Google OAuth is not configured on the server")

        pkce_verifier, pkce_challenge = generate_pkce_pair()
        nonce = secrets.token_urlsafe(32)
        nonce_digest = hashlib.sha256(nonce.encode("ascii")).hexdigest()

        issued = self._tokens.issue_secret_token(
            purpose=AuthTokenPurpose.OAUTH_TX,
            destination=owner_user_id or f"anon:{flow_mode}:{nonce_digest[:12]}",
            user_id=owner_user_id,
            ttl_minutes=10,
            metadata={
                "pkce_verifier": pkce_verifier,
                "nonce": nonce,
                "flow_mode": flow_mode,
                "owner_user_id": owner_user_id,
            },
        )
        state = issued.plaintext_value
        cookie_binding = compute_oauth_cookie_binding(state=state, pepper=self._cfg.OTP_PEPPER)

        params = {
            "client_id": self._cfg.GOOGLE_CLIENT_ID,
            "redirect_uri": self._cfg.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "access_type": "online",
            "prompt": "select_account",
            "state": state,
            "nonce": nonce,
            "code_challenge": pkce_challenge,
            "code_challenge_method": "S256",
        }
        return OAuthTransactionStart(
            authorize_url=f"{GOOGLE_AUTHORIZE_URL}?{urlencode(params)}",
            state=state,
            cookie_binding=cookie_binding,
            max_age_seconds=600,
        )

    def verify_and_consume_transaction(
        self,
        *,
        state: Optional[str],
        cookie_binding: Optional[str],
        require_cookie: bool = True,
    ) -> ConsumedOAuthTransaction:
        """Verify CSRF browser binding and consume state atomically (single-use)."""
        cleaned_state = (state or "").strip()
        if len(cleaned_state) < 24:
            raise AuthenticationError("Missing or malformed OAuth state")

        expected_binding = compute_oauth_cookie_binding(
            state=cleaned_state,
            pepper=self._cfg.OTP_PEPPER,
        )
        cleaned_cookie = (cookie_binding or "").strip()
        if require_cookie and (
            not cleaned_cookie or not hmac.compare_digest(cleaned_cookie, expected_binding)
        ):
            raise AuthenticationError("OAuth state does not match active browser session")

        consumed = self._tokens.consume_secret_token(
            purpose=AuthTokenPurpose.OAUTH_TX,
            raw_value=cleaned_state,
        )
        meta: Dict[str, Any] = consumed.metadata or {}
        pkce_verifier = str(meta.get("pkce_verifier") or "")
        expected_nonce = str(meta.get("nonce") or "")
        flow_mode = str(meta.get("flow_mode") or "login")
        if not pkce_verifier or not expected_nonce:
            raise AuthenticationError("Corrupted OAuth transaction metadata")

        return ConsumedOAuthTransaction(
            pkce_verifier=pkce_verifier,
            expected_nonce=expected_nonce,
            flow_mode=flow_mode,
            owner_user_id=meta.get("owner_user_id"),
        )

    def verify_id_assertion(
        self,
        *,
        id_assertion: str,
        expected_nonce: str,
    ) -> VerifiedOidcProfile:
        """Cryptographically verify Google's RS256 OIDC ID assertion, nonce, aud, iss, and email."""
        raw_jwt = (id_assertion or "").strip()
        if not raw_jwt:
            raise AuthenticationError("Google OIDC identity assertion missing")

        try:
            if self._jwk_resolver is not None:
                signing_key = self._jwk_resolver(raw_jwt)
            else:
                jwk_client = PyJWKClient(GOOGLE_JWKS_URL)
                signing_key = jwk_client.get_signing_key_from_jwt(raw_jwt).key

            claims = jwt.decode(
                raw_jwt,
                signing_key,
                algorithms=["RS256"],
                audience=self._cfg.GOOGLE_CLIENT_ID,
                options={"require": ["exp", "iat", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Google OIDC assertion signature or claim check failed") from exc

        issuer = str(claims.get("iss") or "")
        if issuer not in GOOGLE_ISSUERS:
            raise AuthenticationError("Untrusted OIDC issuer")

        presented_nonce = str(claims.get("nonce") or "")
        if not presented_nonce or not hmac.compare_digest(presented_nonce, expected_nonce):
            raise AuthenticationError("OIDC nonce validation failed")

        if claims.get("email_verified") is not True:
            raise AuthenticationError("Google account email is not verified")

        email = str(claims.get("email") or "").strip().lower()
        sub = str(claims.get("sub") or "").strip()
        if not email or not sub:
            raise AuthenticationError("OIDC assertion missing subject or email")

        return VerifiedOidcProfile(
            provider="google",
            provider_subject=sub,
            email=email,
            email_verified=True,
            given_name=str(claims.get("given_name") or "").strip(),
            family_name=str(claims.get("family_name") or "").strip(),
            picture_url=str(claims.get("picture")).strip() if claims.get("picture") else None,
        )


def compute_state_digest(*, state: str, pepper: str) -> str:
    """Expose deterministic digest lookup for diagnostic verification in tests."""
    return digest_purpose_secret(
        purpose=AuthTokenPurpose.OAUTH_TX,
        raw_value=state,
        pepper=pepper,
        destination="",
    )
