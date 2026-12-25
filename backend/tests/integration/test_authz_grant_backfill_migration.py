"""Integration tests for idempotent FEAT-005 grant backfill and safe rollback (Task 016)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from app.infrastructure.database.migrations import (
    rollback_authz_seed_grants,
    run_authz_grant_backfill,
)
from app.infrastructure.database.repositories import MongoRoleGrantRepository
from app.modules.authorization import GrantEffect, RoleGrantEntity, RoleId
from scripts import migrate_authz_grants


def test_authz_grant_backfill_dry_run_idempotency_and_safe_rollback(isolated_mongo_db) -> None:
    users = isolated_mongo_db["users"]
    users.insert_many(
        [
            {"_id": "u-client", "email": "client@iws.lk", "role": "CLIENT", "status": "Active"},
            {"_id": "u-biz", "email": "biz@iws.lk", "role": "BUSINESS", "status": "Active"},
            {
                "_id": "u-ver",
                "email": "ver@iws.lk",
                "role": "ADMIN",
                "admin_role": "VERIFICATION_ADMIN",
                "status": "Active",
            },
            {
                "_id": "u-super",
                "email": "super@iws.lk",
                "role": "ADMIN",
                "admin_role": "SUPER_ADMIN",
                "status": "Active",
            },
            {"_id": "u-susp", "email": "susp@iws.lk", "role": "WORKER", "status": "Suspended"},
            {"_id": "u-weird", "email": "weird@iws.lk", "role": "MYSTERY_ROLE", "status": "Active"},
        ]
    )

    # Pre-existing manual admin grant must be preserved untouched during backfill & rollback
    grant_repo = MongoRoleGrantRepository(isolated_mongo_db)
    manual_grant = RoleGrantEntity(
        grant_id="manual-support-grant",
        user_id="u-client",
        effect=GrantEffect.ALLOW,
        role_id=RoleId.SUPPORT_ADMIN,
        granted_by="u-super",
        reason="Manual escalation",
        source="admin_grant",
        created_at=datetime(2026, 12, 25, 16, 0, tzinfo=timezone.utc),
    )
    grant_repo.create_grant(manual_grant)

    dry = run_authz_grant_backfill(isolated_mongo_db, dry_run=True)
    assert dry.dry_run is True
    assert dry.scanned_users == 6
    assert dry.created_grants == 4
    assert dry.skipped_inactive == 1
    assert dry.skipped_unknown_role == 1
    assert dry.indexes_verified is False

    first = run_authz_grant_backfill(isolated_mongo_db, dry_run=False)
    assert first.created_grants == 4
    assert first.already_present == 0
    assert first.indexes_verified is True
    assert first.policy_version_after == 2

    second = run_authz_grant_backfill(isolated_mongo_db, dry_run=False)
    assert second.created_grants == 0
    assert second.already_present == 4
    assert second.policy_version_after == 2

    # Verify audit event written
    assert isolated_mongo_db["authz_audit_logs"].count_documents(
        {"event_type": "backfill_executed"}
    ) == 1

    # Rollback revokes only seed_backfill grants while leaving manual grant & users docs intact
    rollback_dry = rollback_authz_seed_grants(isolated_mongo_db, dry_run=True)
    assert rollback_dry.scanned_seed_grants == 4
    assert rollback_dry.revoked_grants == 4

    rollback_exec = rollback_authz_seed_grants(isolated_mongo_db, dry_run=False)
    assert rollback_exec.revoked_grants == 4
    assert rollback_exec.policy_version_after == 3
    remaining = grant_repo.list_grants_for_user("u-client", include_inactive=False)
    assert [g.grant_id for g in remaining] == ["manual-support-grant"]
    assert users.count_documents({}) == 6


def test_migrate_authz_grants_cli_runner_dry_run_and_strict_exit_code(
    isolated_mongo_db,
    monkeypatch,
    capsys,
) -> None:
    isolated_mongo_db["users"].insert_one(
        {
            "_id": "u-unknown",
            "email": "unknown@iws.lk",
            "role": "UNSUPPORTED",
            "status": "Active",
        }
    )

    class StubManager:
        def __init__(self, *args, **kwargs):
            self.closed = False

        def get_database(self):
            return isolated_mongo_db

        def close(self):
            self.closed = True

    monkeypatch.setattr(migrate_authz_grants, "MongoDatabaseManager", StubManager)

    exit_code = migrate_authz_grants.main(["--dry-run", "--strict-unknown"])
    assert exit_code == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["action"] == "backfill"
    assert payload["skipped_unknown_role"] == 1
    assert payload["dry_run"] is True
