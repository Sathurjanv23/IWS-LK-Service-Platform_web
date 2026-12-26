"""CLI runner for additive FEAT-006 multi-tenant migration, seeding, orphan scan, and rollback."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from app.core.settings import build_settings
from app.infrastructure.database.migrations.org_tenant_migration import (
    rollback_org_tenant_migration,
    run_org_tenant_migration,
)
from app.infrastructure.database.mongo import MongoDatabaseManager


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run additive FEAT-006 multi-tenant organization migration, dry-run inventory, or rollback"
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview migration or rollback counts without writes")
    parser.add_argument("--rollback", action="store_true", help="Reverse additive FEAT-006 markers and seed records cleanly")
    parser.add_argument("--seed-owner-user-id", default=None, help="Optional owner user_id for idempotent seed workspace")
    parser.add_argument("--seed-slug", default="iws-default-business", help="Slug for optional seed organization")
    parser.add_argument("--seed-display-name", default="IWS Demo Workspace", help="Display name for optional seed organization")
    parser.add_argument("--actor-id", default="cli:migrate_org_tenants", help="Audit attribution identifier")
    parser.add_argument("--strict-orphan", action="store_true", help="Exit non-zero if any orphaned tenant references exist")
    args = parser.parse_args(list(argv) if argv is not None else None)

    settings = build_settings()
    manager = MongoDatabaseManager(settings.database)
    db = manager.get_database()
    try:
        if args.rollback:
            rollback = rollback_org_tenant_migration(db, dry_run=args.dry_run)
            print(
                json.dumps(
                    {
                        "action": "rollback",
                        "dry_run": rollback.dry_run,
                        "untagged_tasks": rollback.untagged_tasks,
                        "untagged_applications": rollback.untagged_applications,
                        "untagged_files": rollback.untagged_files,
                        "removed_seed_orgs": rollback.removed_seed_orgs,
                    }
                )
            )
            return 0

        report = run_org_tenant_migration(
            db,
            dry_run=args.dry_run,
            seed_owner_user_id=args.seed_owner_user_id,
            seed_slug=args.seed_slug,
            seed_display_name=args.seed_display_name,
            actor_id=args.actor_id,
        )
        print(
            json.dumps(
                {
                    "action": "migrate",
                    "dry_run": report.dry_run,
                    "indexes_verified": report.indexes_verified,
                    "scanned_users": report.scanned_users,
                    "scanned_tasks": report.scanned_tasks,
                    "tagged_personal_tasks": report.tagged_personal_tasks,
                    "tagged_personal_applications": report.tagged_personal_applications,
                    "tagged_personal_files": report.tagged_personal_files,
                    "seeded_organization_id": report.seeded_organization_id,
                    "seeded_created": report.seeded_created,
                    "total_orphans": report.orphan_report.total_orphans,
                    "total_personal_tasks": report.orphan_report.total_personal_tasks,
                    "total_org_tasks": report.orphan_report.total_org_tasks,
                }
            )
        )
        if args.strict_orphan and report.orphan_report.has_orphans:
            return 2
        return 0
    finally:
        manager.close()


if __name__ == "__main__":
    sys.exit(main())
