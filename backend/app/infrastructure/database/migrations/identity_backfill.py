"""Idempotent, non-destructive identity field backfill & duplicate-email audit."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List

from pymongo.database import Database

from app.infrastructure.database.mongo import ensure_indexes
from app.modules.identity.domain import AccountStatus, ExternalProvider, HashScheme


@dataclass(frozen=True)
class IdentityMigrationReport:
    """Summary of additive identity backfill execution and conflict audit."""

    scanned_count: int
    updated_count: int
    already_compliant_count: int
    duplicate_emails: List[str] = field(default_factory=list)
    invalid_email_user_ids: List[str] = field(default_factory=list)
    dry_run: bool = False
    indexes_verified: bool = False


def run_identity_migration(
    db: Database,
    *,
    dry_run: bool = False,
) -> IdentityMigrationReport:
    """Backfill normalized_email, password_scheme, and external_identities safely."""
    users = db["users"]
    docs = list(users.find().sort([("_id", 1)]))

    email_groups: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    invalid_ids: List[str] = []

    for doc in docs:
        raw_email = doc.get("email")
        if not isinstance(raw_email, str) or "@" not in raw_email.strip():
            invalid_ids.append(str(doc.get("_id")))
            continue
        norm = raw_email.strip().lower()
        email_groups[norm].append(doc)

    duplicate_emails = sorted(
        norm for norm, group in email_groups.items() if len(group) > 1
    )
    duplicate_set = set(duplicate_emails)

    now = datetime.now(timezone.utc)
    updated_count = 0
    already_compliant_count = 0

    for doc in docs:
        raw_email = doc.get("email")
        if not isinstance(raw_email, str) or "@" not in raw_email.strip():
            continue
        norm = raw_email.strip().lower()
        if norm in duplicate_set:
            # Never destructively merge or overwrite duplicate email records automatically.
            continue

        updates: Dict[str, Any] = {}
        if doc.get("normalized_email") != norm:
            updates["normalized_email"] = norm

        if "password_scheme" not in doc:
            updates["password_scheme"] = HashScheme.detect(doc.get("password")).value

        if "email_verified" not in doc:
            is_active = doc.get("status") == AccountStatus.ACTIVE.value
            updates["email_verified"] = is_active
            if is_active and "email_verified_at" not in doc:
                updates["email_verified_at"] = doc.get("created_at") or now

        existing_ext = list(doc.get("external_identities") or [])
        google_id = doc.get("google_id")
        if isinstance(google_id, str) and google_id.strip():
            has_google = any(
                item.get("provider") == ExternalProvider.GOOGLE.value
                and item.get("provider_subject") == google_id
                for item in existing_ext
            )
            if not has_google:
                existing_ext.append(
                    {
                        "provider": ExternalProvider.GOOGLE.value,
                        "provider_subject": google_id,
                        "email": norm,
                        "email_verified": True,
                        "linked_at": doc.get("created_at") or now,
                    }
                )
                updates["external_identities"] = existing_ext
        elif "external_identities" not in doc:
            updates["external_identities"] = []

        if "failed_login_attempts" not in doc:
            updates["failed_login_attempts"] = 0

        if "mfa_enabled" not in doc:
            updates["mfa_enabled"] = False

        if not updates:
            already_compliant_count += 1
            continue

        updates["updated_at"] = now
        if not dry_run:
            users.update_one({"_id": doc["_id"]}, {"$set": updates})
        updated_count += 1

    indexes_verified = False
    if not dry_run and not duplicate_emails and not invalid_ids:
        ensure_indexes(db)
        indexes_verified = True

    return IdentityMigrationReport(
        scanned_count=len(docs),
        updated_count=updated_count,
        already_compliant_count=already_compliant_count,
        duplicate_emails=duplicate_emails,
        invalid_email_user_ids=invalid_ids,
        dry_run=dry_run,
        indexes_verified=indexes_verified,
    )
