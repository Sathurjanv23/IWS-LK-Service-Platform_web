"""Unit tests for ScopeType validation and fail-closed TenantContext guards."""

import pytest
from app.modules.authorization import (
    GrantScope,
    ScopeType,
    TenantContext,
    TenantProofProvider,
    assert_tenant_access_ready,
)
from app.shared.errors import AuthorizationError, ValidationError


@pytest.mark.unit
def test_grant_scope_validation_and_matching_isolation():
    plat = GrantScope(ScopeType.PLATFORM)
    assert plat.scope_id == "*"
    assert plat.matches(GrantScope(ScopeType.PLATFORM)) is True

    org_a = GrantScope(ScopeType.ORGANIZATION, "org-alpha")
    org_b = GrantScope(ScopeType.ORGANIZATION, "org-beta")
    assert org_a.matches(GrantScope(ScopeType.ORGANIZATION, "org-alpha")) is True
    assert org_a.matches(org_b) is False
    assert plat.matches(org_a) is False

    with pytest.raises(ValidationError):
        GrantScope(ScopeType.PLATFORM, "org-alpha")
    with pytest.raises(ValidationError):
        GrantScope(ScopeType.ORGANIZATION, "*")
    with pytest.raises(ValidationError):
        GrantScope(ScopeType.ORGANIZATION, "  ")
    with pytest.raises(ValidationError):
        GrantScope(ScopeType.RESOURCE, "")


@pytest.mark.unit
def test_tenant_context_fails_closed_without_server_verification():
    with pytest.raises(AuthorizationError):
        assert_tenant_access_ready(None)

    spoofed = TenantContext.unverified("org-victim")
    assert spoofed.verified_by_server is False
    with pytest.raises(AuthorizationError):
        assert_tenant_access_ready(spoofed, required_org_id="org-victim")

    # Even manual instantiation cannot claim proof without verified_by_server=True
    unproven = TenantContext(organization_id="org-1", verified_by_server=False)
    with pytest.raises(AuthorizationError):
        assert_tenant_access_ready(unproven, required_org_id="org-1")

    verified = TenantContext.verified("org-alpha")
    assert assert_tenant_access_ready(verified, required_org_id="org-alpha") == "org-alpha"
    with pytest.raises(AuthorizationError):
        assert_tenant_access_ready(verified, required_org_id="org-beta")


@pytest.mark.unit
def test_tenant_proof_provider_protocol_is_runtime_checkable():
    class StubProofProvider:
        def resolve_tenant_context(self, *, user_id: str, claimed_organization_id=None):
            return TenantContext.unverified(claimed_organization_id)

    assert isinstance(StubProofProvider(), TenantProofProvider)
