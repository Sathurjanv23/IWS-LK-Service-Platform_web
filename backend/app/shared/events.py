"""
Versioned domain event envelope and messaging contracts.
NOTE: In-process dispatch is non-durable and must NOT be used for critical
financial settlement or irreversible operations (durable outbox arrives in FEAT-013/014).
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Protocol


@dataclass(frozen=True)
class DomainEvent:
    event_type: str
    aggregate_id: str
    payload: Dict[str, Any]
    event_version: int = 1
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    correlation_id: Optional[str] = None
    causation_id: Optional[str] = None

    def __post_init__(self) -> None:
        if not (self.event_type or "").strip():
            raise ValueError("event_type is required")
        if not (self.aggregate_id or "").strip():
            raise ValueError("aggregate_id is required")
        if self.event_version < 1:
            raise ValueError("event_version must be >= 1")


class EventPublisher(Protocol):
    def publish(self, event: DomainEvent) -> None: ...
