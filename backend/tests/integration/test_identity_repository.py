"""Integration tests for Task 007 MongoUserRepository IdentityRepository adapter."""

from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.user_repository import MongoUserRepository
from app.modules.identity.domain import (
    AccountStatus,
    EmailAddress,
    ExternalIdentity,
    ExternalProvider,
)
from app.modules.identity.repositories import IdentityRepository
from app.shared.errors import AuthorizationError, ConflictError, DuplicateResourceError


def _new_repo() -> MongoUserRepository:
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    return MongoUserRepository(db)


def test_mongo_user_repository_satisfies_identity_repository_protocol():
    repo = _new_repo()
    assert isinstance(repo, IdentityRepository)


def test_mongo_user_repository_create_lookup_cas_and_mass_assignment_protection():
    now = datetime(2026, 12, 9, 15, 0, tzinfo=timezone.utc)
    repo = _new_repo()

    created = repo.create_user(
        {
            "first_name": "Nimal",
            "last_name": "Perera",
            "email": "  Nimal@IWS.lk  ",
            "password": "legacy-bcrypt-hash",
            "role": "client",
            "status": AccountStatus.PENDING_VERIFICATION.value,
        }
    )
    assert created["normalized_email"] == "nimal@iws.lk"
    assert created["email"] == "nimal@iws.lk"

    with pytest.raises(DuplicateResourceError):
        repo.create_user(
            {
                "first_name": "Dup",
                "last_name": "User",
                "email": "NIMAL@iws.lk",
                "password": "other",
                "role": "client",
            }
        )

    assert repo.get_by_normalized_email("  NIMAL@IWS.LK ")["id"] == created["id"]

    # Protected security fields must never be modified through update_profile
    updated_profile = repo.update_profile(
        created["id"],
        {
            "first_name": "Kamal",
            "role": "admin",
            "status": "Active",
            "email_verified": True,
            "mfa_enabled": True,
            "failed_login_attempts": 0,
        },
    )
    assert updated_profile is not None
    assert updated_profile["first_name"] == "Kamal"
    assert updated_profile["role"] == "client"
    assert updated_profile["status"] == AccountStatus.PENDING_VERIFICATION.value
    assert not updated_profile.get("email_verified", False)
    assert not updated_profile.get("mfa_enabled", False)

    # Atomic CAS password update succeeds once, fails on stale hash
    assert repo.update_password_if_matches(
        created["id"],
        "legacy-bcrypt-hash",
        "$argon2id$v=19$m=65536,t=3,p=1$upgraded",
        password_scheme="argon2id",
        updated_at=now,
        rehashed_at=now,
    )
    assert not repo.update_password_if_matches(
        created["id"],
        "legacy-bcrypt-hash",
        "$argon2id$stale",
        password_scheme="argon2id",
        updated_at=now + timedelta(seconds=1),
    )


def test_mongo_user_repository_verification_external_linking_and_throttle():
    now = datetime(2026, 12, 9, 15, 10, tzinfo=timezone.utc)
    repo = _new_repo()

    primary = repo.create_user(
        {
            "first_name": "Saman",
            "last_name": "Silva",
            "email": "saman@iws.lk",
            "password": "hash1",
            "role": "client",
            "status": AccountStatus.PENDING_VERIFICATION.value,
        }
    )
    secondary = repo.create_user(
        {
            "first_name": "Other",
            "last_name": "User",
            "email": "other@iws.lk",
            "password": "hash2",
            "role": "client",
            "status": AccountStatus.ACTIVE.value,
        }
    )

    verified = repo.mark_email_verified(
        primary["id"],
        verified_at=now,
        method="otp",
        target_status=AccountStatus.ACTIVE,
    )
    assert verified is not None and verified["status"] == AccountStatus.ACTIVE.value

    google_id = ExternalIdentity(
        provider=ExternalProvider.GOOGLE,
        provider_subject="sub-google-123",
        email=EmailAddress.parse("saman@iws.lk"),
        linked_at=now,
    )
    linked = repo.link_external_identity(primary["id"], google_id)
    assert linked is not None
    found_by_ext = repo.get_by_external_identity(ExternalProvider.GOOGLE, "sub-google-123")
    assert found_by_ext is not None and found_by_ext["id"] == primary["id"]

    # Another user cannot steal an already-linked external provider subject
    with pytest.raises(ConflictError):
        repo.link_external_identity(secondary["id"], google_id)

    # Suspending primary blocks verification reactivation and preserves suspension
    repo.update_status(primary["id"], AccountStatus.SUSPENDED, updated_at=now, reason="Abuse")
    with pytest.raises(AuthorizationError):
        repo.mark_email_verified(
            primary["id"],
            verified_at=now,
            method="oauth",
            target_status=AccountStatus.ACTIVE,
        )

    throttle = repo.record_failed_login(secondary["id"], now=now, max_attempts=1, lock_minutes=15)
    assert throttle is not None and throttle.is_throttled(now)
    assert repo.reset_login_throttle(secondary["id"], now=now + timedelta(minutes=16))
    refreshed = repo.get_by_id(secondary["id"])
    assert refreshed is not None and refreshed["failed_login_attempts"] == 0

    unlinked = repo.unlink_external_identity(primary["id"], ExternalProvider.GOOGLE, updated_at=now)
    assert unlinked is not None and unlinked["external_identities"] == []
    assert repo.get_by_external_identity(ExternalProvider.GOOGLE, "sub-google-123") is None
