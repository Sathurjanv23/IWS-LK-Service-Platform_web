"""Unit tests for organization settings, entitlement seat rules, zero-billing metering, and export contract."""

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.organizations.entitlements import (
    OrganizationExportSummary,
    OrganizationSettings,
    SeatUsageSummary,
    TenantEntitlement,
    UsageMeterSnapshot,
    WorkspacePlanTier,
    build_usage_meter_snapshot,
    default_entitlement_for_tier,
)
from app.shared.errors import DomainRuleError, ValidationError


def _now() -> datetime:
    return datetime(2026, 12, 26, 10, 0, tzinfo=timezone.utc)


def test_entitlement_tiers_and_zero_billing_guarantee():
    free = default_entitlement_for_tier(WorkspacePlanTier.FREE_FOUNDATION)
    growth = default_entitlement_for_tier("growth")
    ent = default_entitlement_for_tier(WorkspacePlanTier.ENTERPRISE)

    assert free.max_seats == 10
    assert growth.max_seats == 50
    assert ent.max_seats == 500 and ent.custom_rbac_allowed is True
    assert free.billing_side_effects_enabled is False
    assert growth.billing_side_effects_enabled is False
    assert ent.billing_side_effects_enabled is False

    with pytest.raises(DomainRuleError) as billing_err:
        TenantEntitlement(billing_side_effects_enabled=True)  # type: ignore[arg-type]
    assert billing_err.value.code == "billing_side_effects_disallowed"

    with pytest.raises(ValidationError):
        TenantEntitlement(max_seats=0)


def test_seat_count_and_usage_meter_snapshot_enforce_capacity_and_no_billing():
    seats = SeatUsageSummary(active_members=7, pending_invites=2, max_seats=10)
    assert seats.occupied_seats == 9
    assert seats.available_seats == 1
    seats.ensure_seat_available(1)

    with pytest.raises(DomainRuleError) as seat_err:
        seats.ensure_seat_available(2)
    assert seat_err.value.code == "seat_limit_reached"

    snap = build_usage_meter_snapshot(
        organization_id="org-1",
        captured_at=_now(),
        active_seats=7,
        pending_invites=2,
        active_tasks_count=14,
        storage_files_count=6,
    )
    assert snap.billing_triggered is False

    with pytest.raises(DomainRuleError):
        UsageMeterSnapshot(
            organization_id="org-1",
            captured_at=_now(),
            active_seats=1,
            pending_invites=0,
            active_tasks_count=0,
            storage_files_count=0,
            billing_triggered=True,  # type: ignore[arg-type]
        )


def test_organization_settings_localization_and_export_summary_tenant_binding():
    t0 = _now()
    settings = OrganizationSettings(organization_id="org-1", updated_at=t0)
    updated = settings.update(
        default_task_visibility="organization_only",
        default_locale="si",
        audit_retention_days=180,
        allow_external_worker_applications=False,
        now=t0 + timedelta(minutes=5),
    )
    assert updated.default_locale == "si"
    assert updated.default_task_visibility == "organization_only"
    assert updated.version == 2

    with pytest.raises(ValidationError):
        updated.update(default_locale="fr", now=t0)

    with pytest.raises(ValidationError):
        updated.update(audit_retention_days=5, now=t0)

    snap = build_usage_meter_snapshot(
        organization_id="org-1",
        captured_at=t0,
        active_seats=2,
        pending_invites=1,
        active_tasks_count=3,
        storage_files_count=4,
    )
    summary = OrganizationExportSummary(
        organization_id="org-1",
        slug="lanka-ops",
        display_name="Lanka Ops",
        legal_name="Lanka Ops (Pvt) Ltd",
        status="active",
        exported_at=t0,
        requested_by_user_id="user-1",
        member_count=2,
        pending_invite_count=1,
        task_count=3,
        file_count=4,
        settings=updated,
        usage_snapshot=snap,
    )
    assert summary.billing_side_effects is False

    other_settings = OrganizationSettings(organization_id="org-2", updated_at=t0)
    with pytest.raises(DomainRuleError) as mismatch:
        OrganizationExportSummary(
            organization_id="org-1",
            slug="lanka-ops",
            display_name="Lanka Ops",
            legal_name="Lanka Ops (Pvt) Ltd",
            status="active",
            exported_at=t0,
            requested_by_user_id="user-1",
            member_count=2,
            pending_invite_count=1,
            task_count=3,
            file_count=4,
            settings=other_settings,
            usage_snapshot=snap,
        )
    assert mismatch.value.code == "tenant_mismatch"
