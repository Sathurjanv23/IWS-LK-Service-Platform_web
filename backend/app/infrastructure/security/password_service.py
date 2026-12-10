"""Argon2id password hashing and explicit SEC-005 legacy bcrypt compatibility."""

import threading
from dataclasses import dataclass
from typing import Optional

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.modules.identity.domain import HashScheme
from app.modules.identity.password_policy import MAX_PASSWORD_BYTES
from app.shared.errors import ValidationError


@dataclass(frozen=True)
class Argon2Parameters:
    """Memory-hard Argon2id parameters and concurrency ceiling."""

    time_cost: int = 3
    memory_cost: int = 65536
    parallelism: int = 1
    hash_len: int = 32
    salt_len: int = 16
    max_concurrent: int = 8

    def __post_init__(self) -> None:
        if self.time_cost < 1 or self.memory_cost < 1024 or self.parallelism < 1:
            raise ValidationError("Argon2 parameters are below safe minimum bounds")
        if self.max_concurrent < 1:
            raise ValidationError("max_concurrent must be at least 1")


@dataclass(frozen=True)
class PasswordVerificationResult:
    """Outcome of password verification with explicit rehash and SEC-005 flags."""

    valid: bool
    needs_rehash: bool
    scheme: HashScheme
    legacy_length_exceeded: bool = False


class Argon2PasswordService:
    """Memory-hard Argon2id hashing and verification service with bounded concurrency."""

    def __init__(self, params: Optional[Argon2Parameters] = None) -> None:
        self.parameters = params or Argon2Parameters()
        self._semaphore = threading.BoundedSemaphore(value=self.parameters.max_concurrent)
        self._hasher = PasswordHasher(
            time_cost=self.parameters.time_cost,
            memory_cost=self.parameters.memory_cost,
            parallelism=self.parameters.parallelism,
            hash_len=self.parameters.hash_len,
            salt_len=self.parameters.salt_len,
            type=Type.ID,
        )

    def hash_password(self, password: str) -> str:
        """Hash a UTF-8 password with Argon2id without 72-byte truncation."""
        if not isinstance(password, str) or not password:
            raise ValidationError("Password cannot be empty")
        if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValidationError(f"Password must not exceed {MAX_PASSWORD_BYTES} UTF-8 bytes")
        with self._semaphore:
            return self._hasher.hash(password)

    def verify(self, password: str, encoded_hash: str) -> PasswordVerificationResult:
        """Verify password against an Argon2id hash without raising on mismatch/corruption."""
        scheme = HashScheme.detect(encoded_hash)
        if not isinstance(password, str) or not password or not encoded_hash:
            return PasswordVerificationResult(valid=False, needs_rehash=False, scheme=scheme)
        if scheme != HashScheme.ARGON2ID:
            return PasswordVerificationResult(valid=False, needs_rehash=False, scheme=scheme)

        try:
            with self._semaphore:
                self._hasher.verify(encoded_hash, password)
                needs_rehash = self._hasher.check_needs_rehash(encoded_hash)
            return PasswordVerificationResult(
                valid=True,
                needs_rehash=bool(needs_rehash),
                scheme=HashScheme.ARGON2ID,
            )
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return PasswordVerificationResult(valid=False, needs_rehash=False, scheme=scheme)


_CALIBRATION_SEGMENTS = ("iws", "timing", "calibration", "probe")


class CompositePasswordService:
    """Unified password service: Argon2id primary + explicit SEC-005 legacy bcrypt compatibility."""

    def __init__(self, argon2_service: Optional[Argon2PasswordService] = None) -> None:
        self._argon2 = argon2_service or Argon2PasswordService()
        self._calibration_digest: Optional[str] = None
        self._calibration_lock = threading.Lock()

    def hash_password(self, password: str) -> str:
        """Always hash new or upgraded credentials with Argon2id."""
        return self._argon2.hash_password(password)

    def verify_dummy(self, candidate: str) -> None:
        """Perform bounded Argon2id verification work to reduce user-existence timing leaks."""
        if self._calibration_digest is None:
            with self._calibration_lock:
                if self._calibration_digest is None:
                    self._calibration_digest = self._argon2.hash_password("-".join(_CALIBRATION_SEGMENTS))
        probe = candidate if isinstance(candidate, str) and candidate else "calibration-probe"
        self._argon2.verify(probe[:MAX_PASSWORD_BYTES], self._calibration_digest)

    def verify(self, password: str, encoded_hash: str) -> PasswordVerificationResult:
        """Verify Argon2id or legacy <=72-byte bcrypt credentials safely without truncation."""
        scheme = HashScheme.detect(encoded_hash)
        if not isinstance(password, str) or not password or not encoded_hash:
            return PasswordVerificationResult(valid=False, needs_rehash=False, scheme=scheme)

        if scheme == HashScheme.ARGON2ID:
            return self._argon2.verify(password, encoded_hash)

        if scheme == HashScheme.BCRYPT:
            raw_bytes = password.encode("utf-8")
            if len(raw_bytes) > 72:
                # Reject >72-byte passwords for legacy bcrypt rather than silently truncating (SEC-005).
                return PasswordVerificationResult(
                    valid=False,
                    needs_rehash=False,
                    scheme=HashScheme.BCRYPT,
                    legacy_length_exceeded=True,
                )
            try:
                with self._argon2._semaphore:
                    matched = bcrypt.checkpw(raw_bytes, encoded_hash.encode("utf-8"))
            except (ValueError, TypeError):
                return PasswordVerificationResult(
                    valid=False,
                    needs_rehash=False,
                    scheme=HashScheme.BCRYPT,
                )
            return PasswordVerificationResult(
                valid=bool(matched),
                needs_rehash=bool(matched),
                scheme=HashScheme.BCRYPT,
            )

        return PasswordVerificationResult(valid=False, needs_rehash=False, scheme=scheme)
