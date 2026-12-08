"""
Application configuration loaded from environment variables.
The application will refuse to start if critical variables are missing or
left at their insecure default values.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def _require(name: str) -> str:
    """Return an env var value or raise ValueError at startup."""
    value = os.getenv(name, "").strip()
    if not value:
        raise ValueError(
            f"[CONFIG ERROR] Required environment variable '{name}' is not set. "
            f"Copy backend/.env.example to backend/.env and fill in all values."
        )
    return value


class Settings:
    # ── Database ──────────────────────────────────────────────────────────────
    MONGODB_URL: str = os.getenv("MONGODB_URL", os.getenv("MONGODB_URI", "mongodb://localhost:27017")).strip()
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "iws_db").strip()

    # ── Security (REQUIRED — must be set and must not be the default) ─────────
    SECRET_KEY: str = _require("SECRET_KEY")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")

    # ── CORS ──────────────────────────────────────────────────────────────────
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    ALLOWED_ORIGINS: list[str] = [
        o.strip()
        for o in os.getenv(
            "ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",")
        if o.strip()
    ]

    # ── Email / SMTP Configuration ───────────────────────────────────────────
    SMTP_HOST: str = os.getenv("SMTP_HOST", os.getenv("MAIL_HOST", "smtp.gmail.com")).strip()
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", os.getenv("MAIL_PORT", "587")).strip() or "587")
    MAIL_USERNAME: str = os.getenv("SMTP_USERNAME", os.getenv("MAIL_USERNAME", "")).strip()
    MAIL_PASSWORD: str = os.getenv("SMTP_PASSWORD", os.getenv("MAIL_PASSWORD", "")).strip()
    MAIL_FROM: str = os.getenv(
        "SMTP_FROM_EMAIL",
        os.getenv("MAIL_FROM", os.getenv("SMTP_USERNAME", os.getenv("MAIL_USERNAME", "")))
    ).strip()
    SMTP_FROM_NAME: str = os.getenv("SMTP_FROM_NAME", "IWS.LK").strip()
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")
    SMTP_USE_SSL: bool = os.getenv("SMTP_USE_SSL", "false").lower() in ("true", "1", "yes") or SMTP_PORT == 465

    # ── Admin Bootstrap ───────────────────────────────────────────────────────
    ADMIN_EMAIL: str = os.getenv("ADMIN_EMAIL", "").strip()

    # ── Ollama AI (optional) ──────────────────────────────────────────────────
    OLLAMA_URL: str = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3")
    OLLAMA_TIMEOUT: int = int(os.getenv("OLLAMA_TIMEOUT", "15"))

    # ── Google OAuth ──────────────────────────────────────────────────────────
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    GOOGLE_REDIRECT_URI: str = os.getenv("GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/auth/google/callback").strip()

    # ── Token & OTP TTLs ──────────────────────────────────────────────────────
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))  # 1 h default; refresh tokens in FEAT-004
    OTP_PEPPER: str = os.getenv("OTP_PEPPER", "").strip() or SECRET_KEY
    OTP_EXPIRE_MINUTES: int = int(os.getenv("OTP_EXPIRE_MINUTES", "5"))
    OTP_RESEND_COOLDOWN_SECONDS: int = int(os.getenv("OTP_RESEND_COOLDOWN_SECONDS", "60"))
    OTP_MAX_ATTEMPTS: int = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
    OTP_MAX_RESENDS_PER_HOUR: int = int(os.getenv("OTP_MAX_RESENDS_PER_HOUR", "5"))
    OTP_LOCK_MINUTES: int = int(os.getenv("OTP_LOCK_MINUTES", "15"))
    MAGIC_LINK_EXPIRE_MINUTES: int = 10
    RESET_TOKEN_EXPIRE_MINUTES: int = 10


# validate dangerous default or weak signing configuration
_raw_sk = os.getenv("SECRET_KEY", "").strip()
if (
    len(_raw_sk) < 32
    or _raw_sk.startswith(("change_this", "CHANGE_ME", "replace_with_"))
):
    raise ValueError(
        "[CONFIG ERROR] SECRET_KEY is missing, insecure placeholder, or shorter than 32 characters. "
        "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
    )

settings = Settings()

if settings.ALGORITHM not in ("HS256", "HS384", "HS512"):
    raise ValueError(f"[CONFIG ERROR] Unsupported JWT algorithm '{settings.ALGORITHM}'.")
if "*" in settings.ALLOWED_ORIGINS:
    raise ValueError("[CONFIG ERROR] Wildcard '*' in ALLOWED_ORIGINS is not permitted with credentials.")
