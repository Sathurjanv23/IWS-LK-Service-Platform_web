"""Integration tests for Task 008 identity indexes and idempotent backfill."""

from datetime import datetime, timezone

import mongomock
from app.infrastructure.database.migrations.identity_backfill import run_identity_migration
from app.infrastructure.database.mongo import ensure_indexes
from app.modules.identity.domain import AccountStatus
from bson import ObjectId


def test_identity_migration_dry_run_backfill_and_idempotency():
    db = mongomock.MongoClient().db
    legacy_uid = ObjectId()
    google_uid = ObjectId()
    now = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)

    db["users"].insert_many(
        [
            {
                "_id": legacy_uid,
                "email": "LegacyUser@IWS.lk ",
                "password": "$2b$12$examplelegacyhashvalue",
                "role": "client",
                "status": AccountStatus.ACTIVE.value,
                "created_at": now,
            },
            {
                "_id": google_uid,
                "email": "oauthuser@iws.lk",
                "password": None,
                "google_id": "google-legacy-sub-1",
                "role": "worker",
                "status": AccountStatus.ACTIVE.value,
                "created_at": now,
            },
        ]
    )

    # Dry run never mutates persisted documents
    dry_report = run_identity_migration(db, dry_run=True)
    assert dry_report.dry_run is True
    assert dry_report.scanned_count == 2
    assert dry_report.updated_count == 2
    assert dry_report.duplicate_emails == []
    assert "normalized_email" not in (db["users"].find_one({"_id": legacy_uid}) or {})

    # Apply additive migration
    live_report = run_identity_migration(db, dry_run=False)
    assert live_report.scanned_count == 2
    assert live_report.updated_count == 2
    assert live_report.indexes_verified is True

    migrated_legacy = db["users"].find_one({"_id": legacy_uid})
    assert migrated_legacy is not None
    assert migrated_legacy["normalized_email"] == "legacyuser@iws.lk"
    assert migrated_legacy["password_scheme"] == "bcrypt"
    assert migrated_legacy["email_verified"] is True
    assert migrated_legacy["external_identities"] == []
    assert migrated_legacy["failed_login_attempts"] == 0
    assert migrated_legacy["mfa_enabled"] is False

    migrated_google = db["users"].find_one({"_id": google_uid})
    assert migrated_google is not None
    assert migrated_google["password_scheme"] == "none"
    assert migrated_google["external_identities"][0]["provider_subject"] == "google-legacy-sub-1"

    # Second run is completely idempotent
    second_report = run_identity_migration(db, dry_run=False)
    assert second_report.updated_count == 0
    assert second_report.already_compliant_count == 2

    # Required enterprise identity collections & indexes exist
    for collection in (
        "auth_sessions",
        "auth_tokens",
        "auth_audit_logs",
        "webauthn_credentials",
        "auth_rate_limits",
    ):
        assert len(db[collection].index_information()) >= 2


def test_identity_migration_detects_case_insensitive_duplicates_without_data_loss():
    db = mongomock.MongoClient().db
    db["users"].insert_many(
        [
            {"_id": ObjectId(), "email": "Dup@iws.lk", "status": "Active"},
            {"_id": ObjectId(), "email": "dup@iws.lk", "status": "Active"},
        ]
    )

    report = run_identity_migration(db, dry_run=False)
    assert report.duplicate_emails == ["dup@iws.lk"]
    assert report.updated_count == 0
    assert report.indexes_verified is False
    assert db["users"].count_documents({}) == 2


def test_ensure_indexes_allows_multiple_users_with_empty_external_identities():
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    db["users"].insert_one(
        {"_id": ObjectId(), "email": "a@iws.lk", "normalized_email": "a@iws.lk", "external_identities": []}
    )
    db["users"].insert_one(
        {"_id": ObjectId(), "email": "b@iws.lk", "normalized_email": "b@iws.lk", "external_identities": []}
    )
    assert db["users"].count_documents({}) == 2
