"""MongoDB persistence adapter for redacted authorization audit logs (Task 014)."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Optional

from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import (
    from_mongo_utc,
    to_mongo_utc,
    translate_mongo_error,
)
from app.modules.authorization import (
    AuthorizationAuditRepository,
    AuthzAuditQuery,
    redact_audit_metadata,
)

_DEFAULT_RETENTION_DAYS = 180


class MongoAuthzAuditRepository(AuthorizationAuditRepository):
    """Stores credential-redacted authorization decisions and supports scoped queries."""

    def __init__(
        self,
        db: Database,
        *,
        retention_days: int = _DEFAULT_RETENTION_DAYS,
    ) -> None:
        self._col = db["authz_audit_logs"]
        self._retention_days = max(1, retention_days)

    def append_event(self, event: Mapping[str, Any]) -> str:
        event_id = str(event.get("event_id") or "").strip() or str(uuid.uuid4())
        raw_occurred = event.get("occurred_at")
        if isinstance(raw_occurred, datetime):
            occurred_at_utc = from_mongo_utc(raw_occurred) or datetime.now(timezone.utc)
        else:
            occurred_at_utc = datetime.now(timezone.utc)

        raw_expires = event.get("expires_at")
        if isinstance(raw_expires, datetime):
            expires_at_utc = from_mongo_utc(raw_expires) or (
                occurred_at_utc + timedelta(days=self._retention_days)
            )
        else:
            expires_at_utc = occurred_at_utc + timedelta(days=self._retention_days)

        doc: dict[str, Any] = {
            "event_id": event_id,
            "event_type": str(event.get("event_type") or "access_denied"),
            "occurred_at": to_mongo_utc(occurred_at_utc),
            "expires_at": to_mongo_utc(expires_at_utc),
            "actor_user_id": event.get("actor_user_id"),
            "target_user_id": event.get("target_user_id"),
            "permission": event.get("permission"),
            "resource_type": event.get("resource_type"),
            "resource_id": event.get("resource_id"),
            "decision_outcome": event.get("decision_outcome"),
            "decision_reason": event.get("decision_reason"),
            "scope_type": event.get("scope_type"),
            "scope_id": event.get("scope_id"),
            "correlation_id": event.get("correlation_id"),
            "matched_role": event.get("matched_role"),
            "matched_grant_id": event.get("matched_grant_id"),
            "policy_version": event.get("policy_version"),
            "catalog_version": event.get("catalog_version"),
            "metadata": redact_audit_metadata(
                event.get("metadata") if isinstance(event.get("metadata"), Mapping) else None
            ),
        }
        try:
            self._col.insert_one(doc)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return event_id

    @staticmethod
    def _build_filter(
        query: AuthzAuditQuery,
        *,
        scoped_user_id: Optional[str] = None,
    ) -> dict[str, Any]:
        clauses: list[dict[str, Any]] = []
        if query.actor_user_id:
            clauses.append({"actor_user_id": query.actor_user_id})
        if query.target_user_id:
            clauses.append({"target_user_id": query.target_user_id})
        if query.decision_outcome:
            clauses.append({"decision_outcome": query.decision_outcome})
        if query.permission is not None:
            clauses.append({"permission": query.permission.value})
        if query.correlation_id:
            clauses.append({"correlation_id": query.correlation_id})
        if query.since is not None or query.until is not None:
            time_range: dict[str, Any] = {}
            if query.since is not None:
                time_range["$gte"] = to_mongo_utc(query.since)
            if query.until is not None:
                time_range["$lte"] = to_mongo_utc(query.until)
            clauses.append({"occurred_at": time_range})

        if scoped_user_id is not None:
            clauses.append(
                {
                    "$or": [
                        {"actor_user_id": scoped_user_id},
                        {"target_user_id": scoped_user_id},
                    ]
                }
            )

        if not clauses:
            return {}
        if len(clauses) == 1:
            return clauses[0]
        return {"$and": clauses}

    @staticmethod
    def _to_public_record(doc: Mapping[str, Any]) -> dict[str, Any]:
        record = {k: v for k, v in doc.items() if k != "_id"}
        if "occurred_at" in record:
            record["occurred_at"] = from_mongo_utc(record["occurred_at"])
        if "expires_at" in record:
            record["expires_at"] = from_mongo_utc(record["expires_at"])
        return record

    def query_events(self, query: AuthzAuditQuery) -> tuple[dict[str, Any], ...]:
        mongo_filter = self._build_filter(query)
        try:
            cursor = (
                self._col.find(mongo_filter)
                .sort("occurred_at", DESCENDING)
                .skip(query.offset)
                .limit(query.limit)
            )
            return tuple(self._to_public_record(doc) for doc in cursor)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def count_events(self, query: AuthzAuditQuery) -> int:
        mongo_filter = self._build_filter(query)
        try:
            return int(self._col.count_documents(mongo_filter))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def query_scoped_events(
        self,
        query: AuthzAuditQuery,
        *,
        viewer_user_id: Optional[str],
        is_admin: bool,
    ) -> tuple[dict[str, Any], ...]:
        """Return all matching audit records for admins, or self-scoped records otherwise."""
        if not is_admin:
            cleaned_viewer = str(viewer_user_id or "").strip()
            if not cleaned_viewer:
                return ()
            mongo_filter = self._build_filter(query, scoped_user_id=cleaned_viewer)
        else:
            mongo_filter = self._build_filter(query)

        try:
            cursor = (
                self._col.find(mongo_filter)
                .sort("occurred_at", DESCENDING)
                .skip(query.offset)
                .limit(query.limit)
            )
            return tuple(self._to_public_record(doc) for doc in cursor)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
