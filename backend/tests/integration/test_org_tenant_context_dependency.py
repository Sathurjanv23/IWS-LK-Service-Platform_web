"""Integration tests for FastAPI tenant context resolution, fail-closed spoofing, and OrganizationSwitchService."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from app.bootstrap.org_providers import (
    VerifiedOrgAccess,
    get_optional_tenant_context,
    require_org_permission,
)
from app.core.settings import build_settings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import MongoOrgAuditRepository
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import MongoOrganizationRepository
from app.modules.authorization import Permission
from app.modules.authorization.scope import TenantContext
from app.modules.organizations.application import OrganizationSwitchService
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.shared.errors import AuthorizationError
from app.utils.auth import get_current_user
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient


def _now() -> datetime:
    return datetime(2026, 12, 26, 21, 0, tzinfo=timezone.utc)


def _seed_workspace(db) -> tuple[OrganizationEntity, OrganizationMemberEntity]:
    ensure_indexes(db)
    t0 = _now()
    org = OrganizationEntity(
        organization_id="org-ctx-1",
        slug="matara-ops",
        display_name="Matara Ops",
        legal_name="Matara Ops Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="u-owner",
        created_by_user_id="u-owner",
        created_at=t0,
        updated_at=t0,
    )
    owner = OrganizationMemberEntity(
        member_id="m-owner",
        organization_id="org-ctx-1",
        user_id="u-owner",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
        join_method=JoinMethod.CREATOR,
    )
    viewer = OrganizationMemberEntity(
        member_id="m-viewer",
        organization_id="org-ctx-1",
        user_id="u-viewer",
        role=MemberRole.VIEWER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
    )
    org_repo = MongoOrganizationRepository(db)
    mem_repo = MongoMembershipRepository(db)
    org_repo.create_with_owner_membership(
        organization=org,
        owner_membership=owner,
        settings=OrganizationSettings(organization_id="org-ctx-1", updated_at=t0),
    )
    mem_repo.add_member(viewer)
    return org, owner


def test_organization_settings_defaults_and_switch_service(isolated_mongo_db) -> None:
    cfg = build_settings({"SECRET_KEY": "test-key-at-least-32-characters-long-here"})
    assert cfg.organizations.invite_ttl_hours == 72
    assert cfg.organizations.invite_max_resends == 5
    assert "org_invite_ttl_hours" in cfg.redacted_summary()

    org, _ = _seed_workspace(isolated_mongo_db)
    svc = OrganizationSwitchService(
        org_repo=MongoOrganizationRepository(isolated_mongo_db),
        membership_repo=MongoMembershipRepository(isolated_mongo_db),
        audit_repo=MongoOrgAuditRepository(isolated_mongo_db),
    )

    personal = svc.switch_workspace(actor_user_id="u-owner", organization_id=None)
    assert personal.mode == "personal" and personal.tenant_context.verified_by_server is False

    switched = svc.switch_workspace(actor_user_id="u-owner", organization_id=org.organization_id)
    assert switched.mode == "organization" and switched.tenant_context.verified_by_server is True
    assert Permission.ORGANIZATION_UPDATE.value in switched.effective_permissions

    with pytest.raises(AuthorizationError):
        svc.switch_workspace(actor_user_id="u-stranger", organization_id=org.organization_id)
    assert MongoOrgAuditRepository(isolated_mongo_db).count_events_for_org(org.organization_id) == 2


def test_fastapi_tenant_context_dependency_preserves_personal_mode_and_blocks_spoofing(isolated_mongo_db) -> None:
    _seed_workspace(isolated_mongo_db)
    active_user = {"_id": "u-viewer", "role": "CLIENT", "status": "Active", "email": "viewer@iws.lk"}

    mini_app = FastAPI()
    mini_app.dependency_overrides[get_db] = lambda: isolated_mongo_db
    mini_app.dependency_overrides[get_current_user] = lambda: active_user

    @mini_app.get("/probe/context")
    def _probe_ctx(ctx: TenantContext = Depends(get_optional_tenant_context)):
        return {
            "org_id": ctx.organization_id,
            "verified": ctx.verified_by_server,
            "source": ctx.source,
        }

    @mini_app.get("/probe/orgs/{org_id}/settings")
    def _probe_read(access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_SETTINGS_READ))):
        return {"org_id": access.organization.organization_id, "role": access.membership.role.value}

    @mini_app.put("/probe/orgs/{org_id}/settings")
    def _probe_write(access: VerifiedOrgAccess = Depends(require_org_permission(Permission.ORGANIZATION_SETTINGS_UPDATE))):
        return {"updated": access.organization.organization_id}

    @mini_app.exception_handler(AuthorizationError)
    async def _authz_handler(_request, exc: AuthorizationError):
        from fastapi.responses import JSONResponse

        return JSONResponse(status_code=403, content={"detail": exc.message, "code": exc.code})

    client = TestClient(mini_app)

    # Personal mode preserves null org without failure
    personal = client.get("/probe/context")
    assert personal.status_code == 200
    assert personal.json() == {"org_id": None, "verified": False, "source": "personal_mode"}

    # Authorized header resolves verified org
    org_res = client.get("/probe/context", headers={"X-Organization-Id": "org-ctx-1"})
    assert org_res.status_code == 200
    assert org_res.json() == {"org_id": "org-ctx-1", "verified": True, "source": "server_membership"}

    # Spoofed/unknown org header fails closed 403
    spoof = client.get("/probe/context", headers={"X-Organization-Id": "org-fake"})
    assert spoof.status_code == 403

    # Viewer can read settings, cannot write settings, and mismatched header fails closed
    assert client.get("/probe/orgs/org-ctx-1/settings").status_code == 200
    assert client.put("/probe/orgs/org-ctx-1/settings").status_code == 403
    assert client.get("/probe/orgs/org-ctx-1/settings", headers={"X-Organization-Id": "org-other"}).status_code == 403
