"""Unit tests for Task 004 extended Identity domain entities and value objects."""

from datetime import datetime, timezone

import pytest
from app.modules.identity.domain import (
    AccountStatus,
    AccountVerificationState,
    AuthCredential,
    EmailAddress,
    ExternalIdentity,
    ExternalProvider,
    HashScheme,
    UserEntity,
    UserRole,
    is_privileged_role,
)
from app.shared.errors import ConflictError, DomainRuleError, ValidationError


def test_email_address_normalization_validation_and_masking():
    addr = EmailAddress.parse("  Nimal.Perera@Example.LK  ")
    assert addr.value == "nimal.perera@example.lk"
    assert addr.masked() == "n***@example.lk"

    for bad in ("", "   ", "missing-at.lk", "user name@x.lk", "@nodomain.lk"):
        with pytest.raises(ValidationError):
            EmailAddress.parse(bad)


def test_auth_credential_scheme_detection_and_rehash_flag():
    legacy = AuthCredential.from_hash("$2b$12$abcdefghijklmnopqrstuvwxyz012345")
    assert legacy.scheme == HashScheme.BCRYPT
    assert legacy.has_password is True
    assert legacy.needs_rehash is True

    modern = AuthCredential.from_hash("$argon2id$v=19$m=65536,t=3,p=2$salt$hash", security_version=2)
    assert modern.scheme == HashScheme.ARGON2ID
    assert modern.has_password is True
    assert modern.needs_rehash is False
    assert modern.security_version == 2

    empty = AuthCredential.from_hash(None)
    assert empty.scheme == HashScheme.NONE
    assert empty.has_password is False
    assert empty.needs_rehash is False


def test_account_verification_and_external_identity_invariants():
    verified_at = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)
    state = AccountVerificationState().mark_verified(at=verified_at, method="otp")
    assert state.email_verified is True
    assert state.verified_at == verified_at

    google_id = ExternalIdentity(
        provider=ExternalProvider.GOOGLE,
        provider_subject="sub-12345",
        email=EmailAddress.parse("worker@iws.lk"),
        email_verified=True,
        linked_at=verified_at,
    )
    user = UserEntity(
        id="507f1f77bcf86cd799439011",
        email="Worker@IWS.LK",
        first_name="Kamal",
        last_name="Silva",
        role=UserRole.WORKER,
        status=AccountStatus.ACTIVE,
        verification=state,
        credential=AuthCredential.from_hash(None),
    )
    assert user.email == "worker@iws.lk"
    assert user.is_privileged is False

    # Link succeeds, unlinking sole auth factor without password fails
    user.link_external_identity(google_id)
    assert len(user.external_identities) == 1
    with pytest.raises(DomainRuleError):
        user.unlink_external_identity(ExternalProvider.GOOGLE)

    # Binding conflicting Google subject raises ConflictError
    other_google = ExternalIdentity(
        provider=ExternalProvider.GOOGLE,
        provider_subject="sub-99999",
        email=EmailAddress.parse("worker@iws.lk"),
        email_verified=True,
    )
    with pytest.raises(ConflictError):
        user.link_external_identity(other_google)

    # Once password exists, unlinking succeeds
    user.credential = AuthCredential.from_hash("$argon2id$v=19$m=65536,t=3,p=2$salt$hash")
    user.unlink_external_identity(ExternalProvider.GOOGLE)
    assert user.external_identities == ()


def test_privileged_role_detection():
    assert is_privileged_role("ADMIN") is True
    assert is_privileged_role("super_admin") is True
    assert is_privileged_role(UserRole.SUPPORT_ADMIN) is True
    assert is_privileged_role("CLIENT") is False
    assert is_privileged_role("UNKNOWN_ROLE") is False
