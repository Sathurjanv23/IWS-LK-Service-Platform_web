"""
Environment-aware enterprise configuration with fail-fast validation and redaction.
Supports: development, testing, staging, production.
"""

import os
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Dict, List, Literal, Mapping, Optional, Tuple
from urllib.parse import urlparse

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

_ALLOWED_ALGORITHMS = ("HS256", "HS384", "HS512")
_INSECURE_PREFIXES = ("change_this", "CHANGE_ME", "replace_with_")
_TEST_KEY_PREFIXES = ("test-", "test_")
_REDACTED_VALUE = "***REDACTED***"


def _validate_signing_secret(raw: str, *, label: str, app_env: "Environment") -> str:
    value = (raw or "").strip()
    if len(value) < 32 or value.startswith(_INSECURE_PREFIXES):
        raise ValueError(
            f"[CONFIG ERROR] {label} is missing, insecure placeholder, or shorter than 32 characters."
        )
    if app_env in (Environment.PRODUCTION, Environment.STAGING) and value.startswith(_TEST_KEY_PREFIXES):
        raise ValueError(f"[CONFIG ERROR] Test {label} cannot be used in staging or production.")
    return value


class Environment(str, Enum):
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"

    @classmethod
    def parse(cls, raw: str) -> "Environment":
        normalized = (raw or "development").strip().lower()
        aliases = {"dev": "development", "test": "testing", "stage": "staging", "prod": "production"}
        normalized = aliases.get(normalized, normalized)
        try:
            return cls(normalized)
        except ValueError as exc:
            raise ValueError(f"[CONFIG ERROR] Invalid APP_ENV '{raw}'. Expected development|testing|staging|production.") from exc


@dataclass(frozen=True)
class DatabaseSettings:
    url: str
    name: str
    connect_timeout_ms: int = 5000
    server_selection_timeout_ms: int = 5000
    max_pool_size: int = 50
    min_pool_size: int = 0


@dataclass(frozen=True)
class AuthSettings:
    secret_key: str
    algorithm: str
    access_token_expire_minutes: int
    otp_pepper: str
    otp_expire_minutes: int
    otp_resend_cooldown_seconds: int
    otp_max_attempts: int
    otp_max_resends_per_hour: int
    otp_lock_minutes: int
    magic_link_expire_minutes: int = 10
    reset_token_expire_minutes: int = 10
    jwt_issuer: str = "iws.lk"
    jwt_audience: str = "iws.lk-api"
    jwt_key_id: str = "v1"
    jwt_previous_secret_key: Optional[str] = None
    jwt_previous_key_id: Optional[str] = None
    refresh_token_expire_days: int = 14
    session_rotation_grace_seconds: int = 10
    session_hmac_key: str = ""
    mfa_challenge_expire_minutes: int = 5
    mfa_encryption_key: str = ""

    @property
    def allowed_algorithms(self) -> Tuple[str, ...]:
        return (self.algorithm,)

    def verification_keys(self) -> Tuple[Tuple[Optional[str], str], ...]:
        keys: List[Tuple[Optional[str], str]] = [(self.jwt_key_id, self.secret_key)]
        if self.jwt_previous_secret_key:
            keys.append((self.jwt_previous_key_id, self.jwt_previous_secret_key))
        return tuple(keys)


@dataclass(frozen=True)
class CorsSettings:
    frontend_url: str
    allowed_origins: List[str]


@dataclass(frozen=True)
class WebAuthnSettings:
    rp_id: str
    rp_name: str
    allowed_origins: Tuple[str, ...]


@dataclass(frozen=True)
class CookieSettings:
    access_cookie_name: str = "iws_access"
    refresh_cookie_name: str = "iws_refresh"
    csrf_cookie_name: str = "iws_csrf"
    samesite: Literal["lax", "strict", "none"] = "lax"
    secure: bool = False
    domain: Optional[str] = None
    refresh_path: str = "/"


