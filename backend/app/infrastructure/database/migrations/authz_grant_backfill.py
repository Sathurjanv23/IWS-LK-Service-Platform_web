"""Idempotent authorization grant backfill and rollback-safe migration (Task 016)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database

from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.authz_audit_repository import (
    MongoAuthzAuditRepository,
)
from app.infrastructure.database.repositories.authz_grant_repository import (
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
)
from app.infrastructure.observability.authz_audit_logger import AuthzAuditLogger
from app.modules.authorization import AuthzAuditEventType, seed_initial_grants


@dataclass(frozen=True)
class AuthzBackfillReport:
    """Summary returned by ``run_authz_grant_backfill`` and CLI invocations."""

    scanned_users: int
    created_grants: int
    already_present: int
    skipped_inactive: int
    skipped_unknown_role: int
    policy_version_after: int
    dry_run: bool
    indexes_verified: bool


@dataclass(frozen=True)
class AuthzRollbackReport:
    """Summary returned by non-destructive seed-grant rollback."""

    scanned_seed_grants: int
    revoked_grants: int
    policy_version_after: int
    dry_run: bool


def run_authz_grant_backfill(
    db: Database,
    *,
    dry_run: bool = False,
    actor_id: str = "migration:authz_grant_backfill",
) -> AuthzBackfillReport:
    """
    Backfill active ``authz_role_grants`` from existing legacy ``users`` documents.

    Preserves all legacy ``users.role`` and ``users.admin_role`` fields so existing
    code paths remain backward-compatible and rollback-safe.
    """
    indexes_verified = False
    if not dry_run:
        ensure_indexes(db)
        indexes_verified = True

    users: list[dict[str, Any]] = list(
        db["users"]
        .find({}, {"_id": 1, "role": 1, "admin_role": 1, "status": 1})
        .sort([("_id", 1)])
    )

    grant_repo = MongoRoleGrantRepository(db)
    version_repo = MongoPolicyVersionRepository(db)
    audit_repo = MongoAuthzAuditRepository(db)
    audit_logger = AuthzAuditLogger(audit_repo)

    summary = seed_initial_grants(
        users,
        grant_repo=grant_repo,
        version_repo=version_repo,
        actor_id=actor_id,
        dry_run=dry_run,
    )

    if summary.created_grants > 0 and not dry_run:
        audit_logger.log_mutation(
            event_type=AuthzAuditEventType.BACKFILL_EXECUTED,
            actor_user_id=actor_id,
            decision_reason="authz_grant_backfill",
            policy_version=summary.policy_version_after,
            metadata={
                "scanned_users": summary.scanned_users,
                "created_grants": summary.created_grants,
                "skipped_inactive": summary.skipped_inactive,
                "skipped_unknown_role": summary.skipped_unknown_role,
            },
        )

    return AuthzBackfillReport(
        scanned_users=summary.scanned_users,
        created_grants=summary.created_grants,
        already_present=summary.already_present,
        skipped_inactive=summary.skipped_inactive,
        skipped_unknown_role=summary.skipped_unknown_role,
        policy_version_after=summary.policy_version_after,
        dry_run=summary.dry_run,
        indexes_verified=indexes_verified,
    )


def rollback_authz_seed_grants(
    db: Database,
    *,
    actor_id: str = "migration:authz_rollback",
    dry_run: bool = False,
    reason: str = "Rollback backfill seed grants",
) -> AuthzRollbackReport:
    """
    Revoke only ``source='seed_backfill'`` active grants while preserving manual admin
    grants and legacy ``users.role`` / ``users.admin_role`` compatibility fields.
    """
    grant_repo = MongoRoleGrantRepository(db)
    version_repo = MongoPolicyVersionRepository(db)
    audit_repo = MongoAuthzAuditRepository(db)
    audit_logger = AuthzAuditLogger(audit_repo)

    candidates = list(
        db["authz_role_grants"].find(
            {"source": "seed_backfill", "revoked_at": None},
            {"grant_id": 1},
        )
    )
    now = datetime.now(timezone.utc)
    revoked_count = 0

    for doc in candidates:
        grant_id = str(doc.get("grant_id") or "").strip()
        if not grant_id:
            continue
        if dry_run:
            revoked_count += 1
            continue
        updated = grant_repo.revoke_grant(
            grant_id,
            revoked_by=actor_id,
            revoked_at=now,
            reason=reason,
        )
        if updated is not None:
            revoked_count += 1

    if revoked_count > 0 and not dry_run:
        version_after = version_repo.bump_policy_version(
            updated_by=actor_id,
            reason=f"rollback_authz_seed_grants ({revoked_count} revoked)",
        )
        audit_logger.log_mutation(
            event_type=AuthzAuditEventType.BACKFILL_EXECUTED,
            actor_user_id=actor_id,
            decision_reason="authz_grant_rollback",
            policy_version=version_after,
            metadata={"revoked_grants": revoked_count, "reason": reason},
        )
    else:
        version_after = version_repo.get_policy_version()

    return AuthzRollbackReport(
        scanned_seed_grants=len(candidates),
        revoked_grants=revoked_count,
        policy_version_after=version_after,
        dry_run=dry_run,
    )
