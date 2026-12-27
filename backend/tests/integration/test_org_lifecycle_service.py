"""Integration tests for OrganizationLifecycleService creation, authorization, workflow guards, and retention."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import (
    MongoOrganizationRepository,
    MongoOrganizationSettingsRepository,
)
from app.modules.authorization import Permission
from app.modules.authorization.engine import ExplicitGrantRule, GrantEffect, PolicyPrincipal
from app.modules.authorization.scope import GrantScope, ScopeType
from app.modules.organizations.domain import OrganizationStatus, OrganizationType
from app.modules.organizations.lifecycle_service import OrganizationLifecycleService
from app.modules.organizations.membership import MemberRole
from app.shared.errors import AuthorizationError, DomainRuleError, DuplicateResourceError


def _now() -> datetime:
    return datetime(2026, 12, 27, 9, 30, tzinfo=timezone.utc)


def _service(db) -> OrganizationLifecycleService:
    ensure_indexes(db)
    return OrganizationLifecycleService(
        org_repo=MongoOrganizationRepository(db),
        membership_repo=MongoMembershipRepository(db),
        settings_repo=MongoOrganizationSettingsRepository(db),
        stats_repo=MongoScopedResourceStatsRepository(db),
        audit_repo=MongoOrgAuditRepository(db),
    )


def test_create_organization_authorizes_principal_and_rejects_suspended_or_denied(isolated_mongo_db) -> None:
    svc = _service(isolated_mongo_db)
    t0 = _now()

    biz = PolicyPrincipal.from_legacy_user(user_id="u-biz", role="BUSINESS")
    created = svc.create_organization(
        principal=biz,
        display_name="Lanka Facility Group",
        legal_name="Lanka Facility Group (Pvt) Ltd",
        org_type=OrganizationType.ENTERPRISE,
        default_locale="si",
        now=t0,
    )
    assert created.organization.slug == "lanka-facility-group"
    assert created.organization.legal_name == "Lanka Facility Group (Pvt) Ltd"
    assert created.membership is not None and created.membership.role == MemberRole.OWNER
    assert created.settings.default_locale == "si"

    # Duplicate slug conflict rejected cleanly
    with pytest.raises(DuplicateResourceError):
        svc.create_organization(
            principal=biz,
            display_name="Lanka Facility Group",
            now=t0 + timedelta(minutes=1),
        )

    # Suspended platform user or explicit DENY cannot create orgs
    suspended_user = PolicyPrincipal.from_legacy_user(user_id="u-susp", role="CLIENT", account_status="Suspended")
    with pytest.raises(AuthorizationError):
        svc.create_organization(principal=suspended_user, display_name="Blocked Org", now=t0)

    denied_creator = PolicyPrincipal.from_legacy_user(
        user_id="u-denied",
        role="CLIENT",
        explicit_grants=(
            ExplicitGrantRule(
                grant_id="deny-org-create",
                effect=GrantEffect.DENY,
                permissions=frozenset({Permission.ORGANIZATION_CREATE}),
                scope=GrantScope(ScopeType.PLATFORM, "*"),
            ),
        ),
    )
    with pytest.raises(AuthorizationError):
        svc.create_organization(principal=denied_creator, display_name="Denied Org", now=t0)


def test_lifecycle_suspend_reactivate_active_workflow_block_and_retention(isolated_mongo_db) -> None:
    svc = _service(isolated_mongo_db)
    t0 = _now()
    owner = PolicyPrincipal.from_legacy_user(user_id="u-owner", role="CLIENT")
    outsider = PolicyPrincipal.from_legacy_user(user_id="u-stranger", role="CLIENT")
    ops_admin = PolicyPrincipal.from_legacy_user(user_id="u-ops", role="ADMIN")

    view = svc.create_organization(principal=owner, display_name="Ceylon Solar", now=t0)
    org_id = view.organization.organization_id

    # Outsider denied update & lifecycle mutations
    with pytest.raises(AuthorizationError):
        svc.update_organization_profile(principal=outsider, organization_id=org_id, display_name="Hijack", now=t0)

    # Profile update succeeds while active
    updated = svc.update_organization_profile(
        principal=owner,
        organization_id=org_id,
        display_name="Ceylon Solar Holdings",
        now=t0 + timedelta(minutes=5),
    )
    assert updated.display_name == "Ceylon Solar Holdings" and updated.version == 2

    # Platform operations admin can suspend via allow_platform_admin=True and owner can reactivate
    suspended = svc.suspend_organization(
        principal=ops_admin,
        organization_id=org_id,
        reason="Compliance documentation review",
        allow_platform_admin=True,
        now=t0 + timedelta(minutes=10),
    )
    assert suspended.status == OrganizationStatus.SUSPENDED

    with pytest.raises(AuthorizationError):
        svc.update_organization_profile(principal=owner, organization_id=org_id, display_name="While Suspended", now=t0)

    reactivated = svc.reactivate_organization(
        principal=owner,
        organization_id=org_id,
        now=t0 + timedelta(minutes=15),
    )
    assert reactivated.status == OrganizationStatus.ACTIVE

    # Active open task blocks deletion and archive (Seed 060)
    isolated_mongo_db["tasks"].insert_one(
        {"task_id": "t-org-pending", "organization_id": org_id, "status": "PENDING_APPROVAL"}
    )
    with pytest.raises(DomainRuleError) as blocked_err:
        svc.request_deletion(principal=owner, organization_id=org_id, now=t0 + timedelta(minutes=20))
    assert blocked_err.value.code == "active_org_workflows_present"

    with pytest.raises(DomainRuleError):
        svc.archive_organization(principal=owner, organization_id=org_id, now=t0 + timedelta(minutes=20))

    # Completing workflow enables safe retention deletion request and archive
    isolated_mongo_db["tasks"].update_one({"task_id": "t-org-pending"}, {"$set": {"status": "COMPLETED"}})
    pending_del = svc.request_deletion(
        principal=owner,
        organization_id=org_id,
        retention_days=45,
        now=t0 + timedelta(minutes=25),
    )
    assert pending_del.status == OrganizationStatus.DELETION_PENDING
    assert pending_del.retention_until == t0 + timedelta(minutes=25, days=45)

    archived = svc.archive_organization(principal=owner, organization_id=org_id, now=t0 + timedelta(minutes=30))
    assert archived.status == OrganizationStatus.ARCHIVED
    assert MongoOrgAuditRepository(isolated_mongo_db).count_events_for_org(org_id) == 6
