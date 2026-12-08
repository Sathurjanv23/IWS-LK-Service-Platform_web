"""Execution context contracts for correlation and authenticated actor propagation."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class CorrelationContext:
    correlation_id: str
    causation_id: Optional[str] = None


@dataclass(frozen=True)
class ActorContext:
    user_id: str
    role: str
    email: Optional[str] = None
    status: str = "Active"

    @property
    def is_admin(self) -> bool:
        return self.role.upper() in ("ADMIN", "SUPER_ADMIN")