@dataclass(frozen=True)
class AuthRateLimitSettings:
    window_seconds: int = 300
    login_per_ip: int = 25
    login_per_account: int = 10
    register_per_ip: int = 15
    otp_per_target: int = 12
    recovery_per_target: int = 5
    refresh_per_ip: int = 60
    mfa_per_user: int = 10
    passkey_per_ip: int = 30
    login_max_attempts: int = 5
    login_lock_minutes: int = 15


@dataclass(frozen=True)
class StorageSettings:
    upload_dir: str
    max_profile_photo_bytes: int = 5 * 1024 * 1024


@dataclass(frozen=True)
class LoggingSettings:
    level: str = "INFO"
    json_format: bool = False


@dataclass(frozen=True)
class OrganizationPolicySettings:
    invite_ttl_hours: int = 72
    invite_max_resends: int = 5
    invite_resend_cooldown_seconds: int = 60
    deletion_retention_days: int = 30
    invite_pepper: str = ""


class EnterpriseSettings:
    """Validated, environment-aware settings preserving backward-compatible attributes."""

    def __init__(self, env_map: Optional[Mapping[str, str]] = None) -> None:
        env = os.environ if env_map is None else env_map
        self.APP_ENV: Environment = Environment.parse(env.get("APP_ENV") or env.get("ENV") or "development")

        # Database
        db_url = (env.get("MONGODB_URL") or env.get("MONGODB_URI") or "mongodb://localhost:27017").strip()
        db_name = (env.get("DATABASE_NAME") or "iws_db").strip()
        self.database = DatabaseSettings(
            url=db_url,
            name=db_name,
            connect_timeout_ms=int((env.get("DB_CONNECT_TIMEOUT_MS") or "5000").strip()),
            server_selection_timeout_ms=int((env.get("DB_SERVER_SELECTION_TIMEOUT_MS") or "5000").strip()),
            max_pool_size=int((env.get("DB_MAX_POOL_SIZE") or "50").strip()),
            min_pool_size=int((env.get("DB_MIN_POOL_SIZE") or "0").strip()),
        )
        self.MONGODB_URL = self.database.url
        self.DATABASE_NAME = self.database.name

        # Security / JWT / OTP
        secret_key = _validate_signing_secret(
            env.get("SECRET_KEY") or "",
            label="SECRET_KEY",
            app_env=self.APP_ENV,
        )

        raw_prev_key = (env.get("JWT_PREVIOUS_SECRET_KEY") or "").strip()
        prev_secret_key: Optional[str] = None
        if raw_prev_key:
            prev_secret_key = _validate_signing_secret(
                raw_prev_key,
                label="JWT_PREVIOUS_SECRET_KEY",
                app_env=self.APP_ENV,
            )

        algorithm = (env.get("ALGORITHM") or "HS256").strip()
        if algorithm not in _ALLOWED_ALGORITHMS:
            raise ValueError(f"[CONFIG ERROR] Unsupported JWT algorithm '{algorithm}'.")

        access_ttl = int((env.get("ACCESS_TOKEN_EXPIRE_MINUTES") or "15").strip())
        if access_ttl <= 0 or access_ttl > 1440:
            raise ValueError("[CONFIG ERROR] ACCESS_TOKEN_EXPIRE_MINUTES must be between 1 and 1440.")

        jwt_issuer = (env.get("JWT_ISSUER") or "iws.lk").strip()
        jwt_audience = (env.get("JWT_AUDIENCE") or "iws.lk-api").strip()
        jwt_key_id = (env.get("JWT_KEY_ID") or "v1").strip()
        jwt_previous_key_id = (env.get("JWT_PREVIOUS_KEY_ID") or "").strip() or None
        if not jwt_issuer or not jwt_audience or not jwt_key_id:
            raise ValueError("[CONFIG ERROR] JWT_ISSUER, JWT_AUDIENCE, and JWT_KEY_ID must be non-empty.")

        otp_pepper = (env.get("OTP_PEPPER") or "").strip() or secret_key
        if self.APP_ENV == Environment.PRODUCTION and otp_pepper == secret_key:
            raise ValueError("[CONFIG ERROR] OTP_PEPPER must be set separately from SECRET_KEY in production.")

        refresh_days = int((env.get("REFRESH_TOKEN_EXPIRE_DAYS") or "14").strip())
        if refresh_days < 1 or refresh_days > 90:
            raise ValueError("[CONFIG ERROR] REFRESH_TOKEN_EXPIRE_DAYS must be between 1 and 90.")

        grace_seconds = int((env.get("SESSION_ROTATION_GRACE_SECONDS") or "10").strip())
        if grace_seconds < 0 or grace_seconds > 60:
            raise ValueError("[CONFIG ERROR] SESSION_ROTATION_GRACE_SECONDS must be between 0 and 60.")

        session_hmac_key = (env.get("SESSION_HMAC_KEY") or "").strip() or otp_pepper
        mfa_challenge_ttl = max(1, min(30, int((env.get("MFA_CHALLENGE_EXPIRE_MINUTES") or "5").strip())))
        raw_mfa_key = (env.get("MFA_ENCRYPTION_KEY") or "").strip()
        if raw_mfa_key and self.APP_ENV == Environment.PRODUCTION:
            _validate_signing_secret(
                raw_mfa_key,
                label="MFA_ENCRYPTION_KEY",
                app_env=self.APP_ENV,
            )
        mfa_encryption_key = raw_mfa_key or secret_key

        self.auth = AuthSettings(
            secret_key=secret_key,
            algorithm=algorithm,
            access_token_expire_minutes=access_ttl,
            otp_pepper=otp_pepper,
            otp_expire_minutes=int((env.get("OTP_EXPIRE_MINUTES") or "5").strip()),
            otp_resend_cooldown_seconds=int((env.get("OTP_RESEND_COOLDOWN_SECONDS") or "60").strip()),
            otp_max_attempts=int((env.get("OTP_MAX_ATTEMPTS") or "5").strip()),
            otp_max_resends_per_hour=int((env.get("OTP_MAX_RESENDS_PER_HOUR") or "5").strip()),
            otp_lock_minutes=int((env.get("OTP_LOCK_MINUTES") or "15").strip()),
            jwt_issuer=jwt_issuer,
            jwt_audience=jwt_audience,
            jwt_key_id=jwt_key_id,
            jwt_previous_secret_key=prev_secret_key,
            jwt_previous_key_id=jwt_previous_key_id,
            refresh_token_expire_days=refresh_days,
            session_rotation_grace_seconds=grace_seconds,
            session_hmac_key=session_hmac_key,
            mfa_challenge_expire_minutes=mfa_challenge_ttl,
            mfa_encryption_key=mfa_encryption_key,
        )
        self.SECRET_KEY = self.auth.secret_key
        self.ALGORITHM = self.auth.algorithm
        self.ACCESS_TOKEN_EXPIRE_MINUTES = self.auth.access_token_expire_minutes
        self.JWT_ISSUER = self.auth.jwt_issuer
        self.JWT_AUDIENCE = self.auth.jwt_audience
        self.JWT_KEY_ID = self.auth.jwt_key_id
        self.JWT_PREVIOUS_SECRET_KEY = self.auth.jwt_previous_secret_key
        self.JWT_PREVIOUS_KEY_ID = self.auth.jwt_previous_key_id
        self.REFRESH_TOKEN_EXPIRE_DAYS = self.auth.refresh_token_expire_days
        self.SESSION_ROTATION_GRACE_SECONDS = self.auth.session_rotation_grace_seconds
        self.SESSION_HMAC_KEY = self.auth.session_hmac_key
        self.MFA_CHALLENGE_EXPIRE_MINUTES = self.auth.mfa_challenge_expire_minutes
        self.MFA_ENCRYPTION_KEY = self.auth.mfa_encryption_key
        self.OTP_PEPPER = self.auth.otp_pepper
        self.OTP_EXPIRE_MINUTES = self.auth.otp_expire_minutes
        self.OTP_RESEND_COOLDOWN_SECONDS = self.auth.otp_resend_cooldown_seconds
        self.OTP_MAX_ATTEMPTS = self.auth.otp_max_attempts
        self.OTP_MAX_RESENDS_PER_HOUR = self.auth.otp_max_resends_per_hour
        self.OTP_LOCK_MINUTES = self.auth.otp_lock_minutes
        self.MAGIC_LINK_EXPIRE_MINUTES = self.auth.magic_link_expire_minutes
        self.RESET_TOKEN_EXPIRE_MINUTES = self.auth.reset_token_expire_minutes

        # CORS
        frontend_url = (env.get("FRONTEND_URL") or "http://localhost:5173").strip()
        raw_origins = env.get("ALLOWED_ORIGINS") or "http://localhost:5173,http://127.0.0.1:5173"
        origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
        if "*" in origins:
            raise ValueError("[CONFIG ERROR] Wildcard '*' in ALLOWED_ORIGINS is not permitted with credentials.")
        if self.APP_ENV == Environment.PRODUCTION and any("localhost" in o or "127.0.0.1" in o for o in origins):
            raise ValueError("[CONFIG ERROR] Localhost CORS origins are not allowed in production.")
        self.cors = CorsSettings(frontend_url=frontend_url, allowed_origins=origins)
        self.FRONTEND_URL = self.cors.frontend_url
        self.ALLOWED_ORIGINS = self.cors.allowed_origins

        default_rp_id = urlparse(frontend_url).hostname or "localhost"
        rp_id = (env.get("WEBAUTHN_RP_ID") or default_rp_id).strip() or "localhost"
        rp_name = (env.get("WEBAUTHN_RP_NAME") or "IWS.LK").strip() or "IWS.LK"
        raw_rp_origins = (env.get("WEBAUTHN_ORIGINS") or "").strip()
        rp_origins = (
            tuple(o.strip() for o in raw_rp_origins.split(",") if o.strip())
            if raw_rp_origins
            else tuple(origins)
        )
        self.webauthn = WebAuthnSettings(
            rp_id=rp_id,
            rp_name=rp_name,
            allowed_origins=rp_origins,
        )
        self.WEBAUTHN_RP_ID = self.webauthn.rp_id
        self.WEBAUTHN_RP_NAME = self.webauthn.rp_name
        self.WEBAUTHN_ORIGINS = self.webauthn.allowed_origins

        # Cookies & CSRF
        raw_samesite = (env.get("COOKIE_SAMESITE") or "lax").strip().lower()
        samesite_map: Dict[str, Literal["lax", "strict", "none"]] = {
            "lax": "lax",
            "strict": "strict",
            "none": "none",
        }
        if raw_samesite not in samesite_map:
            raise ValueError("[CONFIG ERROR] COOKIE_SAMESITE must be lax, strict, or none.")
        cookie_samesite = samesite_map[raw_samesite]

        default_secure = self.APP_ENV in (Environment.PRODUCTION, Environment.STAGING)
        raw_cookie_secure = (env.get("COOKIE_SECURE") or "").strip().lower()
        if raw_cookie_secure:
            cookie_secure = raw_cookie_secure in ("true", "1", "yes")
        else:
            cookie_secure = default_secure

        if self.APP_ENV in (Environment.PRODUCTION, Environment.STAGING) and not cookie_secure:
            raise ValueError("[CONFIG ERROR] COOKIE_SECURE must be enabled in staging and production.")
        if cookie_samesite == "none" and not cookie_secure:
            raise ValueError("[CONFIG ERROR] COOKIE_SECURE must be enabled when COOKIE_SAMESITE is none.")

        access_cookie_name = (env.get("COOKIE_ACCESS_NAME") or "iws_access").strip()
        refresh_cookie_name = (env.get("COOKIE_REFRESH_NAME") or "iws_refresh").strip()
        csrf_cookie_name = (env.get("COOKIE_CSRF_NAME") or "iws_csrf").strip()
        refresh_cookie_path = (env.get("COOKIE_REFRESH_PATH") or "/").strip() or "/"
        cookie_domain = (env.get("COOKIE_DOMAIN") or "").strip() or None
        if not access_cookie_name or not refresh_cookie_name or not csrf_cookie_name:
            raise ValueError("[CONFIG ERROR] Cookie names must be non-empty.")
        if cookie_domain and any(ch.isspace() for ch in cookie_domain):
            raise ValueError("[CONFIG ERROR] COOKIE_DOMAIN cannot contain whitespace.")

        self.cookies = CookieSettings(
            access_cookie_name=access_cookie_name,
            refresh_cookie_name=refresh_cookie_name,
            csrf_cookie_name=csrf_cookie_name,
            samesite=cookie_samesite,
            secure=cookie_secure,
            domain=cookie_domain,
            refresh_path=refresh_cookie_path,
        )

        self.rate_limits = AuthRateLimitSettings(
            window_seconds=max(10, int((env.get("AUTH_RATE_LIMIT_WINDOW_SECONDS") or "300").strip())),
            login_per_ip=max(1, int((env.get("AUTH_RATE_LIMIT_LOGIN_IP") or "25").strip())),
            login_per_account=max(1, int((env.get("AUTH_RATE_LIMIT_LOGIN_ACCOUNT") or "10").strip())),
            register_per_ip=max(1, int((env.get("AUTH_RATE_LIMIT_REGISTER_IP") or "15").strip())),
            otp_per_target=max(1, int((env.get("AUTH_RATE_LIMIT_OTP_TARGET") or "12").strip())),
            recovery_per_target=max(1, int((env.get("AUTH_RATE_LIMIT_RECOVERY_TARGET") or "5").strip())),
            refresh_per_ip=max(1, int((env.get("AUTH_RATE_LIMIT_REFRESH_IP") or "60").strip())),
            mfa_per_user=max(1, int((env.get("AUTH_RATE_LIMIT_MFA_USER") or "10").strip())),
            passkey_per_ip=max(1, int((env.get("AUTH_RATE_LIMIT_PASSKEY_IP") or "30").strip())),
            login_max_attempts=max(3, min(20, int((env.get("AUTH_LOGIN_MAX_ATTEMPTS") or "5").strip()))),
            login_lock_minutes=max(1, min(120, int((env.get("AUTH_LOGIN_LOCK_MINUTES") or "15").strip()))),
        )

        # Email / SMTP
        self.SMTP_HOST = (env.get("SMTP_HOST") or env.get("MAIL_HOST") or "smtp.gmail.com").strip()
        self.SMTP_PORT = int((env.get("SMTP_PORT") or env.get("MAIL_PORT") or "587").strip() or "587")
        self.MAIL_USERNAME = (env.get("SMTP_USERNAME") or env.get("MAIL_USERNAME") or "").strip()
        self.MAIL_PASSWORD = (env.get("SMTP_PASSWORD") or env.get("MAIL_PASSWORD") or "").strip()
        self.MAIL_FROM = (
            env.get("SMTP_FROM_EMAIL")
            or env.get("MAIL_FROM")
            or env.get("SMTP_USERNAME")
            or env.get("MAIL_USERNAME")
            or ""
        ).strip()
        self.SMTP_FROM_NAME = (env.get("SMTP_FROM_NAME") or "IWS.LK").strip()
        self.SMTP_USE_TLS = (env.get("SMTP_USE_TLS") or "true").lower() in ("true", "1", "yes")
        self.SMTP_USE_SSL = (env.get("SMTP_USE_SSL") or "false").lower() in ("true", "1", "yes") or self.SMTP_PORT == 465

        # Admin, ML, OAuth, Storage, Logging
        self.ADMIN_EMAIL = (env.get("ADMIN_EMAIL") or "").strip()
        self.OLLAMA_URL = (env.get("OLLAMA_URL") or "http://localhost:11434/api/generate").strip()
        self.OLLAMA_MODEL = (env.get("OLLAMA_MODEL") or "llama3").strip()
        self.OLLAMA_TIMEOUT = int((env.get("OLLAMA_TIMEOUT") or "15").strip())
        self.GOOGLE_CLIENT_ID = (env.get("GOOGLE_CLIENT_ID") or "").strip()
        self.GOOGLE_CLIENT_SECRET = (env.get("GOOGLE_CLIENT_SECRET") or "").strip()
        self.GOOGLE_REDIRECT_URI = (env.get("GOOGLE_REDIRECT_URI") or "http://127.0.0.1:8000/auth/google/callback").strip()
        self.storage = StorageSettings(upload_dir=str(BACKEND_DIR / "uploads"))
        self.logging = LoggingSettings(
            level=(env.get("LOG_LEVEL") or "INFO").strip().upper(),
            json_format=(env.get("LOG_JSON") or ("true" if self.APP_ENV == Environment.PRODUCTION else "false")).lower() in ("true", "1", "yes"),
        )
        raw_invite_pepper = (env.get("ORG_INVITE_PEPPER") or "").strip() or otp_pepper
        if raw_invite_pepper and len(raw_invite_pepper) < 16:
            raise ValueError("[CONFIG ERROR] ORG_INVITE_PEPPER must be at least 16 characters.")
        self.organizations = OrganizationPolicySettings(
            invite_ttl_hours=max(1, min(720, int((env.get("ORG_INVITE_TTL_HOURS") or "72").strip()))),
            invite_max_resends=max(1, min(20, int((env.get("ORG_INVITE_MAX_RESENDS") or "5").strip()))),
            invite_resend_cooldown_seconds=max(
                10, min(3600, int((env.get("ORG_INVITE_RESEND_COOLDOWN_SECONDS") or "60").strip()))
            ),
            deletion_retention_days=max(7, min(365, int((env.get("ORG_DELETION_RETENTION_DAYS") or "30").strip()))),
            invite_pepper=raw_invite_pepper,
        )

    def redacted_summary(self) -> Dict[str, object]:
        """Return safe non-secret configuration diagnostics for startup/logging."""
        return {
            "app_env": self.APP_ENV.value,
            "database_name": self.DATABASE_NAME,
            "jwt_algorithm": self.ALGORITHM,
            "jwt_issuer": self.JWT_ISSUER,
            "jwt_audience": self.JWT_AUDIENCE,
            "jwt_key_id": self.JWT_KEY_ID,
            "access_token_expire_minutes": self.ACCESS_TOKEN_EXPIRE_MINUTES,
            "allowed_origins_count": len(self.ALLOWED_ORIGINS),
            "cookie_secure": self.cookies.secure,
            "cookie_samesite": self.cookies.samesite,
            "log_level": self.logging.level,
            "log_json": self.logging.json_format,
            "org_invite_ttl_hours": self.organizations.invite_ttl_hours,
            "org_deletion_retention_days": self.organizations.deletion_retention_days,
            "secret_key": _REDACTED_VALUE,
            "jwt_previous_secret_key": _REDACTED_VALUE if self.JWT_PREVIOUS_SECRET_KEY else "",
            "otp_pepper": _REDACTED_VALUE,
            "google_client_secret": _REDACTED_VALUE if self.GOOGLE_CLIENT_SECRET else "",
        }


def build_settings(env_map: Optional[Mapping[str, str]] = None) -> EnterpriseSettings:
    return EnterpriseSettings(env_map=env_map)
