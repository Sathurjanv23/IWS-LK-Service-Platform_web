"""
In-memory synchronous domain event dispatcher and test recording publisher.
NON-DURABLE: Events are lost if the process crashes; never use for payments/ledger.
"""

import logging
from collections import defaultdict
from typing import Callable, DefaultDict, List

from app.shared.events import DomainEvent

logger = logging.getLogger(__name__)
EventHandler = Callable[[DomainEvent], None]


class InMemoryEventDispatcher:
    def __init__(self) -> None:
        self._handlers: DefaultDict[str, List[EventHandler]] = defaultdict(list)

    def register(self, event_type: str, handler: EventHandler) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: DomainEvent) -> None:
        # Log only non-sensitive metadata (never log raw payload)
        logger.debug("Dispatching domain event type=%s version=%s id=%s", event.event_type, event.event_version, event.event_id)
        for handler in self._handlers.get(event.event_type, ()):
            handler(event)


class RecordingTestEventPublisher:
    def __init__(self) -> None:
        self.events: List[DomainEvent] = []

    def publish(self, event: DomainEvent) -> None:
        self.events.append(event)
