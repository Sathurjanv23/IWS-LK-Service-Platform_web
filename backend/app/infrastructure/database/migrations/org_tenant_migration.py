"""Additive FEAT-006 multi-tenant migration, idempotent seeder, orphan inventory, and safe rollback."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database

from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_codecs import mongo_utc
from app.infrastructure.database.repositories.org_repository import MongoOrganizationRepository
from app.modules.organizations.audit import OrgAuditEventType
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType, derive_org_slug
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.repositories import OrphanInventoryReport

_MIGRATION_MARKER = "feat_006_v1"
_MIGRATION_META_KEY = "feat_006_tenant_foundation"
_SEED_ORG_SOURCE = "feat_006_idempotent_seed"


@dataclass(frozen=True)
class TenantMigrationReport:
    """Summary of additive tenant migration inventory and writes."""

    dry_run: bool
    indexes_verified: bool
    scanned_users: int
    scanned_tasks: int
    tagged_personal_tasks: int
    tagged_personal_applications: int
    tagged_personal_files: int
    orphan_report: OrphanInventoryReport
    seeded_organization_id: str | None = None
    seeded_created: bool = False


@dataclass(frozen=True)
class TenantRollbackReport:
    """Summary of non-destructive FEAT-006 migration marker and seed cleanup."""

    dry_run: bool
    untagged_tasks: int
    untagged_applications: int
    untagged_files: int
    removed_seed_orgs: int


@dataclass(frozen=True)
class IdempotentOrgSeedResult:
    """Outcome of idempotent organization + owner membership seeding."""

    organization: OrganizationEntity
    created: bool


def seed_idempotent_organization(
    db: Database[Any],
    *,
    slug: str,
    display_name: str,
    legal_name: str | None = None,
    org_type: OrganizationType | str = OrganizationType.SMB,
    owner_user_id: str,
    actor_id: str = "system:org_seed",
    dry_run: bool = False,
    now: datetime | None = None,
) -> IdempotentOrgSeedResult:
    """Ensure a deterministic seed organization, owner membership, and default settings exist cleanly."""
    ts = now or datetime.now(timezone.utc)
    normalized_slug = derive_org_slug(display_name, explicit_slug=slug)
    org_repo = MongoOrganizationRepository(db)
    existing = org_repo.get_by_slug(normalized_slug)
    if existing is not None:
        return IdempotentOrgSeedResult(organization=existing, created=False)

    org_id = f"org_seed_{uuid.uuid5(uuid.NAMESPACE_DNS, normalized_slug).hex[:12]}"
    member_id = f"mem_seed_{uuid.uuid5(uuid.NAMESPACE_DNS, f'{org_id}:{owner_user_id}').hex[:12]}"
    entity = OrganizationEntity(
        organization_id=org_id,
        slug=normalized_slug,
        display_name=display_name,
        legal_name=legal_name or display_name,
        org_type=org_type if isinstance(org_type, OrganizationType) else OrganizationType(str(org_type).strip().lower()),
        status=OrganizationStatus.ACTIVE,
        owner_user_id=owner_user_id,
        created_by_user_id=owner_user_id,
        created_at=ts,
        updated_at=ts,
    )
    if dry_run:
        return IdempotentOrgSeedResult(organization=entity, created=True)

    owner_member = OrganizationMemberEntity(
        member_id=member_id,
        organization_id=org_id,
        user_id=owner_user_id,
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=ts,
        updated_at=ts,
        join_method=JoinMethod.CREATOR,
    )
    settings = OrganizationSettings(organization_id=org_id, updated_at=ts)
    created = org_repo.create_with_owner_membership(
        organization=entity,
        owner_membership=owner_member,
        settings=settings,
    )
    db["organizations"].update_one(
        {"organization_id": org_id},
        {"$set": {"seed_source": _SEED_ORG_SOURCE}},
    )
    MongoOrgAuditRepository(db).record_safe(
        organization_id=org_id,
        event_type=OrgAuditEventType.TENANT_CREATED,
        actor_user_id=actor_id,
        target_user_id=owner_user_id,
        target_resource_id=org_id,
        scope_source="migration_seed",
        metadata={"slug": normalized_slug},
        occurred_at=ts,
    )
    return IdempotentOrgSeedResult(organization=created, created=True)


def run_org_tenant_migration(
    db: Database[Any],
    *,
    dry_run: bool = False,
    seed_owner_user_id: str | None = None,
    seed_slug: str = "iws-default-business",
    seed_display_name: str = "IWS Demo Workspace",
    actor_id: str = "system:migrate_org_tenants",
    now: datetime | None = None,
) -> TenantMigrationReport:
    """
    Execute non-destructive additive tenant migration while keeping all personal users/tasks functional.

    Marks un-scoped tasks/applications/files missing ``organization_id`` with ``organization_id: None``
    and ``tenant_migration_marker`` so rollback can reverse tags cleanly without data loss.
    """
    ts = now or datetime.now(timezone.utc)
    if not dry_run:
        ensure_indexes(db)

    missing_org_flt = {"organization_id": {"$exists": False}}
    scanned_users = db["users"].count_documents({})
    scanned_tasks = db["tasks"].count_documents({})

    planned_tasks = db["tasks"].count_documents(missing_org_flt)
    planned_apps = db["applications"].count_documents(missing_org_flt)
    planned_files = db["files"].count_documents(missing_org_flt)

    tagged_tasks = planned_tasks
    tagged_apps = planned_apps
    tagged_files = planned_files

    if not dry_run:
        update_doc = {
            "$set": {
                "organization_id": None,
                "tenant_migration_marker": _MIGRATION_MARKER,
                "tenant_migrated_at": mongo_utc(ts),
            }
        }
        tagged_tasks = int(db["tasks"].update_many(missing_org_flt, update_doc).modified_count)
        tagged_apps = int(db["applications"].update_many(missing_org_flt, update_doc).modified_count)
        tagged_files = int(db["files"].update_many(missing_org_flt, update_doc).modified_count)

    seeded_org_id: str | None = None
    seeded_created = False
    if seed_owner_user_id and seed_owner_user_id.strip():
        seed_result = seed_idempotent_organization(
            db,
            slug=seed_slug,
            display_name=seed_display_name,
            owner_user_id=seed_owner_user_id.strip(),
            actor_id=actor_id,
            dry_run=dry_run,
            now=ts,
        )
        seeded_org_id = seed_result.organization.organization_id
        seeded_created = seed_result.created

    orphan_report = MongoScopedResourceStatsRepository(db).scan_orphans()

    if not dry_run:
        db["org_migration_meta"].update_one(
            {"meta_key": _MIGRATION_META_KEY},
            {
                "$set": {
                    "meta_key": _MIGRATION_META_KEY,
                    "schema_version": 1,
                    "last_executed_at": mongo_utc(ts),
                    "actor_id": actor_id,
                    "total_orphans": orphan_report.total_orphans,
                }
            },
            upsert=True,
        )

    return TenantMigrationReport(
        dry_run=dry_run,
        indexes_verified=not dry_run,
        scanned_users=scanned_users,
        scanned_tasks=scanned_tasks,
        tagged_personal_tasks=tagged_tasks,
        tagged_personal_applications=tagged_apps,
        tagged_personal_files=tagged_files,
        orphan_report=orphan_report,
        seeded_organization_id=seeded_org_id,
        seeded_created=seeded_created,
    )


def rollback_org_tenant_migration(
    db: Database[Any],
    *,
    dry_run: bool = False,
) -> TenantRollbackReport:
    """Safely revert additive migration markers and migration seeds without altering user or task content."""
    marker_flt = {"tenant_migration_marker": _MIGRATION_MARKER}
    seed_org_docs = list(db["organizations"].find({"seed_source": _SEED_ORG_SOURCE}, {"organization_id": 1}))
    seed_org_ids = [str(d["organization_id"]) for d in seed_org_docs if d.get("organization_id")]

    if dry_run:
        return TenantRollbackReport(
            dry_run=True,
            untagged_tasks=db["tasks"].count_documents(marker_flt),
            untagged_applications=db["applications"].count_documents(marker_flt),
            untagged_files=db["files"].count_documents(marker_flt),
            removed_seed_orgs=len(seed_org_ids),
        )

    unset_op = {
        "$unset": {
            "organization_id": "",
            "tenant_migration_marker": "",
            "tenant_migrated_at": "",
        }
    }
    untagged_tasks = int(db["tasks"].update_many(marker_flt, unset_op).modified_count)
    untagged_apps = int(db["applications"].update_many(marker_flt, unset_op).modified_count)
    untagged_files = int(db["files"].update_many(marker_flt, unset_op).modified_count)

    removed_seed_orgs = 0
    if seed_org_ids:
        org_flt = {"organization_id": {"$in": seed_org_ids}}
        db["organization_members"].delete_many(org_flt)
        db["organization_settings"].delete_many(org_flt)
        db["organization_invitations"].delete_many(org_flt)
        db["organization_audit_logs"].delete_many(org_flt)
        removed_seed_orgs = int(db["organizations"].delete_many(org_flt).deleted_count)

    db["org_migration_meta"].delete_many({"meta_key": _MIGRATION_META_KEY})
    return TenantRollbackReport(
        dry_run=False,
        untagged_tasks=untagged_tasks,
        untagged_applications=untagged_apps,
        untagged_files=untagged_files,
        removed_seed_orgs=removed_seed_orgs,
    )
