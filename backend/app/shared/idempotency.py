"""Framework-agnostic idempotency and optimistic concurrency contracts."""

from dataclasses import dataclass
from typing import Any, Dict, Optional, Protocol


@dataclass(frozen=True)
class IdempotencyRecord:
    scope: str
    key: str
    request_hash: str
    status_code: int
    response_body: Dict[str, Any]


class IdempotencyStore(Protocol):
    def get(self, scope: str, key: str) -> Optional[IdempotencyRecord]: ...
    def save(self, record: IdempotencyRecord, ttl_seconds: int = 86400) -> None: ...
