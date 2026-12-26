"""Pure organization membership aggregate, role bindings, owner transfer, and last-owner protection."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
from typing import Sequence

from app.modules.organizations.domain import OrganizationEntity
from app.shared.errors import (
    AuthorizationError,
    DomainRuleError,
    DuplicateResourceError,
    InvalidStateTransitionError,
    ValidationError,
)


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class MemberRole(str, Enum):
    """Canonical intra-tenant organization roles."""

    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


MEMBER_ROLE_RANK: dict[MemberRole, int] = {
    MemberRole.VIEWER: 1,
    MemberRole.MEMBER: 2,
    MemberRole.ADMIN: 3,
    MemberRole.OWNER: 4,
}


class MemberStatus(str, Enum):
    """Organization member lifecycle states."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    REMOVED = "removed"


class JoinMethod(str, Enum):
    """How a membership row was established."""

    CREATOR = "creator"
    INVITATION = "invitation"
    OWNER_TRANSFER = "owner_transfer"


def parse_member_role(raw_role: MemberRole | str) -> MemberRole:
    if isinstance(raw_role, MemberRole):
        return raw_role
    normalized = (str(raw_role) or "").strip().lower()
    try:
        return MemberRole(normalized)
    except ValueError as exc:
        raise ValidationError(f"Unsupported organization member role '{raw_role}'") from exc


def parse_member_status(raw_status: MemberStatus | str) -> MemberStatus:
    if isinstance(raw_status, MemberStatus):
        return raw_status
    normalized = (str(raw_status) or "").strip().lower()
    try:
        return MemberStatus(normalized)
    except ValueError as exc:
        raise ValidationError(f"Unsupported organization member status '{raw_status}'") from exc


@dataclass(frozen=True)
class OrganizationMemberEntity:
    """Immutable domain representation of a user's binding within one organization."""

    member_id: str
    organization_id: str
    user_id: str
    role: MemberRole
    status: MemberStatus
    joined_at: datetime
    updated_at: datetime
    join_method: JoinMethod = JoinMethod.INVITATION
    invited_by_user_id: str | None = None
    removed_at: datetime | None = None
    version: int = 1

    def __post_init__(self) -> None:
        for field_name in ("member_id", "organization_id", "user_id"):
            val = (getattr(self, field_name) or "").strip()
            if not val:
                raise ValidationError(f"{field_name} is required")
            object.__setattr__(self, field_name, val)
        object.__setattr__(self, "role", parse_member_role(self.role))
        object.__setattr__(self, "status", parse_member_status(self.status))
        if isinstance(self.join_method, str) and not isinstance(self.join_method, JoinMethod):
            object.__setattr__(self, "join_method", JoinMethod(self.join_method.strip().lower()))
        object.__setattr__(self, "joined_at", _utc(self.joined_at))
        object.__setattr__(self, "updated_at", _utc(self.updated_at))
        if self.version < 1:
            raise ValidationError("version must be >= 1")

    @property
    def is_active(self) -> bool:
        return self.status == MemberStatus.ACTIVE

    @property
    def is_active_owner(self) -> bool:
        return self.is_active and self.role == MemberRole.OWNER

    def ensure_active(self) -> None:
        if not self.is_active:
            raise AuthorizationError(
                f"Membership '{self.member_id}' is '{self.status.value}' and cannot act inside the organization",
                code="membership_not_active",
            )

    def with_role(self, *, role: MemberRole | str, now: datetime) -> OrganizationMemberEntity:
        self.ensure_active()
        parsed_role = parse_member_role(role)
        return replace(
            self,
            role=parsed_role,
            updated_at=_utc(now),
            version=self.version + 1,
        )

    def suspend(self, *, now: datetime) -> OrganizationMemberEntity:
        if self.status != MemberStatus.ACTIVE:
            raise InvalidStateTransitionError("Only active members can be suspended", code="invalid_member_transition")
        return replace(
            self,
            status=MemberStatus.SUSPENDED,
            updated_at=_utc(now),
            version=self.version + 1,
        )

    def reactivate(self, *, now: datetime) -> OrganizationMemberEntity:
        if self.status != MemberStatus.SUSPENDED:
            raise InvalidStateTransitionError("Only suspended members can be reactivated", code="invalid_member_transition")
        return replace(
            self,
            status=MemberStatus.ACTIVE,
            updated_at=_utc(now),
            version=self.version + 1,
        )

    def mark_removed(self, *, now: datetime) -> OrganizationMemberEntity:
        if self.status == MemberStatus.REMOVED:
            raise InvalidStateTransitionError("Member is already removed", code="invalid_member_transition")
        ts = _utc(now)
        return replace(
            self,
            status=MemberStatus.REMOVED,
            removed_at=ts,
            updated_at=ts,
            version=self.version + 1,
        )


