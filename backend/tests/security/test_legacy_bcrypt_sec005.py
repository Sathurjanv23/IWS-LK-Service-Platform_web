"""Security regression tests for Task 015 SEC-005 legacy bcrypt compatibility."""

import bcrypt
from app.infrastructure.security.password_service import (
    Argon2Parameters,
    Argon2PasswordService,
    CompositePasswordService,
)
from app.modules.identity.domain import HashScheme
from app.utils import auth as auth_utils


def test_legacy_bcrypt_verifies_under_72_bytes_and_flags_rehash():
    fast_argon = Argon2PasswordService(
        Argon2Parameters(time_cost=1, memory_cost=8192, parallelism=1)
    )
    svc = CompositePasswordService(argon2_service=fast_argon)

    legacy_hash = bcrypt.hashpw(b"LegacyUser!2026", bcrypt.gensalt(rounds=4)).decode("utf-8")
    ok = svc.verify("LegacyUser!2026", legacy_hash)
    assert ok.valid is True
    assert ok.needs_rehash is True
    assert ok.scheme == HashScheme.BCRYPT
    assert ok.legacy_length_exceeded is False

    bad = svc.verify("WrongPass!2026", legacy_hash)
    assert bad.valid is False
    assert bad.needs_rehash is False


def test_sec005_blocks_silent_72_byte_truncation_on_legacy_bcrypt():
    fast_argon = Argon2PasswordService(
        Argon2Parameters(time_cost=1, memory_cost=8192, parallelism=1)
    )
    svc = CompositePasswordService(argon2_service=fast_argon)

    prefix_72 = ("X" * 72).encode("utf-8")
    legacy_72_hash = bcrypt.hashpw(prefix_72, bcrypt.gensalt(rounds=4)).decode("utf-8")

    # Exact <=72 byte legacy credential succeeds
    assert svc.verify("X" * 72, legacy_72_hash).valid is True

    # >72 byte candidates sharing first 72 bytes must NEVER silently validate via truncation
    over_a = svc.verify(("X" * 72) + "extra-suffix-a", legacy_72_hash)
    over_b = svc.verify(("X" * 72) + "extra-suffix-b", legacy_72_hash)
    assert over_a.valid is False
    assert over_a.legacy_length_exceeded is True
    assert over_b.valid is False
    assert over_b.legacy_length_exceeded is True

    # Malformed bcrypt string returns False safely without crashing
    assert svc.verify("anything", "$2b$corrupted_hash").valid is False


def test_auth_utils_hashes_with_argon2id_without_truncation():
    long_a = ("P" * 72) + "alpha!1"
    long_b = ("P" * 72) + "beta!2"
    digest = auth_utils.hash_password(long_a)
    assert digest.startswith("$argon2id$")
    assert auth_utils.verify_password(long_a, digest) is True
    assert auth_utils.verify_password(long_b, digest) is False
