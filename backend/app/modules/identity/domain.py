"""Pure Identity & Access domain entities and invariants."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Dict, FrozenSet, Optional, Tuple

from app.shared.errors import (
    AuthorizationError,
    ConflictError,
    DomainRuleError,
    InvalidStateTransitionError,
    ValidationError,
)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class UserRole(str, Enum):
    CLIENT = "CLIENT"
    WORKER = "WORKER"
    BUSINESS = "BUSINESS"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"
    SUPPORT_ADMIN = "SUPPORT_ADMIN"
    VERIFICATION_ADMIN = "VERIFICATION_ADMIN"


PRIVILEGED_ROLES: Tuple[UserRole, ...] = (
    UserRole.ADMIN,
    UserRole.SUPER_ADMIN,
    UserRole.SUPPORT_ADMIN,
    UserRole.VERIFICATION_ADMIN,
)


def is_privileged_role(role: UserRole | str) -> bool:
    """Return True if a role string or enum holds administrative privileges."""
    try:
        parsed = role if isinstance(role, UserRole) else UserRole(str(role).strip().upper())
    except ValueError:
        return False
    return parsed in PRIVILEGED_ROLES


class AccountStatus(str, Enum):
    PENDING_VERIFICATION = "PendingVerification"
    ACTIVE = "Active"
    SUSPENDED = "Suspended"
    DISABLED = "Disabled"

    @classmethod
    def parse(cls, raw: Optional[str]) -> "AccountStatus":
        cleaned = (raw or "PendingVerification").strip()
        aliases = {
            "pending": cls.PENDING_VERIFICATION,
            "pendingverification": cls.PENDING_VERIFICATION,
            "pending_verification": cls.PENDING_VERIFICATION,
            "active": cls.ACTIVE,
            "suspended": cls.SUSPENDED,
            "disabled": cls.DISABLED,
        }
        mapped = aliases.get(cleaned.lower())
        if mapped is not None:
            return mapped
        raise ValidationError(f"Unsupported account status '{raw}'")


_ALLOWED_STATUS_TRANSITIONS: Dict[AccountStatus, FrozenSet[AccountStatus]] = {
    AccountStatus.PENDING_VERIFICATION: frozenset({
        AccountStatus.ACTIVE,
        AccountStatus.SUSPENDED,
        AccountStatus.DISABLED,
    }),
    AccountStatus.ACTIVE: frozenset({
        AccountStatus.SUSPENDED,
        AccountStatus.DISABLED,
    }),
    AccountStatus.SUSPENDED: frozenset({
        AccountStatus.ACTIVE,
        AccountStatus.DISABLED,
    }),
    AccountStatus.DISABLED: frozenset({
        AccountStatus.ACTIVE,
    }),
}


@dataclass(frozen=True)
class LoginThrottleState:
    """Temporary login failure throttling separate from permanent account suspension."""

    failed_attempts: int = 0
    locked_until: Optional[datetime] = None
    max_attempts: int = 5
    lock_minutes: int = 15

    @staticmethod
    def _utc(ts: datetime) -> datetime:
        return ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)

    def is_throttled(self, now: Optional[datetime] = None) -> bool:
        if self.locked_until is None:
            return False
        current = self._utc(now or datetime.now(timezone.utc))
        return self._utc(self.locked_until) > current

    def remaining_seconds(self, now: Optional[datetime] = None) -> int:
        if not self.is_throttled(now):
            return 0
        current = self._utc(now or datetime.now(timezone.utc))
        locked = self._utc(self.locked_until)  # type: ignore[arg-type]
        return max(1, int((locked - current).total_seconds()))

    def record_failure(self, now: Optional[datetime] = None) -> "LoginThrottleState":
        current = self._utc(now or datetime.now(timezone.utc))
        if self.locked_until is not None and not self.is_throttled(current):
            attempts = 1
            locked_until: Optional[datetime] = (
                current + timedelta(minutes=self.lock_minutes)
                if attempts >= self.max_attempts
                else None
            )
            return LoginThrottleState(
                failed_attempts=attempts,
                locked_until=locked_until,
                max_attempts=self.max_attempts,
                lock_minutes=self.lock_minutes,
            )

        attempts = max(0, self.failed_attempts) + 1
        locked_until = self.locked_until
        if attempts >= self.max_attempts:
            locked_until = current + timedelta(minutes=self.lock_minutes)
        return LoginThrottleState(
            failed_attempts=attempts,
            locked_until=locked_until,
            max_attempts=self.max_attempts,
            lock_minutes=self.lock_minutes,
        )

    def reset(self) -> "LoginThrottleState":
        return LoginThrottleState(
            failed_attempts=0,
            locked_until=None,
            max_attempts=self.max_attempts,
            lock_minutes=self.lock_minutes,
        )


class HashScheme(str, Enum):
    ARGON2ID = "argon2id"
    BCRYPT = "bcrypt"
    NONE = "none"

    @classmethod
    def detect(cls, password_hash: Optional[str]) -> "HashScheme":
        raw = (password_hash or "").strip()
        if not raw:
            return cls.NONE
        if raw.startswith("$argon2id$"):
            return cls.ARGON2ID
        if raw.startswith(("$2a$", "$2b$", "$2y$")):
            return cls.BCRYPT
        return cls.NONE


class ExternalProvider(str, Enum):
    GOOGLE = "google"


@dataclass(frozen=True)
class EmailAddress:
    """Normalized, validated email value object with PII-safe masking."""

    value: str

    @classmethod
    def parse(cls, raw: str) -> "EmailAddress":
        normalized = (raw or "").strip().lower()
        if not normalized or len(normalized) > 254 or not _EMAIL_RE.match(normalized):
            raise ValidationError("Invalid email address format")
        return cls(value=normalized)

    def masked(self) -> str:
        local, _, domain = self.value.partition("@")
        prefix = local[:1] if local else "*"
        return f"{prefix}***@{domain}"


@dataclass(frozen=True)
class AuthCredential:
    """Typed password credential representation preserving legacy bcrypt state."""

    password_hash: Optional[str] = None
    scheme: HashScheme = HashScheme.NONE
    security_version: int = 1
    updated_at: Optional[datetime] = None

    @classmethod
    def from_hash(
        cls,
        password_hash: Optional[str],
        *,
        security_version: int = 1,
        updated_at: Optional[datetime] = None,
    ) -> "AuthCredential":
        cleaned = (password_hash or "").strip() or None
        scheme = HashScheme.detect(cleaned)
        return cls(
            password_hash=cleaned,
            scheme=scheme,
            security_version=max(1, int(security_version)),
            updated_at=updated_at,
        )

    @property
    def has_password(self) -> bool:
        return bool(self.password_hash) and self.scheme != HashScheme.NONE

    @property
    def needs_rehash(self) -> bool:
        return self.scheme == HashScheme.BCRYPT


@dataclass(frozen=True)
class ExternalIdentity:
    """Linked external OAuth/OIDC provider binding scoped by provider + stable subject."""

    provider: ExternalProvider
    provider_subject: str
    email: EmailAddress
    email_verified: bool = True
    linked_at: Optional[datetime] = None

    def __post_init__(self) -> None:
        if not self.provider_subject or not self.provider_subject.strip():
            raise ValidationError("External provider subject identifier cannot be empty")
        if self.linked_at is not None and self.linked_at.tzinfo is None:
            object.__setattr__(self, "linked_at", self.linked_at.replace(tzinfo=timezone.utc))


@dataclass(frozen=True)
class AccountVerificationState:
    """Explicit account verification state tracking method and timestamp."""

    email_verified: bool = False
    verified_at: Optional[datetime] = None
    verification_method: str = "otp"

    def mark_verified(self, *, at: Optional[datetime] = None, method: str = "otp") -> "AccountVerificationState":
        ts = at or datetime.now(timezone.utc)
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return AccountVerificationState(
            email_verified=True,
            verified_at=ts,
            verification_method=method.strip() or "otp",
        )


@dataclass
class UserEntity:
    id: str
    email: str
    first_name: str
    last_name: str
    role: UserRole
    status: AccountStatus = AccountStatus.ACTIVE
    district: str = ""
    town: str = ""
    phone: str = ""
    bio: str = ""
    avatar_url: str = ""
    verification: AccountVerificationState = field(default_factory=AccountVerificationState)
    credential: Optional[AuthCredential] = None
    external_identities: Tuple[ExternalIdentity, ...] = ()
    admin_role: Optional[str] = None
    throttle: LoginThrottleState = field(default_factory=LoginThrottleState)

    def __post_init__(self) -> None:
        self.email = EmailAddress.parse(self.email).value
        if isinstance(self.status, str) and not isinstance(self.status, AccountStatus):
            self.status = AccountStatus.parse(self.status)

    @property
    def email_address(self) -> EmailAddress:
        return EmailAddress(value=self.email)

    @property
    def is_privileged(self) -> bool:
        if is_privileged_role(self.role):
            return True
        if self.admin_role:
            return is_privileged_role(self.admin_role)
        return False

    def ensure_active(self) -> None:
        if self.status == AccountStatus.SUSPENDED:
            raise AuthorizationError("Your account has been suspended")
        if self.status == AccountStatus.DISABLED:
            raise AuthorizationError("Your account has been disabled")

    def ensure_can_authenticate(self, now: Optional[datetime] = None) -> None:
        """Enforce account lifecycle and temporary login throttling before credential issue."""
        self.ensure_active()
        if self.status == AccountStatus.PENDING_VERIFICATION or not self.verification.email_verified:
            raise AuthorizationError("Please verify your email before logging in")
        if self.throttle.is_throttled(now):
            raise AuthorizationError("Account temporarily throttled due to failed login attempts")

    def transition_status(self, target: AccountStatus, *, by_admin: bool = False) -> None:
        """Transition account status cleanly while blocking automatic reactivation of suspended/disabled users."""
        if self.status == target:
            return
        allowed = _ALLOWED_STATUS_TRANSITIONS.get(self.status, frozenset())
        if target not in allowed:
            raise InvalidStateTransitionError(
                f"Cannot transition account from {self.status.value} to {target.value}"
            )
        if self.status in (AccountStatus.SUSPENDED, AccountStatus.DISABLED) and not by_admin:
            raise AuthorizationError(
                f"Account in {self.status.value} state cannot be automatically reactivated"
            )
        self.status = target

    def activate_after_verification(self, *, at: Optional[datetime] = None, method: str = "otp") -> None:
        """Complete email verification without automatically reactivating suspended or disabled accounts."""
        if self.status in (AccountStatus.SUSPENDED, AccountStatus.DISABLED):
            raise AuthorizationError(
                f"Account in {self.status.value} state cannot be activated via verification"
            )
        self.verification = self.verification.mark_verified(at=at, method=method)
        if self.status == AccountStatus.PENDING_VERIFICATION:
            self.transition_status(AccountStatus.ACTIVE)

    def link_external_identity(self, identity: ExternalIdentity) -> None:
        """Bind a verified external provider identity without silent cross-subject overwrite."""
        if not identity.email_verified:
            raise DomainRuleError("Cannot link an external identity without a verified email address")
        for existing in self.external_identities:
            if existing.provider == identity.provider and existing.provider_subject != identity.provider_subject:
                raise ConflictError(f"A different {identity.provider.value} account is already linked")
            if existing.provider == identity.provider and existing.provider_subject == identity.provider_subject:
                return
        self.external_identities = (*self.external_identities, identity)

    def unlink_external_identity(self, provider: ExternalProvider) -> None:
        """Remove external link only if another usable authentication factor remains."""
        remaining = tuple(item for item in self.external_identities if item.provider != provider)
        if len(remaining) == len(self.external_identities):
            raise DomainRuleError(f"No {provider.value} identity is linked to this account")
        has_password = bool(self.credential and self.credential.has_password)
        if not has_password and not remaining:
            raise DomainRuleError("Cannot remove your last authentication method without setting a password first")
        self.external_identities = remaining

    def update_profile(self, *, first_name: str | None = None, last_name: str | None = None,
                       phone: str | None = None, district: str | None = None,
                       town: str | None = None, bio: str | None = None) -> None:
        if first_name is not None:
            cleaned = first_name.strip()
            if not cleaned:
                raise ValidationError("First name cannot be empty")
            self.first_name = cleaned
        if last_name is not None:
            cleaned = last_name.strip()
            if not cleaned:
                raise ValidationError("Last name cannot be empty")
            self.last_name = cleaned
        if phone is not None:
            self.phone = phone.strip()
        if district is not None:
            self.district = district.strip()
        if town is not None:
            self.town = town.strip()
        if bio is not None:
            self.bio = bio.strip()
