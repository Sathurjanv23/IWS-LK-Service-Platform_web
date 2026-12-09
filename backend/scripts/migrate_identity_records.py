"""CLI runner for idempotent FEAT-004 identity backfill and index verification."""

import argparse
import json
import sys

from app.core.settings import get_settings
from app.infrastructure.database.migrations.identity_backfill import run_identity_migration
from app.infrastructure.database.mongo import MongoDatabaseManager


def main() -> int:
    parser = argparse.ArgumentParser(description="Run additive identity backfill migration")
    parser.add_argument("--dry-run", action="store_true", help="Report planned changes only")
    args = parser.parse_args()

    settings = get_settings()
    manager = MongoDatabaseManager(settings.database)
    db = manager.connect()
    try:
        report = run_identity_migration(db, dry_run=args.dry_run)
        print(
            json.dumps(
                {
                    "scanned_count": report.scanned_count,
                    "updated_count": report.updated_count,
                    "already_compliant_count": report.already_compliant_count,
                    "duplicate_emails_count": len(report.duplicate_emails),
                    "invalid_email_count": len(report.invalid_email_user_ids),
                    "dry_run": report.dry_run,
                    "indexes_verified": report.indexes_verified,
                }
            )
        )
        if report.duplicate_emails or report.invalid_email_user_ids:
            return 2
        return 0
    finally:
        manager.close()


if __name__ == "__main__":
    sys.exit(main())
