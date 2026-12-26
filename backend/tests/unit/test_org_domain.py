"""Unit tests for pure organizations domain model, slug/name validation, and lifecycle state machine."""

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.organizations.domain import (
    RESERVED_ORG_SLUGS,
    OrganizationEntity,
    OrganizationStatus,
    OrganizationType,
    derive_org_slug,
    normalize_display_name,
    normalize_legal_name,
    normalize_org_slug,
)
from app.shared.errors import DomainRuleError, InvalidStateTransitionError, ValidationError


def _now() -> datetime:
    return datetime(2026, 12, 26, 9, 0, tzinfo=timezone.utc)


def _sample_org(**overrides) -> OrganizationEntity:
    ts = _now()
    defaults = dict(
        organization_id="org-001",
        slug="colombo-builders",
        display_name="Colombo Builders",
        legal_name="Colombo Builders (Pvt) Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="user-owner-1",
        created_by_user_id="user-owner-1",
        created_at=ts,
        updated_at=ts,
    )
    defaults.update(overrides)
    return OrganizationEntity(**defaults)


def test_slug_normalization_and_reserved_slugs():
    assert normalize_org_slug("  Ceylon-Tech-01  ") == "ceylon-tech-01"
    assert derive_org_slug("Lanka Clean Services Pvt!") == "lanka-clean-services-pvt"
    assert derive_org_slug("Ignored Display", explicit_slug="custom-tenant-99") == "custom-tenant-99"

    for reserved in ("admin", "personal", "organizations", "api", "v1", "www"):
        assert reserved in RESERVED_ORG_SLUGS
        with pytest.raises(ValidationError):
            normalize_org_slug(reserved)

    for bad in ("ab", "-starts-with-hyphen", "ends-with-hyphen-", "double--hyphen", "has space", "a" * 64):
        with pytest.raises(ValidationError):
            normalize_org_slug(bad)


def test_legal_and_display_name_separation_and_control_char_stripping():
    assert normalize_display_name("  Kandy\r\nSolar   Works ") == "Kandy Solar Works"
    assert normalize_legal_name("Kandy Solar Works PLC") == "Kandy Solar Works PLC"
    assert normalize_legal_name(None, fallback_display_name="Fallback Co") == "Fallback Co"

    org = _sample_org(display_name="Peak Care", legal_name="Peak Facility Management (Pvt) Ltd")
    assert org.display_name == "Peak Care"
    assert org.legal_name == "Peak Facility Management (Pvt) Ltd"
    assert org.display_name != org.legal_name

    with pytest.raises(ValidationError):
        normalize_display_name("X")


def test_lifecycle_transitions_and_active_workflow_guards():
    t0 = _now()
    t1 = t0 + timedelta(hours=1)
    org = _sample_org()

    suspended = org.suspend(reason="Compliance check pending verification", now=t1)
    assert suspended.status == OrganizationStatus.SUSPENDED
    assert suspended.version == 2
    assert suspended.suspended_at == t1

    with pytest.raises(DomainRuleError):
        suspended.update_profile(display_name="Blocked Edit", now=t1)

    with pytest.raises(DomainRuleError):
        suspended.transfer_owner(new_owner_user_id="user-2", now=t1)

    reactivated = suspended.reactivate(now=t1 + timedelta(minutes=10))
    assert reactivated.status == OrganizationStatus.ACTIVE
    assert reactivated.suspended_at is None
    assert reactivated.suspension_reason is None

    with pytest.raises(DomainRuleError) as exc_info:
        reactivated.request_deletion(now=t1, active_workflow_count=2)
    assert exc_info.value.code == "active_org_workflows_present"

    with pytest.raises(DomainRuleError):
        reactivated.archive(now=t1, active_workflow_count=1)

    pending_delete = reactivated.request_deletion(now=t1, active_workflow_count=0, retention_days=30)
    assert pending_delete.status == OrganizationStatus.DELETION_PENDING
    assert pending_delete.retention_until == t1 + timedelta(days=30)

    archived = pending_delete.archive(now=t1 + timedelta(days=30), active_workflow_count=0)
    assert archived.status == OrganizationStatus.ARCHIVED
    with pytest.raises(InvalidStateTransitionError):
        archived.reactivate(now=t1 + timedelta(days=31))


def test_owner_transfer_and_profile_update_invariants():
    t1 = _now() + timedelta(minutes=5)
    org = _sample_org()

    with pytest.raises(DomainRuleError) as same_err:
        org.transfer_owner(new_owner_user_id="user-owner-1", now=t1)
    assert same_err.value.code == "same_org_owner"

    transferred = org.transfer_owner(new_owner_user_id="user-owner-2", now=t1)
    assert transferred.owner_user_id == "user-owner-2"
    assert transferred.version == 2

    updated = transferred.update_profile(
        display_name="Colombo Builders Group",
        org_type="enterprise",
        contact_email="Ops@ColomboBuilders.lk",
        country_code="lk",
        now=t1 + timedelta(minutes=1),
    )
    assert updated.org_type == OrganizationType.ENTERPRISE
    assert updated.legal_name == "Colombo Builders (Pvt) Ltd"
    assert updated.contact_email == "ops@colombobuilders.lk"
    assert updated.country_code == "LK"
    assert updated.version == 3
