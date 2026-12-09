"""Security infrastructure exports with lazy legacy compatibility delegation."""

from typing import TYPE_CHECKING, Any

from app.infrastructure.security.cookies import (
    clear_session_cookies,
    generate_csrf_value,
    set_session_cookies,
)
from app.infrastructure.security.jwt_service import (
    AccessTokenService,
    DecodedToken,
    TokenUse,
)
from app.infrastructure.security.password_service import (
    Argon2Parameters,
    Argon2PasswordService,
    CompositePasswordService,
    PasswordVerificationResult,
)

if TYPE_CHECKING:
    from app.utils.auth import (
        create_access_token,
        get_current_user,
        hash_password,
        require_roles,
        verify_password,
    )

_LEGACY_AUTH_EXPORTS = frozenset(
    {
        "hash_password",
        "verify_password",
        "create_access_token",
        "get_current_user",
        "require_roles",
    }
)


def __getattr__(name: str) -> Any:
    if name in _LEGACY_AUTH_EXPORTS:
        from app.utils import auth as legacy_auth

        return getattr(legacy_auth, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AccessTokenService",
    "Argon2Parameters",
    "Argon2PasswordService",
    "CompositePasswordService",
    "DecodedToken",
    "PasswordVerificationResult",
    "TokenUse",
    "clear_session_cookies",
    "generate_csrf_value",
    "set_session_cookies",
    "hash_password",
    "verify_password",
    "create_access_token",
    "get_current_user",
    "require_roles",
]
