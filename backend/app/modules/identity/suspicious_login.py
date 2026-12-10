"""Pure domain heuristics for conservative suspicious login detection."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List, Sequence, Tuple

from app.modules.identity.session_domain import DeviceMetadata

DEFAULT_PRIVILEGED_ROLES: Tuple[str, ...] = (
    "ADMIN",
    "SUPER_ADMIN",
    "SUPPORT_ADMIN",
    "VERIFICATION_ADMIN",
)


class SuspiciousLoginReason(str, Enum):
    """Explainable security signal codes for unusual sign-in events."""

    NEW_DEVICE_AND_NETWORK = "new_device_and_network"
    LOGIN_AFTER_BURST_FAILURES = "login_after_burst_failures"
    PRIVILEGED_NEW_NETWORK = "privileged_new_network"


@dataclass(frozen=True)
class KnownDeviceSnapshot:
    """Coarse device fingerprint retained from prior device sessions."""

    device_label: str
    ip_prefix: str


@dataclass(frozen=True)
class SuspiciousLoginContext:
    """Privacy-minimized inputs for evaluating login novelty and abuse bursts."""

    role: str
    current_device: DeviceMetadata
    prior_devices: Sequence[KnownDeviceSnapshot] = ()
    prior_failed_attempts: int = 0
    burst_failure_threshold: int = 3
    privileged_roles: Tuple[str, ...] = DEFAULT_PRIVILEGED_ROLES


@dataclass(frozen=True)
class SuspiciousLoginAssessment:
    """Outcome of conservative suspicious sign-in signal evaluation."""

    suspicious: bool
    reasons: Tuple[SuspiciousLoginReason, ...]
    risk_score: int
    device_label: str
    ip_prefix: str
    message: str


def _is_loopback_prefix(ip_prefix: str) -> bool:
    return ip_prefix.startswith("127.") or ip_prefix.startswith("::1")


def evaluate_suspicious_login(ctx: SuspiciousLoginContext) -> SuspiciousLoginAssessment:
    """Detect genuinely novel sign-in context or recovery right after burst failures."""
    reasons: List[SuspiciousLoginReason] = []
    score = 0

    cur_label = (ctx.current_device.device_label or "Unknown Device").strip() or "Unknown Device"
    cur_prefix = (ctx.current_device.ip_prefix or "unknown").strip() or "unknown"

    if ctx.prior_failed_attempts >= max(1, ctx.burst_failure_threshold):
        reasons.append(SuspiciousLoginReason.LOGIN_AFTER_BURST_FAILURES)
        score += 45

    if ctx.prior_devices:
        known_labels = {
            snap.device_label.strip()
            for snap in ctx.prior_devices
            if snap.device_label and snap.device_label.strip() != "Unknown Device"
        }
        known_prefixes = {
            snap.ip_prefix.strip()
            for snap in ctx.prior_devices
            if snap.ip_prefix and snap.ip_prefix.strip() != "unknown"
        }

        label_novel = cur_label != "Unknown Device" and bool(known_labels) and cur_label not in known_labels
        prefix_novel = cur_prefix != "unknown" and bool(known_prefixes) and cur_prefix not in known_prefixes

        if label_novel and prefix_novel:
            reasons.append(SuspiciousLoginReason.NEW_DEVICE_AND_NETWORK)
            score += 55

        is_privileged = (ctx.role or "").strip().upper() in ctx.privileged_roles
        if is_privileged and prefix_novel and not _is_loopback_prefix(cur_prefix):
            reasons.append(SuspiciousLoginReason.PRIVILEGED_NEW_NETWORK)
            score += 40

    bounded_score = min(100, score)
    suspicious = bool(reasons)
    summary = (
        f"Security alert: unusual sign-in activity detected from {cur_label} ({cur_prefix}). "
        "If you do not recognize this sign-in, review and revoke your active sessions immediately."
        if suspicious
        else ""
    )
    return SuspiciousLoginAssessment(
        suspicious=suspicious,
        reasons=tuple(reasons),
        risk_score=bounded_score,
        device_label=cur_label,
        ip_prefix=cur_prefix,
        message=summary,
    )
