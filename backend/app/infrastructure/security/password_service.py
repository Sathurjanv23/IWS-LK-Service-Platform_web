"""Argon2id password hashing service with bounded concurrency guard."""

import threading
from dataclasses import dataclass
from typing import Optional

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.modules.identity.domain import HashScheme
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
    """Outcome of password verification with explicit rehash signal."""

    valid: bool
    needs_rehash: bool
    scheme: HashScheme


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
