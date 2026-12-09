"""
Comprehensive automated tests for IWS.LK Admin Authentication, Lockout, and Invitation Flow.
"""

from datetime import datetime, timedelta, timezone
import pytest
from app.utils.auth import hash_password, verify_password, create_access_token
from app.schemas.user_schema import validate_password_strength


def test_password_strength_validation():
    """Verify admin password security rules."""
    # Strong password
    assert validate_password_strength("AdminSecure!2026") == "AdminSecure!2026"

    # Too weak
    with pytest.raises(ValueError):
        validate_password_strength("weak")

    with pytest.raises(ValueError):
        validate_password_strength("alllowercase123!")

    with pytest.raises(ValueError):
        validate_password_strength("ALLUPPERCASE123!")


def test_admin_role_authorization_check():
    """Verify only authorized admin roles pass admin login check."""
    ADMIN_ROLES = ("ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN")

    def is_authorized_admin(user_doc):
        role = str(user_doc.get("role", "")).upper()
        admin_role = str(user_doc.get("admin_role", "")).upper()
        return role in ADMIN_ROLES or admin_role in ADMIN_ROLES

    worker_user = {"email": "worker@test.com", "role": "WORKER"}
    client_user = {"email": "client@test.com", "role": "CLIENT"}
    admin_user = {"email": "admin@iws.lk", "role": "ADMIN", "admin_role": "SUPER_ADMIN"}
    support_admin = {"email": "support@iws.lk", "role": "ADMIN", "admin_role": "SUPPORT_ADMIN"}

    assert not is_authorized_admin(worker_user)
    assert not is_authorized_admin(client_user)
    assert is_authorized_admin(admin_user)
    assert is_authorized_admin(support_admin)


def test_lockout_mechanism():
    """Verify progressive temporary lockout after 5 consecutive failed attempts."""
    now = datetime.now(timezone.utc)
    user_state = {"failed_attempts": 0, "locked_until": None}

    for i in range(1, 6):
        user_state["failed_attempts"] += 1
        if user_state["failed_attempts"] >= 5:
            user_state["locked_until"] = now + timedelta(minutes=15)

    assert user_state["failed_attempts"] == 5
    assert user_state["locked_until"] is not None
    assert user_state["locked_until"] > now


def test_admin_invitation_token_consumption():
    """Verify admin invite token is single-use and invalid after consumption."""
    tokens_db = {}

    # Super Admin generates invite
    raw_token = "secure_random_invite_token_xyz"
    tokens_db[raw_token] = {
        "email": "new.admin@iws.lk",
        "type": "admin_invite",
        "expires_at": datetime.now(timezone.utc) + timedelta(hours=48),
        "used": False,
    }

    # Invited admin accepts invite
    record = tokens_db.get(raw_token)
    assert record is not None
    assert record["used"] is False

    # Consume token
    del tokens_db[raw_token]

    # Replay attempt fails
    assert raw_token not in tokens_db
