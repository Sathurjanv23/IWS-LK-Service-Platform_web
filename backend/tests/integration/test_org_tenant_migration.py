"""Integration tests for FEAT-006 additive migration, idempotent seeding, orphan checks, and rollback."""

from __future__ import annotations

from app.infrastructure.database.migrations.org_tenant_migration import (
    rollback_org_tenant_migration,
    run_org_tenant_migration,
    seed_idempotent_organization,
)
from scripts.migrate_org_tenants import main as cli_main


def test_org_tenant_migration_dry_run_execute_idempotent_and_rollback(isolated_mongo_db) -> None:
    isolated_mongo_db["users"].insert_many(
        [
            {"_id": "u-client", "role": "CLIENT", "email": "client@iws.lk", "status": "Active"},
            {"_id": "u-biz", "role": "BUSINESS", "email": "biz@iws.lk", "status": "Active"},
            {"_id": "u-worker", "role": "WORKER", "email": "worker@iws.lk", "status": "Active"},
        ]
    )
    isolated_mongo_db["tasks"].insert_one(
        {"task_id": "legacy-task-1", "client_id": "u-client", "title": "Fix wiring", "status": "OPEN"}
    )
    isolated_mongo_db["applications"].insert_one(
        {"app_id": "legacy-app-1", "task_id": "legacy-task-1", "worker_id": "u-worker"}
    )
    isolated_mongo_db["files"].insert_one(
        {"file_id": "legacy-file-1", "owner_id": "u-client", "path": "private/doc.pdf"}
    )

    # Dry run modifies zero documents
    dry = run_org_tenant_migration(
        isolated_mongo_db,
        dry_run=True,
        seed_owner_user_id="u-biz",
        seed_slug="ceylon-biz",
        seed_display_name="Ceylon Biz",
    )
    assert dry.dry_run is True
    assert dry.indexes_verified is False
    assert dry.tagged_personal_tasks == 1
    assert dry.seeded_created is True
    assert "organization_id" not in isolated_mongo_db["tasks"].find_one({"task_id": "legacy-task-1"})
    assert isolated_mongo_db["organizations"].count_documents({}) == 0

    # Execute stamps additive None markers and creates seed organization
    executed = run_org_tenant_migration(
        isolated_mongo_db,
        dry_run=False,
        seed_owner_user_id="u-biz",
        seed_slug="ceylon-biz",
        seed_display_name="Ceylon Biz",
    )
    assert executed.dry_run is False
    assert executed.indexes_verified is True
    assert executed.tagged_personal_tasks == 1
    assert executed.tagged_personal_applications == 1
    assert executed.tagged_personal_files == 1
    assert executed.seeded_created is True

    legacy_task = isolated_mongo_db["tasks"].find_one({"task_id": "legacy-task-1"})
    assert legacy_task["client_id"] == "u-client"
    assert legacy_task["organization_id"] is None

    # Second run is completely idempotent
    second = run_org_tenant_migration(
        isolated_mongo_db,
        dry_run=False,
        seed_owner_user_id="u-biz",
        seed_slug="ceylon-biz",
        seed_display_name="Ceylon Biz",
    )
    assert second.tagged_personal_tasks == 0
    assert second.seeded_created is False
    assert isolated_mongo_db["organizations"].count_documents({}) == 1

    # Rollback dry run + rollback execution preserves personal users/tasks while reverting additive tags & seeds
    rb_dry = rollback_org_tenant_migration(isolated_mongo_db, dry_run=True)
    assert rb_dry.untagged_tasks == 1 and rb_dry.removed_seed_orgs == 1
    rb_exec = rollback_org_tenant_migration(isolated_mongo_db, dry_run=False)
    assert rb_exec.untagged_tasks == 1 and rb_exec.removed_seed_orgs == 1
    assert isolated_mongo_db["organizations"].count_documents({}) == 0
    assert isolated_mongo_db["users"].count_documents({}) == 3
    assert isolated_mongo_db["tasks"].find_one({"task_id": "legacy-task-1"})["status"] == "OPEN"


def test_migration_cli_strict_orphan_detection(monkeypatch, isolated_mongo_db) -> None:
    class _FakeManager:
        def __init__(self, *_args, **_kwargs) -> None:
            pass

        def get_database(self):
            return isolated_mongo_db

        def close(self) -> None:
            return None

    monkeypatch.setattr("scripts.migrate_org_tenants.MongoDatabaseManager", _FakeManager)
    monkeypatch.setattr(
        "scripts.migrate_org_tenants.build_settings",
        lambda: type("_Cfg", (), {"database": None})(),
    )

    isolated_mongo_db["tasks"].insert_one(
        {"task_id": "orphan-1", "organization_id": "org-missing", "status": "OPEN"}
    )
    assert cli_main(["--dry-run", "--strict-orphan"]) == 2
    assert cli_main(["--rollback", "--dry-run"]) == 0
    seed_idempotent_organization(
        isolated_mongo_db,
        slug="clean-org",
        display_name="Clean Org",
        owner_user_id="u1",
    )
    assert isolated_mongo_db["organizations"].count_documents({"slug": "clean-org"}) == 1
