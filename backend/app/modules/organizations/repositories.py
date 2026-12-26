"""Pure repository protocols, bounded pagination queries, and orphan diagnostic contracts for organizations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, parse_organization_status
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.invitations import InvitationStatus, OrganizationInviteEntity
from app.modules.organizations.membership import (
    MemberRole,
    MemberStatus,
    OrganizationMemberEntity,
    parse_member_role,
    parse_member_status,
)
from app.shared.errors import ValidationError
from app.shared.pagination import PageRequest, PageResult


@dataclass(frozen=True)
class OrganizationListQuery:
    """Bounded pagination and status filter for organization queries."""

    page: int = 1
    page_size: int = 20
    status: OrganizationStatus | None = None
    search: str | None = None

    def __post_init__(self) -> None:
        req = PageRequest(page=self.page, page_size=self.page_size, max_page_size=100)
        object.__setattr__(self, "page", req.page)
        object.__setattr__(self, "page_size", req.page_size)
        if self.status is not None and not isinstance(self.status, OrganizationStatus):
            object.__setattr__(self, "status", parse_organization_status(self.status))
        if self.search is not None:
            cleaned = self.search.strip()[:80]
            object.__setattr__(self, "search", cleaned or None)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


@dataclass(frozen=True)
class OrganizationMembershipQuery:
    """Bounded pagination and status/role filter for organization member listings."""

    organization_id: str
    page: int = 1
    page_size: int = 20
    status: MemberStatus | None = MemberStatus.ACTIVE
    role: MemberRole | None = None

    def __post_init__(self) -> None:
        cleaned_org = (self.organization_id or "").strip()
        if not cleaned_org:
            raise ValidationError("organization_id is required")
        object.__setattr__(self, "organization_id", cleaned_org)
        req = PageRequest(page=self.page, page_size=self.page_size, max_page_size=100)
        object.__setattr__(self, "page", req.page)
        object.__setattr__(self, "page_size", req.page_size)
        if self.status is not None and not isinstance(self.status, MemberStatus):
            object.__setattr__(self, "status", parse_member_status(self.status))
        if self.role is not None and not isinstance(self.role, MemberRole):
            object.__setattr__(self, "role", parse_member_role(self.role))

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


@dataclass(frozen=True)
class OrphanInventoryReport:
    """Tenant consistency summary tracking missing organization references without altering legacy rows."""

    missing_org_tasks: int = 0
    missing_org_applications: int = 0
    missing_org_files: int = 0
    missing_org_members: int = 0
    suspended_ownerless_orgs: int = 0
    total_personal_tasks: int = 0
    total_org_tasks: int = 0

    def __post_init__(self) -> None:
        for field_name in (
            "missing_org_tasks",
            "missing_org_applications",
            "missing_org_files",
            "missing_org_members",
            "suspended_ownerless_orgs",
            "total_personal_tasks",
            "total_org_tasks",
        ):
            if getattr(self, field_name) < 0:
                raise ValidationError(f"{field_name} must be non-negative")

    @property
    def total_orphans(self) -> int:
        return (
            self.missing_org_tasks
            + self.missing_org_applications
            + self.missing_org_files
            + self.missing_org_members
            + self.suspended_ownerless_orgs
        )

    @property
    def has_orphans(self) -> bool:
        return self.total_orphans > 0


@runtime_checkable
class OrganizationRepository(Protocol):
    """Persistence port for organization aggregates."""

    def create_with_owner_membership(
        self,
        *,
        organization: OrganizationEntity,
        owner_membership: OrganizationMemberEntity,
        settings: OrganizationSettings,
    ) -> OrganizationEntity: ...

    def get_by_id(self, organization_id: str) -> OrganizationEntity | None: ...

    def get_by_slug(self, slug: str) -> OrganizationEntity | None: ...

    def update(self, organization: OrganizationEntity, *, expected_version: int) -> OrganizationEntity: ...

    def list_orgs_for_user(
        self,
        user_id: str,
        query: OrganizationListQuery,
    ) -> PageResult[tuple[OrganizationEntity, OrganizationMemberEntity]]: ...

    def list_all(self, query: OrganizationListQuery) -> PageResult[OrganizationEntity]: ...

    def count_by_status(self) -> dict[str, int]: ...


@runtime_checkable
class OrganizationSettingsRepository(Protocol):
    """Persistence port for organization workspace settings."""

    def get_by_org_id(self, organization_id: str) -> OrganizationSettings | None: ...

    def upsert(
        self,
        settings: OrganizationSettings,
        *,
        expected_version: int | None = None,
    ) -> OrganizationSettings: ...


@runtime_checkable
class MembershipRepository(Protocol):
    """Persistence port for tenant memberships with atomic owner-invariant locks."""

    def get_member_by_id(self, organization_id: str, member_id: str) -> OrganizationMemberEntity | None: ...

    def get_by_org_and_user(self, organization_id: str, user_id: str) -> OrganizationMemberEntity | None: ...

    def list_by_org(self, query: OrganizationMembershipQuery) -> PageResult[OrganizationMemberEntity]: ...

    def list_all_for_org(
        self,
        organization_id: str,
        *,
        include_removed: bool = False,
    ) -> tuple[OrganizationMemberEntity, ...]: ...

    def list_memberships_for_user(
        self,
        user_id: str,
        *,
        active_only: bool = True,
    ) -> tuple[OrganizationMemberEntity, ...]: ...

    def count_active_members(self, organization_id: str) -> int: ...

    def count_active_owners(self, organization_id: str) -> int: ...

    def add_member(self, member: OrganizationMemberEntity) -> OrganizationMemberEntity: ...

    def update_member_with_last_owner_guard(
        self,
        member: OrganizationMemberEntity,
        *,
        expected_version: int,
        require_other_owner_if_leaving_owner: bool,
    ) -> OrganizationMemberEntity: ...

    def transfer_ownership_atomic(
        self,
        *,
        organization: OrganizationEntity,
        expected_org_version: int,
        prev_owner: OrganizationMemberEntity,
        expected_prev_version: int,
        new_owner: OrganizationMemberEntity,
        expected_new_version: int,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, OrganizationMemberEntity]: ...


@runtime_checkable
class InvitationRepository(Protocol):
    """Persistence port for hashed organization invitations with concurrency-safe state transitions."""

    def create(self, invite: OrganizationInviteEntity) -> OrganizationInviteEntity: ...

    def get_invite_by_id(self, organization_id: str, invite_id: str) -> OrganizationInviteEntity | None: ...

    def get_by_token_hash(self, token_hash: str) -> OrganizationInviteEntity | None: ...

    def list_pending_for_org(
        self,
        organization_id: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[OrganizationInviteEntity]: ...

    def list_pending_for_email(
        self,
        normalized_email: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[OrganizationInviteEntity]: ...

    def count_pending_for_org(self, organization_id: str) -> int: ...

    def save_transition(
        self,
        invite: OrganizationInviteEntity,
        *,
        expected_version: int,
        expected_status: InvitationStatus | None = None,
    ) -> OrganizationInviteEntity: ...


@runtime_checkable
class ScopedResourceStatsRepository(Protocol):
    """Diagnostic & operational read port for tenant workflow guards, metering counts, and orphan checks."""

    def count_active_workflows_for_org(self, organization_id: str) -> int: ...

    def get_org_usage_counts(self, organization_id: str) -> dict[str, int]: ...

    def scan_orphans(self) -> OrphanInventoryReport: ...
