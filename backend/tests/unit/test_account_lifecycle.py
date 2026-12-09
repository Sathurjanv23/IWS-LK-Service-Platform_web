"""Unit tests for Task 005 AccountStatus lifecycle transitions and LoginThrottleState."""

from datetime import datetime, timedelta, timezone

import pytest
from app.modules.identity.domain import (
    AccountStatus,
    AccountVerificationState,
    LoginThrottleState,
    UserEntity,
    UserRole,
)
from app.shared.errors import AuthorizationError, InvalidStateTransitionError, ValidationError


def test_account_status_parsing_aliases_and_disabled():
    assert AccountStatus.parse("Pending") == AccountStatus.PENDING_VERIFICATION
    assert AccountStatus.parse("pendingverification") == AccountStatus.PENDING_VERIFICATION
    assert AccountStatus.parse("Active") == AccountStatus.ACTIVE
    assert AccountStatus.parse("Suspended") == AccountStatus.SUSPENDED
    assert AccountStatus.parse("Disabled") == AccountStatus.DISABLED
    with pytest.raises(ValidationError):
        AccountStatus.parse("ArchivedForever")


def test_account_lifecycle_transitions_block_auto_reactivation():
    user = UserEntity(
        id="507f1f77bcf86cd799439012",
        email="user@iws.lk",
        first_name="Saman",
        last_name="Kumara",
        role=UserRole.CLIENT,
        status=AccountStatus.PENDING_VERIFICATION,
    )
    user.activate_after_verification(method="otp")
    assert user.status == AccountStatus.ACTIVE
    assert user.verification.email_verified is True

    # Active user cannot return to PendingVerification
    with pytest.raises(InvalidStateTransitionError):
        user.transition_status(AccountStatus.PENDING_VERIFICATION)

    # Admin suspends user -> cannot auto-reactivate or self-activate via verification
    user.transition_status(AccountStatus.SUSPENDED, by_admin=True)
    with pytest.raises(AuthorizationError):
        user.ensure_active()
    with pytest.raises(AuthorizationError):
        user.transition_status(AccountStatus.ACTIVE, by_admin=False)
    with pytest.raises(AuthorizationError):
        user.activate_after_verification(method="oauth")

    # Admin explicitly reactivates suspended user -> succeeds
    user.transition_status(AccountStatus.ACTIVE, by_admin=True)
    user.ensure_active()

    # Disabled user is also blocked from login & non-admin reactivation
    user.transition_status(AccountStatus.DISABLED, by_admin=True)
    with pytest.raises(AuthorizationError):
        user.ensure_active()
    with pytest.raises(AuthorizationError):
        user.transition_status(AccountStatus.ACTIVE, by_admin=False)


def test_login_throttling_separate_from_administrative_suspension():
    now = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
    throttle = LoginThrottleState(max_attempts=3, lock_minutes=15)
    for _ in range(3):
        throttle = throttle.record_failure(now)
    assert throttle.is_throttled(now) is True
    assert throttle.remaining_seconds(now) == 900

    verified = AccountVerificationState().mark_verified(at=now, method="otp")
    user = UserEntity(
        id="507f1f77bcf86cd799439013",
        email="worker2@iws.lk",
        first_name="Anura",
        last_name="Fernando",
        role=UserRole.WORKER,
        status=AccountStatus.ACTIVE,
        verification=verified,
        throttle=throttle,
    )

    # Throttling blocks auth temporarily without mutating AccountStatus to Suspended
    assert user.status == AccountStatus.ACTIVE
    with pytest.raises(AuthorizationError, match="throttled"):
        user.ensure_can_authenticate(now + timedelta(minutes=5))

    # Once throttle window expires, active account succeeds again
    user.ensure_can_authenticate(now + timedelta(minutes=16))
    reset = throttle.reset()
    assert reset.failed_attempts == 0
    assert reset.locked_until is None
