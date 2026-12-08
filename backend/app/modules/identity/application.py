"""Application use cases for Identity & User Profile management."""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.modules.identity.repositories import UserRepository
from app.shared.context import ActorContext
from app.shared.errors import AuthorizationError, NotFoundError, ValidationError


_REDACTED_USER_KEYS = ("password", "otp_hash", "reset_token", "magic_token")


def _sanitize_user(doc: Dict[str, Any]) -> Dict[str, Any]:
    out = {k: v for k, v in doc.items() if k not in _REDACTED_USER_KEYS}
    if "_id" in out:
        out["id"] = str(out.pop("_id"))
    return out


@dataclass(frozen=True)
class UpdateUserProfileCommand:
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    district: Optional[str] = None
    town: Optional[str] = None
    bio: Optional[str] = None


class IdentityProfileService:
    def __init__(self, user_repo: UserRepository) -> None:
        self._users = user_repo

    def get_profile(self, actor: ActorContext) -> Dict[str, Any]:
        user = self._users.get_by_id(actor.user_id)
        if not user:
            raise NotFoundError("User profile not found")
        if user.get("status") == "Suspended":
            raise AuthorizationError("Your account has been suspended")
        return _sanitize_user(user)

    def update_profile(self, actor: ActorContext, cmd: UpdateUserProfileCommand) -> Dict[str, Any]:
        if actor.status == "Suspended":
            raise AuthorizationError("Your account has been suspended")
        updates: Dict[str, Any] = {}
        for field in ("first_name", "last_name", "phone", "district", "town", "bio"):
            val = getattr(cmd, field)
            if val is not None:
                cleaned = val.strip()
                if field in ("first_name", "last_name") and not cleaned:
                    raise ValidationError(f"{field} cannot be empty")
                updates[field] = cleaned
        if not updates:
            raise ValidationError("No update data provided")
        updated = self._users.update_profile(actor.user_id, updates)
        if not updated:
            raise NotFoundError("User profile not found")
        return _sanitize_user(updated)
