"""MongoDB persistence adapters for OrganizationRepository and OrganizationSettingsRepository."""

from __future__ import annotations

import re
from typing import Any

from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.infrastructure.database.repositories.org_codecs import (
    member_from_doc,
    member_to_doc,
    org_from_doc,
    org_to_doc,
    settings_from_doc,
    settings_to_doc,
)
from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import MemberStatus, OrganizationMemberEntity
from app.modules.organizations.repositories import (
    OrganizationListQuery,
    OrganizationRepository,
    OrganizationSettingsRepository,
)
from app.shared.errors import ConflictError, DuplicateResourceError
from app.shared.pagination import PageResult


class MongoOrganizationRepository(OrganizationRepository):
    """MongoDB adapter for organization aggregate persistence and workspace queries."""

    def __init__(self, db: Database[Any]) -> None:
        self._db = db
        self._orgs = db["organizations"]
        self._members = db["organization_members"]
        self._settings = db["organization_settings"]

    def create_with_owner_membership(
        self,
        *,
        organization: OrganizationEntity,
        owner_membership: OrganizationMemberEntity,
        settings: OrganizationSettings,
    ) -> OrganizationEntity:
        try:
            self._orgs.insert_one(org_to_doc(organization))
        except DuplicateKeyError as exc:
            raise DuplicateResourceError(
                f"Organization slug '{organization.slug}' or identifier is already registered",
                code="duplicate_organization",
            ) from exc
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

        try:
            self._settings.insert_one(settings_to_doc(settings))
            self._members.insert_one(member_to_doc(owner_membership))
        except Exception:
            self._orgs.delete_one({"organization_id": organization.organization_id})
            self._settings.delete_one({"organization_id": organization.organization_id})
            self._members.delete_one({"member_id": owner_membership.member_id})
            raise
        return organization

    def get_by_id(self, organization_id: str) -> OrganizationEntity | None:
        cleaned = (organization_id or "").strip()
        if not cleaned:
            return None
        doc = self._orgs.find_one({"organization_id": cleaned})
        return org_from_doc(doc) if doc else None

    def get_by_slug(self, slug: str) -> OrganizationEntity | None:
        cleaned = (slug or "").strip().lower()
        if not cleaned:
            return None
        doc = self._orgs.find_one({"slug": cleaned})
        return org_from_doc(doc) if doc else None

    def update(self, organization: OrganizationEntity, *, expected_version: int) -> OrganizationEntity:
        try:
            updated = self._orgs.find_one_and_update(
                {"organization_id": organization.organization_id, "version": expected_version},
                {"$set": org_to_doc(organization)},
                return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError as exc:
            raise DuplicateResourceError("Organization slug conflict", code="duplicate_organization") from exc
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        if updated is None:
            raise ConflictError(
                f"Concurrent modification detected on organization '{organization.organization_id}'",
                code="org_version_conflict",
            )
        return org_from_doc(updated)

    def _build_org_filter(self, query: OrganizationListQuery, org_ids: list[str] | None = None) -> dict[str, Any]:
        flt: dict[str, Any] = {}
        if org_ids is not None:
            flt["organization_id"] = {"$in": org_ids}
        if query.status is not None:
            flt["status"] = query.status.value
        if query.search:
            escaped = re.escape(query.search)
            flt["$or"] = [
                {"display_name": {"$regex": escaped, "$options": "i"}},
                {"slug": {"$regex": escaped, "$options": "i"}},
            ]
        return flt

    def list_orgs_for_user(
        self,
        user_id: str,
        query: OrganizationListQuery,
    ) -> PageResult[tuple[OrganizationEntity, OrganizationMemberEntity]]:
        cleaned_user = (user_id or "").strip()
        if not cleaned_user:
            return PageResult(items=(), total=0, page=query.page, page_size=query.page_size)
        member_docs = list(
            self._members.find({"user_id": cleaned_user, "status": MemberStatus.ACTIVE.value})
        )
        if not member_docs:
            return PageResult(items=(), total=0, page=query.page, page_size=query.page_size)
        membership_by_org: dict[str, OrganizationMemberEntity] = {}
        for m_doc in member_docs:
            m = member_from_doc(m_doc)
            membership_by_org[m.organization_id] = m

        flt = self._build_org_filter(query, org_ids=list(membership_by_org.keys()))
        total = self._orgs.count_documents(flt)
        cursor = (
            self._orgs.find(flt)
            .sort("updated_at", DESCENDING)
            .skip(query.offset)
            .limit(query.page_size)
        )
        items = []
        for doc in cursor:
            org = org_from_doc(doc)
            member = membership_by_org.get(org.organization_id)
            if member is not None:
                items.append((org, member))
        return PageResult(items=tuple(items), total=total, page=query.page, page_size=query.page_size)

    def list_all(self, query: OrganizationListQuery) -> PageResult[OrganizationEntity]:
        flt = self._build_org_filter(query)
        total = self._orgs.count_documents(flt)
        cursor = (
            self._orgs.find(flt)
            .sort("updated_at", DESCENDING)
            .skip(query.offset)
            .limit(query.page_size)
        )
        items = tuple(org_from_doc(doc) for doc in cursor)
        return PageResult(items=items, total=total, page=query.page, page_size=query.page_size)

    def count_by_status(self) -> dict[str, int]:
        pipeline = [{"$group": {"_id": "$status", "count": {"$sum": 1}}}]
        counts: dict[str, int] = {}
        for row in self._orgs.aggregate(pipeline):
            key = str(row.get("_id") or "unknown")
            counts[key] = int(row.get("count") or 0)
        return counts


class MongoOrganizationSettingsRepository(OrganizationSettingsRepository):
    """MongoDB adapter for tenant settings persistence."""

    def __init__(self, db: Database[Any]) -> None:
        self._col = db["organization_settings"]

    def get_by_org_id(self, organization_id: str) -> OrganizationSettings | None:
        cleaned = (organization_id or "").strip()
        if not cleaned:
            return None
        doc = self._col.find_one({"organization_id": cleaned})
        return settings_from_doc(doc) if doc else None

    def upsert(
        self,
        settings: OrganizationSettings,
        *,
        expected_version: int | None = None,
    ) -> OrganizationSettings:
        payload = settings_to_doc(settings)
        if expected_version is None:
            try:
                saved = self._col.find_one_and_update(
                    {"organization_id": settings.organization_id},
                    {"$set": payload},
                    upsert=True,
                    return_document=ReturnDocument.AFTER,
                )
            except PyMongoError as exc:
                raise translate_mongo_error(exc) from exc
            if saved is None:
                return settings
            return settings_from_doc(saved)

        saved = self._col.find_one_and_update(
            {"organization_id": settings.organization_id, "version": expected_version},
            {"$set": payload},
            return_document=ReturnDocument.AFTER,
        )
        if saved is None:
            raise ConflictError(
                f"Concurrent settings update detected for organization '{settings.organization_id}'",
                code="org_settings_version_conflict",
            )
        return settings_from_doc(saved)
