"""UTF-8 password strength, anti-truncation, common-password, and confirmation policy."""

import re
from typing import Optional

from app.shared.errors import ValidationError

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 1024

PASSWORD_REGEX_RULES = [
    (r".{8,}", "at least 8 characters"),
    (r"[A-Z]", "at least one uppercase letter"),
    (r"[a-z]", "at least one lowercase letter"),
    (r"\d", "at least one number"),
    (r"[@$!%*?&#^()_\-+=\[\]{}|]", "at least one special character"),
]

_COMMON_PASSWORDS = frozenset(
    {
        "password1!",
        "password@1",
        "password@123",
        "p@ssw0rd!",
        "p@ssw0rd1",
        "admin@123",
        "admin123!",
        "welcome1!",
        "welcome@123",
        "welcome123!",
        "qwerty123!",
        "qwerty@123",
        "letmein1!",
        "letmein123!",
        "changeme1!",
        "changeme123!",
        "abc12345!",
        "test1234!",
        "12345678a!",
    }
)

_COMMON_ALNUM_PATTERNS = frozenset(
    {
        "12345678",
        "123456789",
        "1234567890",
        "qwerty123",
        "letmein123",
        "changeme123",
        "password1",
        "passw0rd1",
        "admin123",
        "welcome123",
    }
)


def validate_password_policy(
    password: str,
    *,
    email: Optional[str] = None,
    min_length: int = MIN_PASSWORD_LENGTH,
    max_bytes: int = MAX_PASSWORD_BYTES,
) -> str:
    """Validate UTF-8 password complexity cleanly without truncation or silent stripping."""
    if not isinstance(password, str) or not password or not password.strip():
        raise ValidationError("Password cannot be empty")

    if any(ord(ch) < 32 or ord(ch) == 127 for ch in password):
        raise ValidationError("Password contains unsupported control characters")

    encoded_len = len(password.encode("utf-8"))
    if encoded_len > max_bytes:
        raise ValidationError(f"Password must not exceed {max_bytes} UTF-8 bytes")

    if len(password) < min_length:
        raise ValidationError(f"Password must contain at least {min_length} characters")

    for pattern, message in PASSWORD_REGEX_RULES:
        if not re.search(pattern, password):
            raise ValidationError(f"Password must contain {message}")

    lower = password.lower()
    collapsed_alnum = re.sub(r"[^a-z0-9]", "", lower)
    if lower in _COMMON_PASSWORDS or collapsed_alnum in _COMMON_ALNUM_PATTERNS:
        raise ValidationError("Password is too common; choose a more unique passphrase")

    if email and "@" in email:
        local_part = email.split("@", 1)[0].strip().lower()
        if len(local_part) >= 3 and local_part in lower:
            raise ValidationError("Password must not contain your email username")

    return password


def validate_password_confirmation(
    password: str,
    confirm_password: Optional[str],
) -> None:
    """Reject explicit password confirmation mismatches while keeping field optional."""
    if confirm_password is not None and password != confirm_password:
        raise ValidationError("Passwords do not match")
