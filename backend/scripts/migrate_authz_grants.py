"""CLI runner for idempotent FEAT-005 authorization role-grant backfill and rollback."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Optional, Sequence

from app.core.settings import build_settings
from app.infrastructure.database.migrations.authz_grant_backfill import (
    rollback_authz_seed_grants,
    run_authz_grant_backfill,
)
from app.infrastructure.database.mongo import MongoDatabaseManager


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run additive FEAT-005 authorization grant backfill or rollback"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview planned grant creation or rollback counts without writing",
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Revoke only seed_backfill grants safely while preserving manual grants",
    )
    parser.add_argument(
        "--actor-id",
        default="cli:migrate_authz_grants",
        help="Audit attribution identifier recorded on mutations",
    )
    parser.add_argument(
        "--strict-unknown",
        action="store_true",
        help="Exit non-zero if any active users carry unknown legacy role strings",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    settings = build_settings()
    manager = MongoDatabaseManager(settings.database)
    db = manager.get_database()
    try:
        if args.rollback:
            rollback_report = rollback_authz_seed_grants(
                db,
                actor_id=args.actor_id,
                dry_run=args.dry_run,
            )
            print(
                json.dumps(
                    {
                        "action": "rollback",
                        "scanned_seed_grants": rollback_report.scanned_seed_grants,
                        "revoked_grants": rollback_report.revoked_grants,
                        "policy_version_after": rollback_report.policy_version_after,
                        "dry_run": rollback_report.dry_run,
                    }
                )
            )
            return 0

        report = run_authz_grant_backfill(
            db,
            dry_run=args.dry_run,
            actor_id=args.actor_id,
        )
        print(
            json.dumps(
                {
                    "action": "backfill",
                    "scanned_users": report.scanned_users,
                    "created_grants": report.created_grants,
                    "already_present": report.already_present,
                    "skipped_inactive": report.skipped_inactive,
                    "skipped_unknown_role": report.skipped_unknown_role,
                    "policy_version_after": report.policy_version_after,
                    "dry_run": report.dry_run,
                    "indexes_verified": report.indexes_verified,
                }
            )
        )
        if args.strict_unknown and report.skipped_unknown_role > 0:
            return 2
        return 0
    finally:
        manager.close()


if __name__ == "__main__":
    sys.exit(main())
