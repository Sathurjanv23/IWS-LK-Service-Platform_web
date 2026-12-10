"""Pure identity MFA domain types, input normalization, and time-slot helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

from app.shared.errors import ValidationError


class MfaEnrollmentState(str, Enum):
    """Lifecycle status for a user's multi-factor authentication configuration."""

    DISABLED = "disabled"
    PENDING_SETUP = "pending_setup"
    ENABLED = "enabled"


@dataclass(frozen=True)
class MfaStatusView:
    """Safe user-facing MFA enrollment summary excluding encrypted secrets/hashes."""

    enabled: bool
    totp_configured: bool
    pending_setup: bool
    recovery_codes_remaining: int
    passkey_count: int
    mfa_enrolled_at: Optional[datetime] = None


def normalize_totp_code(raw_code: str) -> str:
    """Validate and normalize a user-supplied 6-digit TOTP code."""
    cleaned = "".join(ch for ch in (raw_code or "").strip() if ch not in (" ", "-"))
    if len(cleaned) != 6 or not cleaned.isdigit():
        raise ValidationError("Verification code must be a 6-digit number")
    return cleaned


def compute_totp_slot(epoch_seconds: int, *, period: int = 30) -> int:
    """Compute deterministic discrete TOTP time step index."""
    if period < 1:
        raise ValidationError("TOTP period must be positive")
    return int(epoch_seconds) // period