def count_active_owners(members: Sequence[OrganizationMemberEntity]) -> int:
    return sum(1 for member in members if member.is_active_owner)


def ensure_owner_remains_after_change(
    members: Sequence[OrganizationMemberEntity],
    *,
    target_member: OrganizationMemberEntity,
    target_next_role: MemberRole | None = None,
    target_next_status: MemberStatus | None = None,
) -> None:
    """Enforce the last-owner invariant before role changes, removals, suspensions, or voluntary leave."""
    if not target_member.is_active_owner:
        return
    next_role = target_next_role if target_next_role is not None else target_member.role
    next_status = target_next_status if target_next_status is not None else target_member.status
    target_stays_owner = next_status == MemberStatus.ACTIVE and next_role == MemberRole.OWNER
    if target_stays_owner:
        return
    remaining_owners = sum(
        1
        for member in members
        if member.is_active_owner and member.member_id != target_member.member_id
    )
    if remaining_owners < 1:
        raise DomainRuleError(
            "Organization must retain at least one active owner",
            code="last_owner_protected",
        )


def validate_member_join(
    existing_members: Sequence[OrganizationMemberEntity],
    *,
    organization: OrganizationEntity,
    user_id: str,
    join_method: JoinMethod,
) -> None:
    """Validate adding or accepting a user into an active organization."""
    organization.ensure_active_for_mutation()
    cleaned_user = (user_id or "").strip()
    if not cleaned_user:
        raise ValidationError("user_id is required to join an organization")
    for member in existing_members:
        if member.organization_id != organization.organization_id:
            continue
        if member.user_id != cleaned_user:
            continue
        if member.status == MemberStatus.ACTIVE:
            raise DuplicateResourceError(
                "User is already an active member of this organization",
                code="already_org_member",
            )
        if member.status == MemberStatus.SUSPENDED:
            raise DomainRuleError(
                "Suspended membership must be reinstated rather than re-invited",
                code="member_suspended_in_org",
            )
    if join_method == JoinMethod.CREATOR and cleaned_user != organization.owner_user_id:
        raise DomainRuleError("Creator membership user must match initial organization owner_user_id")


def validate_role_binding_change(
    members: Sequence[OrganizationMemberEntity],
    *,
    actor_member: OrganizationMemberEntity,
    target_member: OrganizationMemberEntity,
    new_role: MemberRole,
    organization: OrganizationEntity,
) -> None:
    """Enforce active tenant, role hierarchy, self-escalation guard, and last-owner safety."""
    organization.ensure_active_for_mutation()
    if (
        actor_member.organization_id != organization.organization_id
        or target_member.organization_id != organization.organization_id
    ):
        raise AuthorizationError("Cross-tenant membership mutation denied", code="cross_tenant_denied")
    actor_member.ensure_active()
    target_member.ensure_active()

    if actor_member.role not in (MemberRole.OWNER, MemberRole.ADMIN):
        raise AuthorizationError("Only organization owners or admins can update member roles")
    if new_role == MemberRole.OWNER and actor_member.role != MemberRole.OWNER:
        raise AuthorizationError("Only an organization owner may assign owner privileges")
    if target_member.role == MemberRole.OWNER and actor_member.role != MemberRole.OWNER:
        raise AuthorizationError("Organization admins cannot modify an owner's role")
    if actor_member.member_id == target_member.member_id and MEMBER_ROLE_RANK[new_role] > MEMBER_ROLE_RANK[actor_member.role]:
        raise AuthorizationError("Self-privilege escalation within organization is forbidden")

    ensure_owner_remains_after_change(members, target_member=target_member, target_next_role=new_role)


