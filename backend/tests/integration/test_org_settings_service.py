"""Integration tests for OrganizationSettingsService, read-only metering, export policy, and audit isolation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_invitation_repository import MongoInvitationRepository
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import (
    MongoOrganizationRepository,
    MongoOrganizationSettingsRepository,
)
from app.modules.authorization.engine import PolicyPrincipal
from app.modules.organizations.domain import OrganizationType
from app.modules.organizations.lifecycle_service import OrganizationLifecycleService
from app.modules.organizations.membership import MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.settings_service import OrganizationSettingsService
from app.shared.errors import AuthorizationError, DomainRuleError


def _now() -> datetime:
    return datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)


def _setup(db):
    ensure_indexes(db)
    org_repo = MongoOrganizationRepository(db)
    mem_repo = MongoMembershipRepository(db)
    settings_repo = MongoOrganizationSettingsRepository(db)
    invite_repo = MongoInvitationRepository(db)
    stats_repo = MongoScopedResourceStatsRepository(db)
    audit_repo = MongoOrgAuditRepository(db)

    lifecycle = OrganizationLifecycleService(
        org_repo=org_repo,
        membership_repo=mem_repo,
        settings_repo=settings_repo,
        stats_repo=stats_repo,
        audit_repo=audit_repo,
    )
    svc = OrganizationSettingsService(
        org_repo=org_repo,
        membership_repo=mem_repo,
        settings_repo=settings_repo,
        invite_repo=invite_repo,
        stats_repo=stats_repo,
        audit_repo=audit_repo,
    )
    t0 = _now()
    owner_p = PolicyPrincipal.from_legacy_user(user_id="u-owner", role="BUSINESS")
    view = lifecycle.create_organization(
        principal=owner_p,
        display_name="Jaffna Logistics",
        org_type=OrganizationType.ENTERPRISE,
        now=t0,
    )
    org_id = view.organization.organization_id
    mem_repo.add_member(
        OrganizationMemberEntity(
            member_id="mem-viewer",
            organization_id=org_id,
            user_id="u-viewer",
            role=MemberRole.VIEWER,
            status=MemberStatus.ACTIVE,
            joined_at=t0,
            updated_at=t0,
        )
    )
    return svc, org_id, owner_p


def test_settings_entitlements_zero_billing_metering_export_and_audit_reads(isolated_mongo_db) -> None:
    svc, org_id, owner_p = _setup(isolated_mongo_db)
    viewer_p = PolicyPrincipal.from_legacy_user(user_id="u-viewer", role="CLIENT")
    t0 = _now()

    # Viewer can read settings and entitlement overview, but cannot mutate settings, export, or read org audit logs
    assert svc.get_settings(principal=viewer_p, organization_id=org_id, now=t0).default_locale == "en"
    with pytest.raises(AuthorizationError):
        svc.update_settings(principal=viewer_p, organization_id=org_id, default_locale="ta", now=t0)
    with pytest.raises(AuthorizationError):
        svc.generate_export_summary(principal=viewer_p, organization_id=org_id, now=t0)
    with pytest.raises(AuthorizationError):
        svc.list_audit_logs(principal=viewer_p, organization_id=org_id, now=t0)

    # Enterprise org resolves non-billing enterprise entitlement contract
    isolated_mongo_db["tasks"].insert_one({"task_id": "t-org-1", "organization_id": org_id, "status": "OPEN"})
    overview = svc.get_entitlement_and_usage(principal=viewer_p, organization_id=org_id, now=t0)
    assert overview.entitlement.max_seats == 500
    assert overview.entitlement.billing_side_effects_enabled is False
    assert overview.seats.occupied_seats == 2
    assert overview.usage.active_tasks_count == 1
    assert overview.usage.billing_triggered is False

    # Owner exports metadata cleanly
    export_summary = svc.generate_export_summary(principal=owner_p, organization_id=org_id, now=t0 + timedelta(minutes=1))
    assert export_summary.task_count == 1
    assert export_summary.member_count == 2
    assert export_summary.billing_side_effects is False

    # Owner disables data export -> subsequent export attempt blocked safely
    updated = svc.update_settings(
        principal=owner_p,
        organization_id=org_id,
        default_locale="si",
        data_export_enabled=False,
        now=t0 + timedelta(minutes=2),
    )
    assert updated.default_locale == "si" and updated.version == 2
    with pytest.raises(DomainRuleError) as exp_err:
        svc.generate_export_summary(principal=owner_p, organization_id=org_id, now=t0 + timedelta(minutes=3))
    assert exp_err.value.code == "org_export_disabled"

    # Owner sees redacted audit trail scoped strictly to org_id
    logs = svc.list_audit_logs(principal=owner_p, organization_id=org_id, now=t0 + timedelta(minutes=4))
    assert logs.total >= 3
    assert all(evt.organization_id == org_id for evt in logs.items)
