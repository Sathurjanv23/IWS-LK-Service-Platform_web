"""Versioned in-process policy snapshot cache with monotonic version invalidation (Task 010)."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable, Generic, Optional, TypeVar

from app.shared.errors import ValidationError

T = TypeVar("T")


@dataclass(frozen=True)
class _CacheEntry(Generic[T]):
    policy_version: int
    stored_at: float
    value: T


class PolicyVersionedCache(Generic[T]):
    """
    Thread-safe bounded cache keyed by user ID that automatically invalidates on
    TTL expiration or whenever the repository's ``policy_version`` advances.
    """

    def __init__(
        self,
        *,
        ttl_seconds: float = 30.0,
        max_entries: int = 2048,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValidationError("ttl_seconds must be positive")
        if max_entries < 1:
            raise ValidationError("max_entries must be at least 1")
        self._ttl_seconds = ttl_seconds
        self._max_entries = max_entries
        self._clock = clock or time.monotonic
        self._lock = threading.RLock()
        self._entries: dict[str, _CacheEntry[T]] = {}
        self._hits = 0
        self._misses = 0
        self._version_invalidations = 0

    def get(self, key: str, *, expected_policy_version: int) -> Optional[T]:
        """Return cached snapshot only if TTL is valid and policy_version matches."""
        cleaned = str(key or "").strip()
        if not cleaned:
            return None
        now = self._clock()
        with self._lock:
            entry = self._entries.get(cleaned)
            if entry is None:
                self._misses += 1
                return None
            if entry.policy_version != expected_policy_version:
                self._entries.pop(cleaned, None)
                self._misses += 1
                self._version_invalidations += 1
                return None
            if (now - entry.stored_at) >= self._ttl_seconds:
                self._entries.pop(cleaned, None)
                self._misses += 1
                return None
            self._hits += 1
            return entry.value

    def set(self, key: str, value: T, *, policy_version: int) -> None:
        """Store a resolved principal/snapshot tagged with its authoritative policy_version."""
        cleaned = str(key or "").strip()
        if not cleaned:
            raise ValidationError("Cache key must be non-empty")
        now = self._clock()
        with self._lock:
            if cleaned not in self._entries and len(self._entries) >= self._max_entries:
                oldest_key = min(self._entries, key=lambda k: self._entries[k].stored_at)
                self._entries.pop(oldest_key, None)
            self._entries[cleaned] = _CacheEntry(
                policy_version=policy_version,
                stored_at=now,
                value=value,
            )

    def invalidate_user(self, key: str) -> None:
        """Evict a single user's cached authorization snapshot."""
        cleaned = str(key or "").strip()
        if not cleaned:
            return
        with self._lock:
            self._entries.pop(cleaned, None)

    def invalidate_all(self) -> None:
        """Clear all cached entries immediately."""
        with self._lock:
            self._entries.clear()

    def stats(self) -> dict[str, int]:
        """Return hit/miss and version-invalidation counters for observability."""
        with self._lock:
            return {
                "size": len(self._entries),
                "hits": self._hits,
                "misses": self._misses,
                "version_invalidations": self._version_invalidations,
            }
