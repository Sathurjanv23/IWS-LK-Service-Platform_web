"""PyJWT-backed access and scoped token signing and verification service."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence, Tuple
from uuid import uuid4

import jwt
from jwt import ExpiredSignatureError, PyJWTError

from app.core.settings import AuthSettings
from app.shared.errors import AuthenticationError


class TokenUse(str, Enum):
    """Explicit token-purpose separation to prevent cross-flow token substitution."""

    ACCESS = "access"
    MFA_CHALLENGE = "mfa_challenge"


@dataclass(frozen=True)
class DecodedToken:
    """Verified, strongly typed JWT claim payload."""

    subject: str
    email: str
    role: str
    issuer: str
    audience: str
    token_id: str
    token_use: str
    issued_at: datetime
    not_before: datetime
    expires_at: datetime
    session_id: Optional[str] = None
    amr: Tuple[str, ...] = ()
    key_id: Optional[str] = None


def _utc_seconds(ts: Optional[datetime] = None) -> datetime:
    base = ts or datetime.now(timezone.utc)
    if base.tzinfo is None:
        base = base.replace(tzinfo=timezone.utc)
    return base.astimezone(timezone.utc).replace(microsecond=0)


class AccessTokenService:
    """Stateless PyJWT token issuer and verifier supporting zero-downtime key rotation."""

    def __init__(self, auth_settings: AuthSettings) -> None:
        self._auth = auth_settings

    def create_token(
        self,
        user_id: str,
        email: str,
        role: str,
        *,
        token_use: TokenUse = TokenUse.ACCESS,
        session_id: Optional[str] = None,
        amr: Sequence[str] = ("pwd",),
        expires_minutes: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> str:
        issued_at = _utc_seconds(now)
        ttl_minutes = (
            expires_minutes
            if expires_minutes is not None
            else self._auth.access_token_expire_minutes
        )
        if ttl_minutes <= 0:
            raise ValueError("Token expiration minutes must be positive")

        expires_at = issued_at + timedelta(minutes=ttl_minutes)
        payload: Dict[str, Any] = {
            "sub": user_id,
            "email": email,
            "role": role,
            "iss": self._auth.jwt_issuer,
            "aud": self._auth.jwt_audience,
            "jti": uuid4().hex,
            "token_use": token_use.value,
            "iat": issued_at,
            "nbf": issued_at,
            "exp": expires_at,
            "amr": [str(item) for item in amr],
        }
        if session_id:
            payload["sid"] = session_id

        return jwt.encode(
            payload,
            self._auth.secret_key,
            algorithm=self._auth.algorithm,
            headers={"kid": self._auth.jwt_key_id},
        )

    def create_access_token(
        self,
        user_id: str,
        email: str,
        role: str,
        *,
        session_id: Optional[str] = None,
        amr: Sequence[str] = ("pwd",),
        expires_minutes: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> str:
        return self.create_token(
            user_id=user_id,
            email=email,
            role=role,
            token_use=TokenUse.ACCESS,
            session_id=session_id,
            amr=amr,
            expires_minutes=expires_minutes,
            now=now,
        )

    def create_mfa_challenge_token(
        self,
        user_id: str,
        email: str,
        role: str,
        *,
        amr: Sequence[str] = ("pwd",),
        expires_minutes: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> str:
        """Issue a short-lived partial authentication token valid only for completing MFA."""
        ttl = (
            expires_minutes
            if expires_minutes is not None
            else self._auth.mfa_challenge_expire_minutes
        )
        return self.create_token(
            user_id=user_id,
            email=email,
            role=role,
            token_use=TokenUse.MFA_CHALLENGE,
            session_id=None,
            amr=amr,
            expires_minutes=ttl,
            now=now,
        )

    def verify_token(
        self,
        token: str,
        *,
        expected_use: TokenUse = TokenUse.ACCESS,
    ) -> DecodedToken:
        if not token or not isinstance(token, str):
            raise AuthenticationError("Invalid token")

        try:
            header = jwt.get_unverified_header(token)
        except PyJWTError as exc:
            raise AuthenticationError("Invalid token") from exc

        header_alg = str(header.get("alg") or "")
        if header_alg not in self._auth.allowed_algorithms:
            raise AuthenticationError("Invalid token")

        raw_kid = header.get("kid")
        header_kid = str(raw_kid) if raw_kid is not None else None
        candidate_secrets = self._select_candidate_keys(header_kid)
        if not candidate_secrets:
            raise AuthenticationError("Invalid token")

        payload: Optional[Dict[str, Any]] = None
        last_error: Optional[Exception] = None
        for secret in candidate_secrets:
            try:
                payload = jwt.decode(
                    token,
                    secret,
                    algorithms=list(self._auth.allowed_algorithms),
                    issuer=self._auth.jwt_issuer,
                    audience=self._auth.jwt_audience,
                    options={
                        "require": [
                            "exp",
                            "sub",
                            "iat",
                            "nbf",
                            "jti",
                            "iss",
                            "aud",
                            "token_use",
                        ],
                        "verify_signature": True,
                        "verify_exp": True,
                        "verify_nbf": True,
                        "verify_iss": True,
                        "verify_aud": True,
                    },
                )
                break
            except ExpiredSignatureError as exc:
                raise AuthenticationError("Token expired") from exc
            except PyJWTError as exc:
                last_error = exc

        if payload is None:
            raise AuthenticationError("Invalid token") from last_error

        if str(payload.get("token_use") or "") != expected_use.value:
            raise AuthenticationError("Invalid token type")

        subject = str(payload.get("sub") or "").strip()
        if not subject:
            raise AuthenticationError("Invalid token payload")

        raw_amr = payload.get("amr") or []
        amr = tuple(str(item) for item in raw_amr) if isinstance(raw_amr, list) else ()
        raw_sid = payload.get("sid")
        session_id = str(raw_sid) if raw_sid else None

        return DecodedToken(
            subject=subject,
            email=str(payload.get("email") or ""),
            role=str(payload.get("role") or ""),
            issuer=str(payload.get("iss") or ""),
            audience=str(payload.get("aud") or ""),
            token_id=str(payload.get("jti") or ""),
            token_use=str(payload.get("token_use") or ""),
            issued_at=datetime.fromtimestamp(int(payload["iat"]), tz=timezone.utc),
            not_before=datetime.fromtimestamp(int(payload["nbf"]), tz=timezone.utc),
            expires_at=datetime.fromtimestamp(int(payload["exp"]), tz=timezone.utc),
            session_id=session_id,
            amr=amr,
            key_id=header_kid,
        )

    def _select_candidate_keys(self, header_kid: Optional[str]) -> List[str]:
        configured = self._auth.verification_keys()
        if header_kid is None:
            return [secret for _, secret in configured]

        exact_matches = [secret for kid, secret in configured if kid == header_kid]
        if exact_matches:
            return exact_matches

        # If a previous rotation key was configured without an explicit kid label,
        # permit fallback verification during key-transition windows.
        fallback = [secret for kid, secret in configured if kid is None]
        return fallback
