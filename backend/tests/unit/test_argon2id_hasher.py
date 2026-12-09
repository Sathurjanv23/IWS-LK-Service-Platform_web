"""Unit tests for Task 013 Argon2id password hasher and concurrency guard."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from app.infrastructure.security.password_service import Argon2Parameters, Argon2PasswordService
from app.modules.identity.domain import HashScheme
from app.shared.errors import ValidationError


def test_argon2id_hashes_without_72_byte_truncation_and_supports_utf8():
    svc = Argon2PasswordService(
        Argon2Parameters(time_cost=1, memory_cost=16384, parallelism=1, max_concurrent=4)
    )
    prefix = "A" * 72
    p1 = prefix + "alpha-සිංහල-தமிழ்!"
    p2 = prefix + "beta-සිංහල-தமிழ்!"

    encoded = svc.hash_password(p1)
    assert encoded.startswith("$argon2id$")

    ok = svc.verify(p1, encoded)
    assert ok.valid is True
    assert ok.needs_rehash is False
    assert ok.scheme == HashScheme.ARGON2ID

    mismatch = svc.verify(p2, encoded)
    assert mismatch.valid is False


def test_argon2id_detects_parameter_upgrade_and_handles_invalid_hashes():
    weak_svc = Argon2PasswordService(
        Argon2Parameters(time_cost=1, memory_cost=8192, parallelism=1)
    )
    strong_svc = Argon2PasswordService(
        Argon2Parameters(time_cost=2, memory_cost=16384, parallelism=1)
    )
    digest = weak_svc.hash_password("SecurePassphrase!2026")
    res = strong_svc.verify("SecurePassphrase!2026", digest)
    assert res.valid is True
    assert res.needs_rehash is True

    assert strong_svc.verify("x", "not-a-valid-hash").valid is False
    assert strong_svc.verify("", digest).valid is False
    with pytest.raises(ValidationError):
        strong_svc.hash_password("")


def test_argon2id_bounded_concurrency_execution():
    svc = Argon2PasswordService(
        Argon2Parameters(time_cost=1, memory_cost=8192, parallelism=1, max_concurrent=2)
    )
    digest = svc.hash_password("ConcurrentPass!123")
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda _: svc.verify("ConcurrentPass!123", digest).valid, range(6)))
    assert all(results)
