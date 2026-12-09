"""Pure repository protocol contracts for persistent device sessions and rotation."""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import List, Optional, Protocol, runtime_checkable

from app.modules.identity.session_domain import (
    SessionEntity,
    SessionRevocationReason,
)


class RotationOutcome(str, Enum):
    """Result codes returned by atomic single-use refresh token rotation."""

    ROTATED = "rotated"
    GRACE_REPLAY = "grace_replay"
    REUSE_DETECTED = "reuse_detected"
    NOT_FOUND = "not_found"
    EXPIRED = "expired"
    REVOKED = "revoked"


@dataclass(frozen=True)
class RefreshRotationResult:
    """Outcome emitted by atomic SessionRepository refresh rotation."""

    outcome: RotationOutcome
    session: Optional[SessionEntity] = None
    family_id: Optional[str] = None
    user_id: Optional[str] = None


@runtime_checkable
class SessionRepository(Protocol):
    """Persistence contract for authenticated device sessions and token families."""

    def create_session(self, session: SessionEntity) -> SessionEntity: ...

    def get_by_id(self, session_id: str) -> Optional[SessionEntity]: ...

    def get_by_refresh_digest(self, digest: str) -> Optional[SessionEntity]: ...

    def list_active_for_user(
        self,
        user_id: str,
        *,
        now: datetime,
    ) -> List[SessionEntity]: ...

    def rotate_refresh_token(
        self,
        *,
        presented_digest: str,
        new_digest: str,
        new_expires_at: datetime,
        now: datetime,
        grace_seconds: int = 10,
    ) -> RefreshRotationResult: ...

    def touch_activity(self, session_id: str, *, now: datetime) -> bool: ...

    def revoke_session(
        self,
        session_id: str,
        *,
        user_id: Optional[str] = None,
        now: datetime,
        reason: SessionRevocationReason,
    ) -> bool: ...

    def revoke_family(
        self,
        token_family_id: str,
        *,
        now: datetime,
        reason: SessionRevocationReason,
    ) -> int: ...

    def revoke_all_for_user(
        self,
        user_id: str,
        *,
        now: datetime,
        reason: SessionRevocationReason,
        except_session_id: Optional[str] = None,
    ) -> int: ...
