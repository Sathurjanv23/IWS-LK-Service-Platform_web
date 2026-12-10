"""Pure OAuth/OIDC domain logic: PKCE generation and account-merge safety policies."""

import base64
import hashlib
import secrets
from dataclasses import dataclass
from enum import Enum
from typing import Any, Mapping, Optional, Tuple

from app.modules.identity.domain import is_privileged_role
from app.shared.errors import AuthorizationError, ConflictError, ValidationError


class OAuthActionKind(str, Enum):
    LOGIN_EXISTING = "login_existing"
    LINK_LEGACY_SOCIAL = "link_legacy_social"
    CREATE_NEW_USER = "create_new_user"


@dataclass(frozen=True)
class VerifiedOidcProfile:
    """Normalized claims extracted from a cryptographically verified OIDC assertion."""

    provider: str
    provider_subject: str
    email: str
    email_verified: bool
    given_name: str = ""
    family_name: str = ""
    picture_url: Optional[str] = None


def generate_pkce_pair(num_bytes: int = 48) -> Tuple[str, str]:
    """Generate RFC 7636 PKCE ``(code_verifier, s256_code_challenge)``."""
    if num_bytes < 32:
        raise ValidationError("PKCE verifier entropy must be at least 32 bytes")
    verifier = secrets.token_urlsafe(num_bytes)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _has_linked_provider_subject(user: Mapping[str, Any], *, provider: str, subject: str) -> bool:
    if provider == "google" and user.get("google_id") == subject:
        return True
    for link in user.get("external_identities") or ():
        if (
            isinstance(link, Mapping)
            and str(link.get("provider") or "").lower() == provider
            and str(link.get("provider_subject") or "") == subject
        ):
            return True
    return False


def evaluate_oauth_login_policy(
    *,
    profile: VerifiedOidcProfile,
    user_by_subject: Optional[Mapping[str, Any]],
    user_by_email: Optional[Mapping[str, Any]],
) -> Tuple[OAuthActionKind, Optional[Mapping[str, Any]]]:
    """Enforce OAuth account-merge protections against privileged or unlinked password accounts."""
    if not profile.email_verified or not profile.provider_subject.strip() or not profile.email.strip():
        raise ValidationError("Verified provider identity and verified email are required")

    target = user_by_subject
    if target is not None:
        role_val = str(target.get("role") or "")
        admin_role_val = str(target.get("admin_role") or "")
        if is_privileged_role(role_val) or is_privileged_role(admin_role_val):
            raise AuthorizationError("Privileged administrative accounts must use password/MFA sign-in")
        status_val = str(target.get("status") or "")
        if status_val in {"Suspended", "Disabled"}:
            raise AuthorizationError(f"Account is {status_val.lower()}")
        return OAuthActionKind.LOGIN_EXISTING, target

    if user_by_email is not None:
        role_val = str(user_by_email.get("role") or "")
        admin_role_val = str(user_by_email.get("admin_role") or "")
        if is_privileged_role(role_val) or is_privileged_role(admin_role_val):
            raise AuthorizationError("Privileged administrative accounts cannot auto-link OAuth logins")
        status_val = str(user_by_email.get("status") or "")
        if status_val in {"Suspended", "Disabled"}:
            raise AuthorizationError(f"Account is {status_val.lower()}")

        if _has_linked_provider_subject(
            user_by_email,
            provider=profile.provider,
            subject=profile.provider_subject,
        ):
            return OAuthActionKind.LOGIN_EXISTING, user_by_email

        has_local_credential = bool(user_by_email.get("password"))
        existing_google_id = user_by_email.get("google_id")
        if has_local_credential or (existing_google_id and existing_google_id != profile.provider_subject):
            raise ConflictError(
                "An existing account with this email requires password sign-in before linking Google."
            )
        return OAuthActionKind.LINK_LEGACY_SOCIAL, user_by_email

    return OAuthActionKind.CREATE_NEW_USER, None


def ensure_unlink_keeps_auth_factor(
    user: Mapping[str, Any],
    *,
    provider: str,
    active_passkey_count: int = 0,
) -> None:
    """Prevent users from locking themselves out by removing their sole authentication method."""
    has_local_credential = bool(str(user.get("password") or "").strip())
    other_external = [
        link
        for link in (user.get("external_identities") or ())
        if isinstance(link, Mapping) and str(link.get("provider") or "").lower() != provider.lower()
    ]
    legacy_google = provider.lower() != "google" and bool(str(user.get("google_id") or "").strip())
    has_passkey = active_passkey_count > 0 or bool(user.get("passkeys"))
    if not has_local_credential and not other_external and not legacy_google and not has_passkey:
        raise ValidationError(
            "Cannot remove your only sign-in method. Set a password or keep another login method first."
        )
