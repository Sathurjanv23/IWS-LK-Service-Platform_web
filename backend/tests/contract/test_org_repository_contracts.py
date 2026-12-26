"""Contract tests for organization repository protocols, pagination bounds, and orphan inventory invariants."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.invitations import (
    InvitationStatus,
    OrganizationInviteEntity,
    generate_invite_token,
    hash_invite_token,
)
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.repositories import (
    InvitationRepository,
    MembershipRepository,
    OrganizationListQuery,
    OrganizationMembershipQuery,
    OrganizationRepository,
    OrganizationSettingsRepository,
    OrphanInventoryReport,
    ScopedResourceStatsRepository,
)
from app.shared.errors import ConflictError, DuplicateResourceError, ValidationError
from app.shared.pagination import PageResult


class InMemoryOrganizationStore(
    OrganizationRepository,
    OrganizationSettingsRepository,
    MembershipRepository,
    InvitationRepository,
    ScopedResourceStatsRepository,
):
    """Reference in-memory double validating protocol signatures and concurrency contracts."""

    def __init__(self) -> None:
        self.orgs: dict[str, OrganizationEntity] = {}
        self.settings: dict[str, OrganizationSettings] = {}
        self.members: dict[str, OrganizationMemberEntity] = {}
        self.invites: dict[str, OrganizationInviteEntity] = {}
        self.active_workflows: dict[str, int] = {}

    def create_with_owner_membership(
        self,
        *,
        organization: OrganizationEntity,
        owner_membership: OrganizationMemberEntity,
        settings: OrganizationSettings,
    ) -> OrganizationEntity:
        if any(o.slug == organization.slug for o in self.orgs.values()):
            raise DuplicateResourceError("Organization slug already exists")
        self.orgs[organization.organization_id] = organization
        self.members[owner_membership.member_id] = owner_membership
        self.settings[organization.organization_id] = settings
        return organization

    def get_by_id(self, organization_id: str) -> OrganizationEntity | None:
        return self.orgs.get(organization_id)

    def get_member_by_id(self, organization_id: str, member_id: str) -> OrganizationMemberEntity | None:
        member = self.members.get(member_id)
        if member and member.organization_id == organization_id:
            return member
        return None

    def get_invite_by_id(self, organization_id: str, invite_id: str) -> OrganizationInviteEntity | None:
        invite = self.invites.get(invite_id)
        if invite and invite.organization_id == organization_id:
            return invite
        return None

    def get_by_slug(self, slug: str) -> OrganizationEntity | None:
        return next((o for o in self.orgs.values() if o.slug == slug), None)

    def update(self, organization: OrganizationEntity, *, expected_version: int) -> OrganizationEntity:
        current = self.orgs.get(organization.organization_id)
        if current is None or current.version != expected_version:
            raise ConflictError("Concurrent organization modification detected")
        self.orgs[organization.organization_id] = organization
        return organization

    def list_orgs_for_user(self, user_id: str, query: OrganizationListQuery) -> PageResult[tuple[OrganizationEntity, OrganizationMemberEntity]]:
        rows = []
        for m in self.members.values():
            if m.user_id == user_id and m.status == MemberStatus.ACTIVE:
                org = self.orgs.get(m.organization_id)
                if org and (query.status is None or org.status == query.status):
                    rows.append((org, m))
        slice_rows = rows[query.offset : query.offset + query.page_size]
        return PageResult(items=tuple(slice_rows), total=len(rows), page=query.page, page_size=query.page_size)

    def list_all(self, query: OrganizationListQuery) -> PageResult[OrganizationEntity]:
        rows = [o for o in self.orgs.values() if query.status is None or o.status == query.status]
        return PageResult(items=tuple(rows[query.offset : query.offset + query.page_size]), total=len(rows), page=query.page, page_size=query.page_size)

    def count_by_status(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for org in self.orgs.values():
            counts[org.status.value] = counts.get(org.status.value, 0) + 1
        return counts

    def get_by_org_id(self, organization_id: str) -> OrganizationSettings | None:
        return self.settings.get(organization_id)

    def upsert(self, settings: OrganizationSettings, *, expected_version: int | None = None) -> OrganizationSettings:
        existing = self.settings.get(settings.organization_id)
        if expected_version is not None and (existing is None or existing.version != expected_version):
            raise ConflictError("Settings version mismatch")
        self.settings[settings.organization_id] = settings
        return settings

    def get_by_org_and_user(self, organization_id: str, user_id: str) -> OrganizationMemberEntity | None:
        return next(
            (m for m in self.members.values() if m.organization_id == organization_id and m.user_id == user_id),
            None,
        )

    def list_by_org(self, query: OrganizationMembershipQuery) -> PageResult[OrganizationMemberEntity]:
        rows = [
            m
            for m in self.members.values()
            if m.organization_id == query.organization_id
            and (query.status is None or m.status == query.status)
            and (query.role is None or m.role == query.role)
        ]
        return PageResult(items=tuple(rows[query.offset : query.offset + query.page_size]), total=len(rows), page=query.page, page_size=query.page_size)

    def list_all_for_org(self, organization_id: str, *, include_removed: bool = False) -> tuple[OrganizationMemberEntity, ...]:
        return tuple(
            m
            for m in self.members.values()
            if m.organization_id == organization_id and (include_removed or m.status != MemberStatus.REMOVED)
        )

    def list_memberships_for_user(self, user_id: str, *, active_only: bool = True) -> tuple[OrganizationMemberEntity, ...]:
        return tuple(
            m
            for m in self.members.values()
            if m.user_id == user_id and (not active_only or m.status == MemberStatus.ACTIVE)
        )

    def count_active_members(self, organization_id: str) -> int:
        return sum(1 for m in self.members.values() if m.organization_id == organization_id and m.status == MemberStatus.ACTIVE)

    def count_active_owners(self, organization_id: str) -> int:
        return sum(1 for m in self.members.values() if m.organization_id == organization_id and m.is_active_owner)

    def add_member(self, member: OrganizationMemberEntity) -> OrganizationMemberEntity:
        existing = self.get_by_org_and_user(member.organization_id, member.user_id)
        if existing and existing.status == MemberStatus.ACTIVE:
            raise DuplicateResourceError("Member already active")
        self.members[member.member_id] = member
        return member

    def update_member_with_last_owner_guard(
        self,
        member: OrganizationMemberEntity,
        *,
        expected_version: int,
        require_other_owner_if_leaving_owner: bool,
    ) -> OrganizationMemberEntity:
        current = self.members.get(member.member_id)
        if current is None or current.version != expected_version:
            raise ConflictError("Concurrent membership update detected")
        if require_other_owner_if_leaving_owner:
            other_owners = sum(
                1
                for m in self.members.values()
                if m.organization_id == member.organization_id and m.is_active_owner and m.member_id != member.member_id
            )
            if other_owners < 1:
                raise ConflictError("Last active owner protected")
        self.members[member.member_id] = member
        return member

    def transfer_ownership_atomic(
        self,
        *,
        organization: OrganizationEntity,
        expected_org_version: int,
        prev_owner: OrganizationMemberEntity,
        expected_prev_version: int,
        new_owner: OrganizationMemberEntity,
        expected_new_version: int,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, OrganizationMemberEntity]:
        self.update(organization, expected_version=expected_org_version)
        p_out = self.update_member_with_last_owner_guard(prev_owner, expected_version=expected_prev_version, require_other_owner_if_leaving_owner=False)
        n_out = self.update_member_with_last_owner_guard(new_owner, expected_version=expected_new_version, require_other_owner_if_leaving_owner=False)
        return organization, p_out, n_out

    def create(self, invite: OrganizationInviteEntity) -> OrganizationInviteEntity:
        self.invites[invite.invite_id] = invite
        return invite

    def get_by_token_hash(self, token_hash: str) -> OrganizationInviteEntity | None:
        return next((i for i in self.invites.values() if i.token_hash == token_hash), None)

    def list_pending_for_org(self, organization_id: str, *, page: int = 1, page_size: int = 20) -> PageResult[OrganizationInviteEntity]:
        req = OrganizationListQuery(page=page, page_size=page_size)
        rows = [i for i in self.invites.values() if i.organization_id == organization_id and i.status == InvitationStatus.PENDING]
        return PageResult(items=tuple(rows[req.offset : req.offset + req.page_size]), total=len(rows), page=req.page, page_size=req.page_size)

    def list_pending_for_email(self, normalized_email: str, *, page: int = 1, page_size: int = 20) -> PageResult[OrganizationInviteEntity]:
        req = OrganizationListQuery(page=page, page_size=page_size)
        rows = [i for i in self.invites.values() if i.invited_email == normalized_email.strip().lower() and i.status == InvitationStatus.PENDING]
        return PageResult(items=tuple(rows[req.offset : req.offset + req.page_size]), total=len(rows), page=req.page, page_size=req.page_size)

    def count_pending_for_org(self, organization_id: str) -> int:
        return sum(1 for i in self.invites.values() if i.organization_id == organization_id and i.status == InvitationStatus.PENDING)

    def save_transition(
        self,
        invite: OrganizationInviteEntity,
        *,
        expected_version: int,
        expected_status: InvitationStatus | None = None,
    ) -> OrganizationInviteEntity:
        current = self.invites.get(invite.invite_id)
        if current is None or current.version != expected_version:
            raise ConflictError("Concurrent invitation transition detected")
        if expected_status is not None and current.status != expected_status:
            raise ConflictError("Invitation state changed concurrently")
        self.invites[invite.invite_id] = invite
        return invite

    def count_active_workflows_for_org(self, organization_id: str) -> int:
        return self.active_workflows.get(organization_id, 0)

    def get_org_usage_counts(self, organization_id: str) -> dict[str, int]:
        return {"active_tasks": self.active_workflows.get(organization_id, 0), "storage_files": 0}

    def scan_orphans(self) -> OrphanInventoryReport:
        return OrphanInventoryReport(total_personal_tasks=3, total_org_tasks=len(self.orgs))


def test_query_pagination_bounds_and_orphan_report():
    q = OrganizationListQuery(page=2, page_size=25, search="  Colombo ")
    assert q.offset == 25
    assert q.search == "Colombo"

    with pytest.raises(ValueError):
        OrganizationListQuery(page=0, page_size=10)
    with pytest.raises(ValueError):
        OrganizationListQuery(page=1, page_size=101)
    with pytest.raises(ValidationError):
        OrganizationMembershipQuery(organization_id=" ")

    clean_report = OrphanInventoryReport(total_personal_tasks=10, total_org_tasks=5)
    assert clean_report.has_orphans is False
    bad_report = OrphanInventoryReport(missing_org_tasks=2)
    assert bad_report.has_orphans is True and bad_report.total_orphans == 2


def test_repository_protocol_conformance_and_version_conflict():
    store = InMemoryOrganizationStore()
    assert isinstance(store, OrganizationRepository)
    assert isinstance(store, OrganizationSettingsRepository)
    assert isinstance(store, MembershipRepository)
    assert isinstance(store, InvitationRepository)
    assert isinstance(store, ScopedResourceStatsRepository)

    ts = datetime(2026, 12, 26, 14, 0, tzinfo=timezone.utc)
    org = OrganizationEntity(
        organization_id="org-1",
        slug="lanka-ops",
        display_name="Lanka Ops",
        legal_name="Lanka Ops (Pvt) Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="u1",
        created_by_user_id="u1",
        created_at=ts,
        updated_at=ts,
    )
    owner = OrganizationMemberEntity(
        member_id="m1",
        organization_id="org-1",
        user_id="u1",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=ts,
        updated_at=ts,
        join_method=JoinMethod.CREATOR,
    )
    settings = OrganizationSettings(organization_id="org-1", updated_at=ts)
    store.create_with_owner_membership(organization=org, owner_membership=owner, settings=settings)

    inv = OrganizationInviteEntity(
        invite_id="inv-1",
        organization_id="org-1",
        invited_email="a@iws.lk",
        role=MemberRole.MEMBER,
        token_hash=hash_invite_token(raw_token=generate_invite_token(), pepper="test-pepper-at-least-24-characters"),
        status=InvitationStatus.PENDING,
        invited_by_user_id="u1",
        created_at=ts,
        expires_at=ts + timedelta(hours=24),
        updated_at=ts,
        last_sent_at=ts,
    )
    store.create(inv)
    assert store.list_orgs_for_user("u1", OrganizationListQuery()).total == 1
    assert store.list_memberships_for_user("u1")[0].member_id == "m1"
    assert store.get_invite_by_id("org-1", "inv-1") is not None
    assert store.list_pending_for_email("a@iws.lk").total == 1
    with pytest.raises(ConflictError):
        store.update(org.update_profile(display_name="New", now=ts), expected_version=99)
