"""Application use cases for Identity & User Profile management."""

from dataclasses import dataclass
from typing import Any, Dict, Optional

from app.modules.authorization import (
    AuthorizationPolicyEngine,
    Permission,
    PolicyContext,
    PolicyPrincipal,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
)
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
    """Application use cases for reading and updating user profile information."""

    def __init__(self, user_repo: UserRepository) -> None:
        self._users = user_repo
        self._policy_engine = AuthorizationPolicyEngine()

    @staticmethod
    def _principal_from_actor(actor: ActorContext) -> PolicyPrincipal:
        return PolicyPrincipal.from_legacy_user(
            user_id=actor.user_id,
            role=actor.role,
            admin_role=actor.admin_role,
            account_status=actor.status,
            policy_version=actor.policy_version,
            recent_auth_verified=actor.recent_auth_verified,
        )

    def get_profile(
        self,
        actor: ActorContext,
        *,
        target_user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        target_uid = (target_user_id or actor.user_id or "").strip()
        self._policy_engine.enforce(
            self._principal_from_actor(actor),
            PolicyContext(
                permission=Permission.PROFILE_READ,
                relationship=RelationshipPredicate.ADMIN_OR_SELF,
                facts=ResourceFacts(
                    resource_type=ResourceType.PROFILE,
                    resource_id=target_uid,
                    owner_id=target_uid,
                    target_user_id=target_uid,
                ),
            ),
        )
        user = self._users.get_by_id(target_uid)
        if not user:
            raise NotFoundError("User profile not found")
        if user.get("status") == "Suspended":
            raise AuthorizationError("Your account has been suspended")
        return _sanitize_user(user)

    def update_profile(
        self,
        actor: ActorContext,
        cmd: UpdateUserProfileCommand,
        *,
        target_user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        target_uid = (target_user_id or actor.user_id or "").strip()
        self._policy_engine.enforce(
            self._principal_from_actor(actor),
            PolicyContext(
                permission=Permission.PROFILE_UPDATE,
                relationship=RelationshipPredicate.ADMIN_OR_SELF,
                facts=ResourceFacts(
                    resource_type=ResourceType.PROFILE,
                    resource_id=target_uid,
                    owner_id=target_uid,
                    target_user_id=target_uid,
                ),
            ),
        )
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
        updated = self._users.update_profile(target_uid, updates)
        if not updated:
            raise NotFoundError("User profile not found")
        return _sanitize_user(updated)
