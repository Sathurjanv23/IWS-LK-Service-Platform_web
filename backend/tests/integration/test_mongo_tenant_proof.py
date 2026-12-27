"""Integration tests for MongoTenantProofProvider fail-closed tenant verification."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import MongoOrganizationRepository
from app.infrastructure.security.tenant_proof import MongoTenantProofProvider
from app.modules.authorization.scope import assert_tenant_access_ready
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.shared.errors import AuthorizationError, DomainRuleError


def _now() -> datetime:
    return datetime(2026, 12, 26, 20, 0, tzinfo=timezone.utc)


def test_mongo_tenant_proof_verifies_active_membership_and_fails_closed_on_spoofing(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    org_repo = MongoOrganizationRepository(isolated_mongo_db)
    mem_repo = MongoMembershipRepository(isolated_mongo_db)
    provider = MongoTenantProofProvider(org_repo=org_repo, membership_repo=mem_repo)
    t0 = _now()

    org = OrganizationEntity(
        organization_id="org-proof-1",
        slug="galle-clean",
        display_name="Galle Clean",
        legal_name="Galle Clean Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="u-owner",
        created_by_user_id="u-owner",
        created_at=t0,
        updated_at=t0,
    )
    owner = OrganizationMemberEntity(
        member_id="m-owner",
        organization_id="org-proof-1",
        user_id="u-owner",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
        join_method=JoinMethod.CREATOR,
    )
    member = OrganizationMemberEntity(
        member_id="m-staff",
        organization_id="org-proof-1",
        user_id="u-staff",
        role=MemberRole.MEMBER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
    )
    org_repo.create_with_owner_membership(
        organization=org,
        owner_membership=owner,
        settings=OrganizationSettings(organization_id="org-proof-1", updated_at=t0),
    )
    mem_repo.add_member(member)

    # Personal mode omits claimed organization
    personal_ctx = provider.resolve_tenant_context(user_id="u-owner", claimed_organization_id=None)
    assert personal_ctx.verified_by_server is False
    assert personal_ctx.organization_id is None

    # Active member resolves server-verified context
    ok_ctx = provider.resolve_tenant_context(user_id="u-staff", claimed_organization_id="org-proof-1")
    assert ok_ctx.verified_by_server is True
    assert ok_ctx.source == "server_membership"
    assert assert_tenant_access_ready(ok_ctx, required_org_id="org-proof-1") == "org-proof-1"

    # Spoofed/non-member or unknown org fails closed
    spoof_ctx = provider.resolve_tenant_context(user_id="u-outsider", claimed_organization_id="org-proof-1")
    assert spoof_ctx.verified_by_server is False
    with pytest.raises(AuthorizationError):
        assert_tenant_access_ready(spoof_ctx, required_org_id="org-proof-1")

    unknown_ctx = provider.resolve_tenant_context(user_id="u-owner", claimed_organization_id="org-does-not-exist")
    assert unknown_ctx.verified_by_server is False
    with pytest.raises(AuthorizationError):
        provider.resolve_verified_workspace(user_id="u-owner", claimed_organization_id="org-does-not-exist")

    # Removed member immediately fails closed
    mem_repo.update_member_with_last_owner_guard(
        member.mark_removed(now=t0 + timedelta(minutes=1)),
        expected_version=1,
        require_other_owner_if_leaving_owner=False,
    )
    revoked_ctx = provider.resolve_tenant_context(user_id="u-staff", claimed_organization_id="org-proof-1")
    assert revoked_ctx.verified_by_server is False

    # Suspended org fails mutation check when allow_non_active_org=False
    org_repo.update(org.suspend(reason="Compliance review", now=t0 + timedelta(minutes=2)), expected_version=1)
    _, _, verified_susp = provider.resolve_verified_workspace(
        user_id="u-owner",
        claimed_organization_id="org-proof-1",
        allow_non_active_org=True,
    )
    assert verified_susp.verified_by_server is True
    with pytest.raises(DomainRuleError):
        provider.resolve_verified_workspace(
            user_id="u-owner",
            claimed_organization_id="org-proof-1",
            allow_non_active_org=False,
        )
