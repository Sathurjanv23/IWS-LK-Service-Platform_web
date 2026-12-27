"""Integration tests for MongoOrganizationRepository and MongoOrganizationSettingsRepository."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_repository import (
    MongoOrganizationRepository,
    MongoOrganizationSettingsRepository,
)
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.repositories import OrganizationListQuery
from app.shared.errors import ConflictError, DuplicateResourceError


def _now() -> datetime:
    return datetime(2026, 12, 26, 16, 0, tzinfo=timezone.utc)


def test_mongo_organization_create_slug_uniqueness_and_optimistic_update(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    org_repo = MongoOrganizationRepository(isolated_mongo_db)
    settings_repo = MongoOrganizationSettingsRepository(isolated_mongo_db)
    t0 = _now()

    org = OrganizationEntity(
        organization_id="org-m-1",
        slug="colombo-hub",
        display_name="Colombo Hub",
        legal_name="Colombo Hub (Pvt) Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="user-1",
        created_by_user_id="user-1",
        created_at=t0,
        updated_at=t0,
    )
    owner = OrganizationMemberEntity(
        member_id="mem-m-1",
        organization_id="org-m-1",
        user_id="user-1",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
        join_method=JoinMethod.CREATOR,
    )
    settings = OrganizationSettings(organization_id="org-m-1", updated_at=t0)

    org_repo.create_with_owner_membership(organization=org, owner_membership=owner, settings=settings)
    assert org_repo.get_by_slug("COLOMBO-HUB") == org
    assert settings_repo.get_by_org_id("org-m-1") == settings

    # Duplicate slug rejected without partial leakage
    dup_org = OrganizationEntity(
        organization_id="org-m-2",
        slug="colombo-hub",
        display_name="Other Hub",
        legal_name="Other Hub",
        org_type=OrganizationType.AGENCY,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="user-2",
        created_by_user_id="user-2",
        created_at=t0,
        updated_at=t0,
    )
    dup_owner = OrganizationMemberEntity(
        member_id="mem-m-2",
        organization_id="org-m-2",
        user_id="user-2",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
        join_method=JoinMethod.CREATOR,
    )
    with pytest.raises(DuplicateResourceError):
        org_repo.create_with_owner_membership(
            organization=dup_org,
            owner_membership=dup_owner,
            settings=OrganizationSettings(organization_id="org-m-2", updated_at=t0),
        )
    assert org_repo.get_by_id("org-m-2") is None

    # Optimistic update succeeds on version=1 and fails on stale version=1
    updated = org.update_profile(display_name="Colombo Hub Prime", now=t0 + timedelta(minutes=5))
    saved = org_repo.update(updated, expected_version=1)
    assert saved.version == 2 and saved.display_name == "Colombo Hub Prime"
    with pytest.raises(ConflictError):
        org_repo.update(updated, expected_version=1)

    # User list & search + status aggregation
    user_page = org_repo.list_orgs_for_user("user-1", OrganizationListQuery(search="Prime"))
    assert user_page.total == 1 and user_page.items[0][0].organization_id == "org-m-1"
    assert user_page.items[0][1].role == MemberRole.OWNER
    assert org_repo.count_by_status() == {"active": 1}

    # Settings optimistic lock
    next_settings = settings.update(default_locale="ta", now=t0 + timedelta(minutes=6))
    saved_settings = settings_repo.upsert(next_settings, expected_version=1)
    assert saved_settings.version == 2 and saved_settings.default_locale == "ta"
    with pytest.raises(ConflictError):
        settings_repo.upsert(next_settings, expected_version=1)
