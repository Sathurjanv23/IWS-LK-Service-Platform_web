"""Pure distributed-safe auth rate-limiting domain contracts and bucket derivation."""

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Optional, Protocol

from app.shared.errors import RateLimitError, ValidationError


@dataclass(frozen=True)
class RateLimitPolicy:
    """Bounded request budget inside a sliding/fixed time window."""

    scope: str
    max_attempts: int
    window_seconds: int


@dataclass(frozen=True)
class RateLimitDecision:
    """Result of an atomic rate-limit counter increment."""

    allowed: bool
    current_count: int
    remaining: int
    retry_after_seconds: int


def build_rate_limit_bucket(scope: str, identifier: str) -> str:
    """Hash raw identifiers (emails/IPs) before persisting to ``auth_rate_limits``."""
    cleaned_scope = (scope or "").strip().lower()
    cleaned_id = (identifier or "").strip().lower()
    if not cleaned_scope or not cleaned_id:
        raise ValidationError("Rate-limit scope and identifier are required")
    digest = hashlib.sha256(f"{cleaned_scope}:{cleaned_id}".encode("utf-8")).hexdigest()[:24]
    return f"{cleaned_scope}:{digest}"


class AuthRateLimiterRepository(Protocol):
    """Port for atomic multi-worker rate-limit counters."""

    def consume(
        self,
        bucket_prefix: str,
        *,
        scope: str,
        max_attempts: int,
        window_seconds: int,
        now: datetime,
    ) -> RateLimitDecision: ...

    def reset_scope(self, bucket_prefix: str) -> int: ...


def _current_utc() -> datetime:
    return datetime.now(timezone.utc)


class AuthRateLimitService:
    """Coordinates multi-dimensional (IP + account/user) rate-limit checks."""

    def __init__(self, repo: AuthRateLimiterRepository) -> None:
        self._repo = repo

    def enforce(
        self,
        checks: Iterable[tuple[RateLimitPolicy, str]],
        *,
        now: Optional[datetime] = None,
    ) -> None:
        ref = (now or _current_utc()).astimezone(timezone.utc)
        for policy, identifier in checks:
            if not (identifier or "").strip():
                continue
            bucket = build_rate_limit_bucket(policy.scope, identifier)
            decision = self._repo.consume(
                bucket,
                scope=policy.scope,
                max_attempts=policy.max_attempts,
                window_seconds=policy.window_seconds,
                now=ref,
            )
            if not decision.allowed:
                raise RateLimitError(
                    f"Too many requests. Please try again in {decision.retry_after_seconds} seconds.",
                    retry_after_seconds=decision.retry_after_seconds,
                )
