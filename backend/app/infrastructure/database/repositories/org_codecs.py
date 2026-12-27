"""Shared MongoDB document mappers and UTC conversion helpers for organization repositories."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping

from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity


def mongo_utc(dt: datetime) -> datetime:
    """Convert aware/naive datetime to naive UTC for PyMongo/mongomock storage parity."""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def mongo_utc_opt(dt: datetime | None) -> datetime | None:
    return mongo_utc(dt) if dt is not None else None


def domain_utc(value: Any, *, fallback: datetime | None = None) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if fallback is not None:
        return fallback
    return datetime.now(timezone.utc)


def domain_utc_opt(value: Any) -> datetime | None:
    return domain_utc(value) if isinstance(value, datetime) else None


def org_to_doc(entity: OrganizationEntity) -> dict[str, Any]:
    return {
        "organization_id": entity.organization_id,
        "slug": entity.slug,
        "display_name": entity.display_name,
        "legal_name": entity.legal_name,
        "org_type": entity.org_type.value,
        "status": entity.status.value,
        "owner_user_id": entity.owner_user_id,
        "created_by_user_id": entity.created_by_user_id,
        "created_at": mongo_utc(entity.created_at),
        "updated_at": mongo_utc(entity.updated_at),
        "version": entity.version,
        "suspended_at": mongo_utc_opt(entity.suspended_at),
        "suspension_reason": entity.suspension_reason,
        "archived_at": mongo_utc_opt(entity.archived_at),
        "deletion_requested_at": mongo_utc_opt(entity.deletion_requested_at),
        "retention_until": mongo_utc_opt(entity.retention_until),
        "contact_email": entity.contact_email,
        "country_code": entity.country_code,
    }


def org_from_doc(doc: Mapping[str, Any]) -> OrganizationEntity:
    created_at = domain_utc(doc.get("created_at"))
    updated_at = domain_utc(doc.get("updated_at"), fallback=created_at)
    return OrganizationEntity(
        organization_id=str(doc["organization_id"]),
        slug=str(doc["slug"]),
        display_name=str(doc["display_name"]),
        legal_name=str(doc.get("legal_name") or doc["display_name"]),
        org_type=OrganizationType(str(doc.get("org_type") or OrganizationType.SMB.value)),
        status=OrganizationStatus(str(doc.get("status") or OrganizationStatus.ACTIVE.value)),
        owner_user_id=str(doc["owner_user_id"]),
        created_by_user_id=str(doc.get("created_by_user_id") or doc["owner_user_id"]),
        created_at=created_at,
        updated_at=updated_at,
        version=int(doc.get("version") or 1),
        suspended_at=domain_utc_opt(doc.get("suspended_at")),
        suspension_reason=doc.get("suspension_reason"),
        archived_at=domain_utc_opt(doc.get("archived_at")),
        deletion_requested_at=domain_utc_opt(doc.get("deletion_requested_at")),
        retention_until=domain_utc_opt(doc.get("retention_until")),
        contact_email=doc.get("contact_email"),
        country_code=str(doc.get("country_code") or "LK"),
    )


def settings_to_doc(settings: OrganizationSettings) -> dict[str, Any]:
    return {
        "organization_id": settings.organization_id,
        "updated_at": mongo_utc(settings.updated_at),
        "default_task_visibility": settings.default_task_visibility,
        "allow_external_worker_applications": settings.allow_external_worker_applications,
        "require_member_invite_approval": settings.require_member_invite_approval,
        "default_locale": settings.default_locale,
        "audit_retention_days": settings.audit_retention_days,
        "data_export_enabled": settings.data_export_enabled,
        "version": settings.version,
    }


def settings_from_doc(doc: Mapping[str, Any]) -> OrganizationSettings:
    return OrganizationSettings(
        organization_id=str(doc["organization_id"]),
        updated_at=domain_utc(doc.get("updated_at")),
        default_task_visibility=str(doc.get("default_task_visibility") or "marketplace_public"),
        allow_external_worker_applications=bool(doc.get("allow_external_worker_applications", True)),
        require_member_invite_approval=bool(doc.get("require_member_invite_approval", True)),
        default_locale=str(doc.get("default_locale") or "en"),
        audit_retention_days=int(doc.get("audit_retention_days") or 90),
        data_export_enabled=bool(doc.get("data_export_enabled", True)),
        version=int(doc.get("version") or 1),
    )


def member_to_doc(member: OrganizationMemberEntity) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "member_id": member.member_id,
        "organization_id": member.organization_id,
        "user_id": member.user_id,
        "role": member.role.value,
        "status": member.status.value,
        "joined_at": mongo_utc(member.joined_at),
        "updated_at": mongo_utc(member.updated_at),
        "join_method": member.join_method.value,
        "invited_by_user_id": member.invited_by_user_id,
        "removed_at": mongo_utc_opt(member.removed_at),
        "version": member.version,
    }
    if member.status != MemberStatus.REMOVED:
        doc["active_member_key"] = f"{member.organization_id}|{member.user_id}"
    return doc


def member_from_doc(doc: Mapping[str, Any]) -> OrganizationMemberEntity:
    joined_at = domain_utc(doc.get("joined_at"))
    updated_at = domain_utc(doc.get("updated_at"), fallback=joined_at)
    return OrganizationMemberEntity(
        member_id=str(doc["member_id"]),
        organization_id=str(doc["organization_id"]),
        user_id=str(doc["user_id"]),
        role=MemberRole(str(doc["role"])),
        status=MemberStatus(str(doc["status"])),
        joined_at=joined_at,
        updated_at=updated_at,
        join_method=JoinMethod(str(doc.get("join_method") or JoinMethod.INVITATION.value)),
        invited_by_user_id=doc.get("invited_by_user_id"),
        removed_at=domain_utc_opt(doc.get("removed_at")),
        version=int(doc.get("version") or 1),
    )
