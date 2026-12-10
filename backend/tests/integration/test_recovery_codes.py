"""Unit and atomic concurrency tests for Task 043 hashed MFA recovery codes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import mongomock
import pytest
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.modules.identity.recovery_codes import (
    digest_recovery_code,
    generate_recovery_code_set,
    normalize_recovery_code,
)
from app.shared.errors import ValidationError
from bson import ObjectId

_TEST_PEPPER = "task-043-recovery-code-pepper-at-least-32-characters"


def test_recovery_code_generation_formatting_and_user_binding():
    bundle = generate_recovery_code_set(user_id="user-1", pepper=_TEST_PEPPER, count=8)
    assert len(bundle.plaintext_codes) == 8
    assert len(set(bundle.plaintext_codes)) == 8
    assert len(set(bundle.digests)) == 8

    for code, digest in zip(bundle.plaintext_codes, bundle.digests):
        parts = code.split("-")
        assert len(parts) == 3 and all(len(p) == 4 for p in parts)
        assert code not in digest
        assert normalize_recovery_code(code.lower().replace("-", " ")) == code.replace("-", "")
        assert (
            digest_recovery_code(user_id="user-2", raw_code=code, pepper=_TEST_PEPPER)
            != digest
        )

    with pytest.raises(ValidationError):
        normalize_recovery_code("SHORT")
    with pytest.raises(ValidationError):
        normalize_recovery_code("0000-1111-IIII")  # Ambiguous chars excluded


def test_single_use_concurrent_recovery_code_consumption_and_regeneration():
    db = mongomock.MongoClient().db
    uid = ObjectId()
    uid_str = str(uid)
    now = datetime.now(timezone.utc)

    bundle = generate_recovery_code_set(user_id=uid_str, pepper=_TEST_PEPPER, count=8)
    db["users"].insert_one(
        {
            "_id": uid,
            "email": "recovery@iws.lk",
            "mfa_enabled": True,
            "mfa_totp_envelope": "v1.placeholder",
            "mfa_recovery_hashes": list(bundle.digests),
        }
    )

    repo = MongoMfaRepository(db)
    target_code = bundle.plaintext_codes[0]
    target_digest = digest_recovery_code(user_id=uid_str, raw_code=target_code, pepper=_TEST_PEPPER)

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(
            pool.map(lambda _: repo.consume_recovery_hash(uid_str, target_digest, now=now), range(6))
        )
    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 5

    status = repo.get_status(uid_str)
    assert status is not None and status.recovery_codes_remaining == 7
    assert repo.consume_recovery_hash(uid_str, target_digest, now=now) is False

    # Regeneration invalidates all old unused backup codes
    fresh = generate_recovery_code_set(user_id=uid_str, pepper=_TEST_PEPPER, count=8)
    assert repo.replace_recovery_hashes(uid_str, list(fresh.digests), now=now) is True

    old_remaining = digest_recovery_code(
        user_id=uid_str,
        raw_code=bundle.plaintext_codes[1],
        pepper=_TEST_PEPPER,
    )
    assert repo.consume_recovery_hash(uid_str, old_remaining, now=now) is False
    assert repo.consume_recovery_hash(uid_str, fresh.digests[0], now=now) is True
