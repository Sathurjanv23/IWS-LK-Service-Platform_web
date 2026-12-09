"""Pure Identity & Access domain entities and invariants."""

from dataclasses import dataclass
from enum import Enum

from app.shared.errors import AuthorizationError, ValidationError


class UserRole(str, Enum):
    CLIENT = "CLIENT"
    WORKER = "WORKER"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"


class AccountStatus(str, Enum):
    PENDING_VERIFICATION = "PendingVerification"
    ACTIVE = "Active"
    SUSPENDED = "Suspended"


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

    def ensure_active(self) -> None:
        if self.status == AccountStatus.SUSPENDED:
            raise AuthorizationError("Your account has been suspended")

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
