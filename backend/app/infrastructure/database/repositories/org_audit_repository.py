"""MongoDB adapters for OrgAuditRepository and ScopedResourceStatsRepository."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Mapping

from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.infrastructure.database.repositories.org_codecs import domain_utc, mongo_utc
from app.modules.organizations.audit import (
    OrgAuditEvent,
    OrgAuditEventType,
    OrgAuditQuery,
    OrgAuditRepository,
)
from app.modules.organizations.repositories import OrphanInventoryReport, ScopedResourceStatsRepository
from app.shared.pagination import PageResult

logger = logging.getLogger(__name__)
_ACTIVE_WORKFLOW_TASK_STATUSES: tuple[str, ...] = (
    "OPEN",
    "ASSIGNED",
    "IN_PROGRESS",
    "PENDING_APPROVAL",
    "DISPUTED",
)


def _audit_to_doc(event: OrgAuditEvent) -> dict[str, Any]:
    record = event.to_record()
    record["occurred_at"] = mongo_utc(event.occurred_at)
    return record


def _audit_from_doc(doc: Mapping[str, Any]) -> OrgAuditEvent:
    raw_meta = doc.get("metadata")
    meta: Mapping[str, Any] = raw_meta if isinstance(raw_meta, Mapping) else {}
    return OrgAuditEvent(
        event_id=str(doc["event_id"]),
        organization_id=str(doc["organization_id"]),
        event_type=OrgAuditEventType(str(doc["event_type"])),
        actor_user_id=str(doc["actor_user_id"]),
        occurred_at=domain_utc(doc.get("occurred_at")),
        target_user_id=doc.get("target_user_id"),
        target_resource_id=doc.get("target_resource_id"),
        scope_source=str(doc.get("scope_source") or "verified_membership"),
        correlation_id=doc.get("correlation_id"),
        support_reason=doc.get("support_reason"),
        metadata=meta,
    )


class MongoOrgAuditRepository(OrgAuditRepository):
    """Tenant-isolated persistence adapter for redacted organization audit events."""

    def __init__(self, db: Database[Any]) -> None:
        self._col = db["organization_audit_logs"]

    def append_event(self, event: OrgAuditEvent) -> OrgAuditEvent:
        try:
            self._col.insert_one(_audit_to_doc(event))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return event

    def record_safe(
        self,
        *,
        organization_id: str,
        event_type: OrgAuditEventType,
        actor_user_id: str,
        target_user_id: str | None = None,
        target_resource_id: str | None = None,
        scope_source: str = "verified_membership",
        correlation_id: str | None = None,
        support_reason: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        occurred_at: datetime | None = None,
    ) -> OrgAuditEvent | None:
        """Best-effort redacted audit helper that never propagates non-fatal logging failures."""
        try:
            evt = OrgAuditEvent(
                event_id=f"oae_{uuid.uuid4().hex}",
                organization_id=organization_id,
                event_type=event_type,
                actor_user_id=actor_user_id,
                occurred_at=occurred_at or datetime.now(timezone.utc),
                target_user_id=target_user_id,
                target_resource_id=target_resource_id,
                scope_source=scope_source,
                correlation_id=correlation_id,
                support_reason=support_reason,
                metadata=metadata or {},
            )
            return self.append_event(evt)
        except Exception as exc:  # noqa: BLE001 - intentional fail-safe boundary for non-blocking audit
            logger.warning("Failed writing org audit event (%s): %s", event_type.value, exc)
            return None

    def _build_filter(self, query: OrgAuditQuery) -> dict[str, Any]:
        flt: dict[str, Any] = {"organization_id": query.organization_id}
        if query.event_type is not None:
            flt["event_type"] = query.event_type.value
        if query.actor_user_id is not None:
            flt["actor_user_id"] = query.actor_user_id
        return flt

    def list_events_for_org(self, query: OrgAuditQuery) -> PageResult[OrgAuditEvent]:
        flt = self._build_filter(query)
        total = self._col.count_documents(flt)
        cursor = (
            self._col.find(flt)
            .sort("occurred_at", DESCENDING)
            .skip(query.offset)
            .limit(query.page_size)
        )
        items = tuple(_audit_from_doc(doc) for doc in cursor)
        return PageResult(items=items, total=total, page=query.page, page_size=query.page_size)

    def count_events_for_org(self, organization_id: str) -> int:
        return self._col.count_documents({"organization_id": organization_id.strip()})


class MongoScopedResourceStatsRepository(ScopedResourceStatsRepository):
    """Read-only operational & orphan diagnostic queries across tenant-scoped collections."""

    def __init__(self, db: Database[Any]) -> None:
        self._db = db

    def count_active_workflows_for_org(self, organization_id: str) -> int:
        cleaned = (organization_id or "").strip()
        if not cleaned:
            return 0
        return self._db["tasks"].count_documents(
            {
                "organization_id": cleaned,
                "status": {"$in": list(_ACTIVE_WORKFLOW_TASK_STATUSES)},
            }
        )

    def get_org_usage_counts(self, organization_id: str) -> dict[str, int]:
        cleaned = (organization_id or "").strip()
        if not cleaned:
            return {"active_tasks": 0, "total_tasks": 0, "storage_files": 0}
        return {
            "active_tasks": self.count_active_workflows_for_org(cleaned),
            "total_tasks": self._db["tasks"].count_documents({"organization_id": cleaned}),
            "storage_files": self._db["files"].count_documents({"organization_id": cleaned}),
        }

    def scan_orphans(self) -> OrphanInventoryReport:
        known_org_ids = {
            str(doc["organization_id"])
            for doc in self._db["organizations"].find({}, {"organization_id": 1})
            if doc.get("organization_id")
        }

        def _count_missing_org(col_name: str) -> int:
            missing = 0
            for doc in self._db[col_name].find({"organization_id": {"$nin": [None, ""]}}, {"organization_id": 1}):
                org_id = str(doc.get("organization_id") or "").strip()
                if org_id and org_id not in known_org_ids:
                    missing += 1
            return missing

        ownerless_orgs = 0
        for doc in self._db["organizations"].find(
            {"status": {"$in": ["active", "suspended"]}},
            {"organization_id": 1},
        ):
            org_id = str(doc.get("organization_id") or "").strip()
            active_owners = self._db["organization_members"].count_documents(
                {"organization_id": org_id, "role": "owner", "status": "active"}
            )
            if active_owners < 1:
                ownerless_orgs += 1

        personal_filter = {"$or": [{"organization_id": None}, {"organization_id": {"$exists": False}}]}
        total_personal_tasks = self._db["tasks"].count_documents(personal_filter)
        total_org_tasks = self._db["tasks"].count_documents({"organization_id": {"$nin": [None, ""]}})

        return OrphanInventoryReport(
            missing_org_tasks=_count_missing_org("tasks"),
            missing_org_applications=_count_missing_org("applications"),
            missing_org_files=_count_missing_org("files"),
            missing_org_members=_count_missing_org("organization_members"),
            suspended_ownerless_orgs=ownerless_orgs,
            total_personal_tasks=total_personal_tasks,
            total_org_tasks=total_org_tasks,
        )