def validate_member_removal(
    members: Sequence[OrganizationMemberEntity],
    *,
    actor_member: OrganizationMemberEntity,
    target_member: OrganizationMemberEntity,
    organization: OrganizationEntity,
) -> None:
    """Validate removing another member while protecting owners and tenant boundaries."""
    organization.ensure_active_for_mutation()
    if (
        actor_member.organization_id != organization.organization_id
        or target_member.organization_id != organization.organization_id
    ):
        raise AuthorizationError("Cross-tenant membership removal denied", code="cross_tenant_denied")
    actor_member.ensure_active()
    if actor_member.role not in (MemberRole.OWNER, MemberRole.ADMIN):
        raise AuthorizationError("Insufficient permissions to remove organization member")
    if target_member.role == MemberRole.OWNER and actor_member.role != MemberRole.OWNER:
        raise AuthorizationError("Organization admins cannot remove an organization owner")
    if target_member.status == MemberStatus.REMOVED:
        raise InvalidStateTransitionError("Member is already removed", code="invalid_member_transition")
    ensure_owner_remains_after_change(
        members,
        target_member=target_member,
        target_next_status=MemberStatus.REMOVED,
    )


def validate_member_leave(
    members: Sequence[OrganizationMemberEntity],
    *,
    member: OrganizationMemberEntity,
    organization: OrganizationEntity,
) -> None:
    """Allow voluntary leave for non-last-owner members inside active/suspended orgs unless sole owner."""
    if organization.organization_id != member.organization_id:
        raise AuthorizationError("Cross-tenant leave denied", code="cross_tenant_denied")
    member.ensure_active()
    ensure_owner_remains_after_change(
        members,
        target_member=member,
        target_next_status=MemberStatus.REMOVED,
    )


def prepare_ownership_transfer(
    *,
    organization: OrganizationEntity,
    members: Sequence[OrganizationMemberEntity],
    current_owner_member: OrganizationMemberEntity,
    target_member: OrganizationMemberEntity,
    now: datetime,
) -> tuple[OrganizationEntity, OrganizationMemberEntity, OrganizationMemberEntity]:
    """Compute an atomic ownership transfer across organization and both active memberships."""
    organization.ensure_active_for_mutation()
    if (
        current_owner_member.organization_id != organization.organization_id
        or target_member.organization_id != organization.organization_id
    ):
        raise AuthorizationError("Ownership transfer cannot cross tenant boundaries", code="cross_tenant_denied")
    current_owner_member.ensure_active()
    target_member.ensure_active()
    if current_owner_member.role != MemberRole.OWNER:
        raise AuthorizationError("Only an active owner can transfer organization ownership")
    if target_member.user_id == current_owner_member.user_id:
        raise DomainRuleError("Cannot transfer ownership to the same user", code="same_org_owner")
    if count_active_owners(members) < 1:
        raise DomainRuleError("Organization has no active owner to transfer from", code="last_owner_protected")

    next_org = organization.transfer_owner(new_owner_user_id=target_member.user_id, now=now)
    next_new_owner = target_member.with_role(role=MemberRole.OWNER, now=now)
    next_prev_owner = current_owner_member.with_role(role=MemberRole.ADMIN, now=now)
    return next_org, next_prev_owner, next_new_owner
