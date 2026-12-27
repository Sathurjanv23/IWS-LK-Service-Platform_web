"""MongoDB-backed TenantProofProvider deriving server-verified TenantContext from live membership."""

from __future__ import annotations

from typing import Optional

from pymongo.database import Database

from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import MongoOrganizationRepository
from app.modules.authorization.scope import TenantContext, TenantProofProvider
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus
from app.modules.organizations.membership import OrganizationMemberEntity
from app.modules.organizations.repositories import MembershipRepository, OrganizationRepository
from app.shared.errors import AuthorizationError


class MongoTenantProofProvider(TenantProofProvider):
    """Derive fail-closed TenantContext strictly from persisted organization and active membership records."""

    def __init__(
        self,
        *,
        org_repo: OrganizationRepository,
        membership_repo: MembershipRepository,
    ) -> None:
        self._org_repo = org_repo
        self._membership_repo = membership_repo

    @classmethod
    def from_database(cls, db: Database) -> MongoTenantProofProvider:
        return cls(
            org_repo=MongoOrganizationRepository(db),
            membership_repo=MongoMembershipRepository(db),
        )

    def resolve_tenant_context(
        self,
        *,
        user_id: str,
        claimed_organization_id: Optional[str] = None,
    ) -> TenantContext:
        cleaned_user = (user_id or "").strip()
        cleaned_org = (claimed_organization_id or "").strip()
        if not cleaned_user or not cleaned_org:
            return TenantContext.unverified(cleaned_org or None)

        org = self._org_repo.get_by_id(cleaned_org)
        if org is None or org.status == OrganizationStatus.ARCHIVED:
            return TenantContext.unverified(cleaned_org)

        member = self._membership_repo.get_by_org_and_user(org.organization_id, cleaned_user)
        if member is None or not member.is_active:
            return TenantContext.unverified(cleaned_org)

        return TenantContext.verified(org.organization_id, source="server_membership")

    def resolve_verified_workspace(
        self,
        *,
        user_id: str,
        claimed_organization_id: str,
        allow_non_active_org: bool = True,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, TenantContext]:
        cleaned_user = (user_id or "").strip()
        cleaned_org = (claimed_organization_id or "").strip()
        if not cleaned_user or not cleaned_org:
            raise AuthorizationError("Authenticated user and organization identifier are required", code="tenant_unverified")

        org = self._org_repo.get_by_id(cleaned_org)
        if org is None:
            raise AuthorizationError("Organization membership could not be verified", code="tenant_unverified")
        if org.status == OrganizationStatus.ARCHIVED:
            raise AuthorizationError("Organization is archived and no longer accessible for active operations", code="organization_archived")

        member = self._membership_repo.get_by_org_and_user(org.organization_id, cleaned_user)
        if member is None or not member.is_active:
            raise AuthorizationError("Cross-tenant or inactive organization membership denied", code="tenant_unverified")

        if not allow_non_active_org:
            org.ensure_active_for_mutation()

        return org, member, TenantContext.verified(org.organization_id, source="server_membership")
