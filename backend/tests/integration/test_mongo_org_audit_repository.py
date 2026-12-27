"""Integration tests for MongoOrgAuditRepository isolation, redaction, and orphan scanning."""

from __future__ import annotations

from datetime import datetime, timezone

from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import (
    MongoOrgAuditRepository,
    MongoScopedResourceStatsRepository,
)
from app.infrastructure.database.repositories.org_repository import MongoOrganizationRepository
from app.modules.organizations.audit import OrgAuditEvent, OrgAuditEventType, OrgAuditQuery
from app.modules.organizations.domain import OrganizationEntity, OrganizationStatus, OrganizationType
from app.modules.organizations.entitlements import OrganizationSettings
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity


def _now() -> datetime:
    return datetime(2026, 12, 26, 19, 0, tzinfo=timezone.utc)


def test_mongo_org_audit_isolation_and_redaction_roundtrip(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    repo = MongoOrgAuditRepository(isolated_mongo_db)
    t0 = _now()

    repo.append_event(
        OrgAuditEvent(
            event_id="evt-a1",
            organization_id="org-a",
            event_type=OrgAuditEventType.INVITE_CREATED,
            actor_user_id="u-a",
            occurred_at=t0,
            metadata={"invited_email": "alice@iws.lk", "invite_token": "raw-token-abc"},
        )
    )
    repo.append_event(
        OrgAuditEvent(
            event_id="evt-b1",
            organization_id="org-b",
            event_type=OrgAuditEventType.TENANT_CREATED,
            actor_user_id="u-b",
            occurred_at=t0,
            metadata={"authorization": "Bearer sample-redacted-jwt"},
        )
    )

    page_a = repo.list_events_for_org(OrgAuditQuery(organization_id="org-a"))
    assert page_a.total == 1
    assert page_a.items[0].event_id == "evt-a1"
    assert page_a.items[0].metadata["invited_email"] == "a***@iws.lk"
    assert page_a.items[0].metadata["invite_token"] == "[REDACTED]"

    page_b = repo.list_events_for_org(OrgAuditQuery(organization_id="org-b"))
    assert page_b.total == 1 and page_b.items[0].organization_id == "org-b"
    assert page_b.items[0].metadata["authorization"] == "[REDACTED]"


def test_scoped_resource_stats_workflow_counts_and_orphan_scan(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    org_repo = MongoOrganizationRepository(isolated_mongo_db)
    stats_repo = MongoScopedResourceStatsRepository(isolated_mongo_db)
    t0 = _now()

    org = OrganizationEntity(
        organization_id="org-live",
        slug="live-tenant",
        display_name="Live Tenant",
        legal_name="Live Tenant Ltd",
        org_type=OrganizationType.SMB,
        status=OrganizationStatus.ACTIVE,
        owner_user_id="u1",
        created_by_user_id="u1",
        created_at=t0,
        updated_at=t0,
    )
    owner = OrganizationMemberEntity(
        member_id="m-live",
        organization_id="org-live",
        user_id="u1",
        role=MemberRole.OWNER,
        status=MemberStatus.ACTIVE,
        joined_at=t0,
        updated_at=t0,
        join_method=JoinMethod.CREATOR,
    )
    org_repo.create_with_owner_membership(
        organization=org,
        owner_membership=owner,
        settings=OrganizationSettings(organization_id="org-live", updated_at=t0),
    )

    # Insert one legacy personal task, one open org task, and one orphan task
    isolated_mongo_db["tasks"].insert_many(
        [
            {"task_id": "t-personal", "status": "OPEN", "client_id": "u-legacy"},
            {"task_id": "t-org-open", "status": "OPEN", "organization_id": "org-live", "client_id": "u1"},
            {"task_id": "t-org-done", "status": "COMPLETED", "organization_id": "org-live", "client_id": "u1"},
            {"task_id": "t-orphan", "status": "OPEN", "organization_id": "org-nonexistent", "client_id": "u2"},
        ]
    )

    assert stats_repo.count_active_workflows_for_org("org-live") == 1
    assert stats_repo.get_org_usage_counts("org-live")["total_tasks"] == 2

    report = stats_repo.scan_orphans()
    assert report.total_personal_tasks == 1
    assert report.total_org_tasks == 3
    assert report.missing_org_tasks == 1
    assert report.has_orphans is True
