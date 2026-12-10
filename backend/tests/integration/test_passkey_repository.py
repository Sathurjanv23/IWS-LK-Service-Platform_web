"""Unit and persistence tests for Task 046 WebAuthn passkey domain and repository."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import mongomock
import pytest
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.passkey_repository import MongoPasskeyRepository
from app.modules.identity.webauthn_domain import (
    PasskeyCredentialEntity,
    validate_sign_count_progression,
)
from app.shared.errors import AuthenticationError, DuplicateResourceError


def test_sign_count_progression_supports_synced_zero_and_blocks_rollbacks():
    validate_sign_count_progression(0, 0)
    validate_sign_count_progression(0, 1)
    validate_sign_count_progression(3, 4)

    with pytest.raises(AuthenticationError, match="anomaly"):
        validate_sign_count_progression(5, 5)
    with pytest.raises(AuthenticationError, match="anomaly"):
        validate_sign_count_progression(5, 2)


def test_mongo_passkey_repository_crud_ownership_and_atomic_counter():
    db = mongomock.MongoClient()["iws_passkey_repo_test"]
    ensure_indexes(db)
    repo = MongoPasskeyRepository(db)
    now = datetime.now(timezone.utc)

    synced = repo.create_credential(
        PasskeyCredentialEntity(
            credential_id="cred-synced-1",
            user_id="user-a",
            public_key_b64="cHVibGljLWtleQ",
            sign_count=0,
            transports=("internal", "hybrid"),
            device_name="iCloud Keychain",
            backup_eligible=True,
            backup_state=True,
            created_at=now,
        )
    )
    assert synced.is_active is True
    assert repo.record_assertion_use("cred-synced-1", previous_sign_count=0, new_sign_count=0, now=now) is True

    # Duplicate credential_id rejected atomically
    with pytest.raises(DuplicateResourceError):
        repo.create_credential(
            PasskeyCredentialEntity(
                credential_id="cred-synced-1",
                user_id="user-b",
                public_key_b64="b3RoZXI",
                created_at=now,
            )
        )

    # Hardware token counter updates use compare-and-swap
    repo.create_credential(
        PasskeyCredentialEntity(
            credential_id="cred-hw-1",
            user_id="user-a",
            public_key_b64="aHcta2V5",
            sign_count=10,
            device_name="YubiKey",
            created_at=now,
        )
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: repo.record_assertion_use(
                    "cred-hw-1",
                    previous_sign_count=10,
                    new_sign_count=11,
                    now=now,
                ),
                range(4),
            )
        )
    assert results.count(True) == 1
    assert results.count(False) == 3

    # Cross-user revoke blocked; owner revoke succeeds cleanly
    assert repo.revoke_for_user("cred-hw-1", user_id="user-b", now=now) is False
    assert repo.revoke_for_user("cred-hw-1", user_id="user-a", now=now) is True
    assert repo.get_active_by_credential_id("cred-hw-1") is None
    assert [c.credential_id for c in repo.list_active_for_user("user-a")] == ["cred-synced-1"]
