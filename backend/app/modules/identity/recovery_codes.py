"""High-entropy single-use MFA recovery code generation and user-bound HMAC hashing."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from typing import Tuple

from app.shared.errors import ValidationError

# 32-character Crockford-style unambiguous alphabet (excludes 0/O, 1/I/L)
_RECOVERY_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_CODE_GROUPS = 3
_GROUP_LEN = 4
_TOTAL_CHARS = _CODE_GROUPS * _GROUP_LEN


@dataclass(frozen=True)
class RecoveryCodeBundle:
    """Ephemeral plaintext backup codes paired with non-reversible digests for persistence."""

    plaintext_codes: Tuple[str, ...]
    digests: Tuple[str, ...]


def normalize_recovery_code(raw_code: str) -> str:
    """Normalize user-entered backup code formatting and verify expected structure."""
    cleaned = "".join(ch for ch in (raw_code or "").strip().upper() if ch not in ("-", " ", "_"))
    if len(cleaned) != _TOTAL_CHARS or any(ch not in _RECOVERY_ALPHABET for ch in cleaned):
        raise ValidationError("Invalid recovery code format")
    return cleaned


def digest_recovery_code(*, user_id: str, raw_code: str, pepper: str) -> str:
    """Compute a user-bound HMAC-SHA256 digest for safe persistent backup-code verification."""
    uid = (user_id or "").strip()
    if not uid:
        raise ValidationError("User identifier is required for recovery code digest")
    key_material = (pepper or "").strip()
    if len(key_material) < 16:
        raise ValidationError("Recovery code pepper material is insufficient")
    normalized = normalize_recovery_code(raw_code)
    payload = f"iws-mfa-recovery-v1:{uid}:{normalized}".encode("utf-8")
    return hmac.new(key_material.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def generate_recovery_code_set(
    *,
    user_id: str,
    pepper: str,
    count: int = 8,
) -> RecoveryCodeBundle:
    """Generate CSPRNG formatted recovery codes (60 bits each) with user-bound digests."""
    if count < 4 or count > 16:
        raise ValidationError("Recovery code count must be between 4 and 16")

    codes: list[str] = []
    seen: set[str] = set()
    digests: list[str] = []

    while len(codes) < count:
        raw_chars = "".join(secrets.choice(_RECOVERY_ALPHABET) for _ in range(_TOTAL_CHARS))
        if raw_chars in seen:
            continue
        seen.add(raw_chars)
        formatted = "-".join(
            raw_chars[idx * _GROUP_LEN : (idx + 1) * _GROUP_LEN] for idx in range(_CODE_GROUPS)
        )
        codes.append(formatted)
        digests.append(digest_recovery_code(user_id=user_id, raw_code=formatted, pepper=pepper))

    return RecoveryCodeBundle(
        plaintext_codes=tuple(codes),
        digests=tuple(digests),
    )
