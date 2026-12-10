"""Integration tests for MongoAuthTokenRepository atomic consumption and invalidation."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import mongomock
from app.infrastructure.database.repositories import MongoAuthTokenRepository
from app.modules.identity.token_domain import AuthTokenPurpose
from app.modules.identity.token_service import AuthTokenService

INT_PEPPER = "integration-token-pepper-at-least-32-chars"


def test_concurrent_token_consumption_allows_exactly_one_winner():
    db = mongomock.MongoClient().db
    repo = MongoAuthTokenRepository(db)
    svc = AuthTokenService(repo, pepper=INT_PEPPER)
    now = datetime.now(timezone.utc) - timedelta(seconds=5)

    issued = svc.issue_secret_token(
        purpose=AuthTokenPurpose.CREDENTIAL_RECOVERY,
        destination="race-token@iws.lk",
        user_id="uid-99",
        ttl_minutes=15,
        now=now,
    )

    def _attempt():
        try:
            svc.consume_secret_token(
                purpose=AuthTokenPurpose.CREDENTIAL_RECOVERY,
                raw_value=issued.plaintext_value,
                now=now + timedelta(seconds=1),
            )
            return "won"
        except Exception:
            return "rejected"

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(lambda _: _attempt(), range(6)))

    assert outcomes.count("won") == 1
    assert outcomes.count("rejected") == 5


def test_reissuing_for_same_user_invalidates_prior_active_destination_tokens():
    db = mongomock.MongoClient().db
    repo = MongoAuthTokenRepository(db)
    svc = AuthTokenService(repo, pepper=INT_PEPPER)
    now = datetime.now(timezone.utc) - timedelta(seconds=10)

    first = svc.issue_otp(
        purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
        destination="first-new@iws.lk",
        user_id="uid-swap",
        ttl_minutes=5,
        now=now,
    )
    second = svc.issue_otp(
        purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
        destination="second-new@iws.lk",
        user_id="uid-swap",
        ttl_minutes=5,
        now=now + timedelta(seconds=2),
    )

    assert db["auth_tokens"].count_documents({"user_id": "uid-swap", "used_at": None}) == 1
    assert repo.get_active(
        purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
        destination="first-new@iws.lk",
        user_id="uid-swap",
    ) is None
    assert first.plaintext_value != ""
    consumed = svc.verify_and_consume_otp(
        purpose=AuthTokenPurpose.EMAIL_CHANGE_OTP,
        destination="second-new@iws.lk",
        candidate_code=second.plaintext_value,
        user_id="uid-swap",
        now=now + timedelta(seconds=3),
    )
    assert consumed.token_id == second.entity.token_id
