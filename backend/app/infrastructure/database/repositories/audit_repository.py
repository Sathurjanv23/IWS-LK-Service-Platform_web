"""MongoDB persistence adapter for structured authentication audit logs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.identity.audit_domain import (
    AuthAuditEvent,
    AuthAuditEventType,
    AuthAuditOutcome,
)


def _mongo_utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts
    return ts.astimezone(timezone.utc).replace(tzinfo=None)


def _domain_utc(ts: Optional[datetime]) -> datetime:
    if ts is None:
        return datetime.now(timezone.utc)
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _to_doc(event: AuthAuditEvent) -> Dict[str, Any]:
    return {
        "event_id": event.event_id,
        "user_id": event.user_id,
        "event_type": event.event_type.value,
        "outcome": event.outcome.value,
        "actor_role": event.actor_role,
        "session_id": event.session_id,
        "device_label": event.device_label,
        "ip_prefix": event.ip_prefix,
        "target_email_masked": event.target_email_masked,
        "metadata": dict(event.metadata),
        "created_at": _mongo_utc(event.created_at),
        "expires_at": _mongo_utc(event.expires_at),
    }


def _from_doc(doc: Dict[str, Any]) -> AuthAuditEvent:
    return AuthAuditEvent(
        event_id=str(doc["event_id"]),
        user_id=doc.get("user_id"),
        event_type=AuthAuditEventType(str(doc["event_type"])),
        outcome=AuthAuditOutcome(str(doc["outcome"])),
        actor_role=str(doc.get("actor_role") or ""),
        session_id=doc.get("session_id"),
        device_label=str(doc.get("device_label") or "Unknown Device"),
        ip_prefix=str(doc.get("ip_prefix") or "unknown"),
        target_email_masked=doc.get("target_email_masked"),
        metadata=dict(doc.get("metadata") or {}),
        created_at=_domain_utc(doc.get("created_at")),
        expires_at=_domain_utc(doc.get("expires_at")),
    )


class MongoAuthAuditRepository:
    """MongoDB persistence repository backing ``auth_audit_logs``."""

    def __init__(self, db: Database) -> None:
        self._col = db["auth_audit_logs"]

    def record_event(self, event: AuthAuditEvent) -> AuthAuditEvent:
        doc = _to_doc(event)
        try:
            self._col.insert_one(doc)
            return event
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def list_for_user(self, user_id: str, *, limit: int = 50) -> List[AuthAuditEvent]:
        try:
            cursor = (
                self._col.find({"user_id": user_id})
                .sort("created_at", DESCENDING)
                .limit(max(1, limit))
            )
            return [_from_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
