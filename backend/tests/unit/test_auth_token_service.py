"""Unit tests for Task 030 purpose-bound hashed auth token and OTP domain/service logic."""

from datetime import datetime, timedelta, timezone

import mongomock
import pytest
from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
from app.modules.identity.token_domain import AuthTokenPurpose, digest_purpose_secret
from app.modules.identity.token_service import AuthTokenService
from app.shared.errors import AuthenticationError, ValidationError

TEST_PEPPER = "unit-test-token-pepper-with-at-least-32-chars"


def _make_service():
    db = mongomock.MongoClient().db
    repo = MongoAuthTokenRepository(db)
    return AuthTokenService(repo, pepper=TEST_PEPPER), db


def test_otp_is_hashed_bound_to_purpose_and_destination_and_expires():
    svc, db = _make_service()
    now = datetime.now(timezone.utc) - timedelta(seconds=10)

    issued = svc.issue_otp(
        purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
        destination="  UserA@IWS.LK ",
        user_id="user-1",
        ttl_minutes=5,
        max_attempts=3,
        now=now,
    )
    assert len(issued.plaintext_value) == 6 and issued.plaintext_value.isdigit()
    stored = db["auth_tokens"].find_one({"token_id": issued.entity.token_id})
    assert stored is not None
    assert issued.plaintext_value not in str(stored)
    assert stored["token_hash"] == digest_purpose_secret(
        purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
        destination="usera@iws.lk",
        raw_value=issued.plaintext_value,
        pepper=TEST_PEPPER,
    )

    # Cross-destination or cross-purpose substitution must fail even with exact 6-digit code
    with pytest.raises(AuthenticationError):
        svc.verify_and_consume_otp(
            purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
            destination="userb@iws.lk",
            candidate_code=issued.plaintext_value,
            now=now + timedelta(seconds=1),
        )
    with pytest.raises(AuthenticationError):
        svc.verify_and_consume_otp(
            purpose=AuthTokenPurpose.EMAIL_VERIFY_OTP,
            destination="usera@iws.lk",
            candidate_code=issued.plaintext_value,
            user_id="user-1",
            now=now + timedelta(seconds=1),
        )

    # Expired OTP rejected even if TTL monitor hasn't swept MongoDB yet
    with pytest.raises(AuthenticationError):
        svc.verify_and_consume_otp(
            purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
            destination="usera@iws.lk",
            candidate_code=issued.plaintext_value,
            user_id="user-1",
            now=now + timedelta(minutes=6),
        )


def test_otp_attempt_cap_exhausts_token_even_before_expiry():
    svc, _ = _make_service()
    now = datetime.now(timezone.utc) - timedelta(minutes=1)
    issued = svc.issue_otp(
        purpose=AuthTokenPurpose.EMAIL_VERIFY_OTP,
        destination="victim@iws.lk",
        ttl_minutes=10,
        max_attempts=2,
        now=now,
    )
    wrong = "000000" if issued.plaintext_value != "000000" else "999999"

    with pytest.raises(AuthenticationError):
        svc.verify_and_consume_otp(
            purpose=AuthTokenPurpose.EMAIL_VERIFY_OTP,
            destination="victim@iws.lk",
            candidate_code=wrong,
            now=now + timedelta(seconds=5),
        )
    with pytest.raises(AuthenticationError, match="Too many"):
        svc.verify_and_consume_otp(
            purpose=AuthTokenPurpose.EMAIL_VERIFY_OTP,
            destination="victim@iws.lk",
            candidate_code=wrong,
            now=now + timedelta(seconds=6),
        )

    # Once exhausted, even presenting the real code must fail
    with pytest.raises(AuthenticationError):
        svc.verify_and_consume_otp(
            purpose=AuthTokenPurpose.EMAIL_VERIFY_OTP,
            destination="victim@iws.lk",
            candidate_code=issued.plaintext_value,
            now=now + timedelta(seconds=7),
        )


def test_secret_token_purpose_isolation_and_single_use():
    svc, _ = _make_service()
    now = datetime.now(timezone.utc) - timedelta(seconds=10)
    magic = svc.issue_secret_token(
        purpose=AuthTokenPurpose.MAGIC_LOGIN,
        destination="member@iws.lk",
        user_id="u-77",
        ttl_minutes=15,
        now=now,
    )

    with pytest.raises(ValidationError):
        svc.issue_otp(purpose=AuthTokenPurpose.EMAIL_VERIFY_OTP, destination="", ttl_minutes=5)

    # Magic-link secret must NEVER verify under credential recovery purpose
    with pytest.raises(AuthenticationError):
        svc.consume_secret_token(
            purpose=AuthTokenPurpose.CREDENTIAL_RECOVERY,
            raw_value=magic.plaintext_value,
            now=now + timedelta(seconds=2),
        )

    # First consumption succeeds; second replay fails closed
    consumed = svc.consume_secret_token(
        purpose=AuthTokenPurpose.MAGIC_LOGIN,
        raw_value=magic.plaintext_value,
        now=now + timedelta(seconds=3),
    )
    assert consumed.destination == "member@iws.lk"
    assert consumed.user_id == "u-77"
    with pytest.raises(AuthenticationError):
        svc.consume_secret_token(
            purpose=AuthTokenPurpose.MAGIC_LOGIN,
            raw_value=magic.plaintext_value,
            now=now + timedelta(seconds=4),
        )
