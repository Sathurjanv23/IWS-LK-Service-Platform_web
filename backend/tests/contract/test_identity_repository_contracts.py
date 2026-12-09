"""Contract tests for Task 006 identity repository protocols and invariants."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.modules.identity.domain import (
    AccountStatus,
    EmailAddress,
    ExternalIdentity,
    ExternalProvider,
    LoginThrottleState,
)
from app.modules.identity.repositories import (
    ExternalIdentityRepository,
    IdentityCredentialRepository,
    IdentityLookupRepository,
    IdentityRepository,
    IdentitySecurityRepository,
    UserRepository,
)


class InMemoryIdentityRepository:
    """Deterministic in-memory reference double verifying IdentityRepository contracts."""

    def __init__(self) -> None:
        self._users: Dict[str, Dict[str, Any]] = {}

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        doc = self._users.get(user_id)
        return deepcopy(doc) if doc is not None else None

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        normalized = EmailAddress.parse(email).value
        return self.get_by_normalized_email(normalized)

    def get_by_normalized_email(self, normalized_email: str) -> Optional[Dict[str, Any]]:
        target = normalized_email.strip().lower()
        for doc in self._users.values():
            if (doc.get("normalized_email") or doc.get("email", "").strip().lower()) == target:
                return deepcopy(doc)
        return None

    def get_by_external_identity(
        self,
        provider: ExternalProvider,
        provider_subject: str,
    ) -> Optional[Dict[str, Any]]:
        for doc in self._users.values():
            for link in doc.get("external_identities", []):
                if (
                    link.get("provider") == provider.value
                    and link.get("provider_subject") == provider_subject
                ):
                    return deepcopy(doc)
        return None

    def create_user(self, document: Dict[str, Any]) -> Dict[str, Any]:
        doc = deepcopy(document)
        user_id = str(doc["_id"])
        doc.setdefault("normalized_email", doc["email"].strip().lower())
        doc.setdefault("external_identities", [])
        self._users[user_id] = doc
        return deepcopy(doc)

    def update_profile(self, user_id: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        doc = self._users.get(user_id)
        if doc is None:
            return None
        doc.update(fields)
        return deepcopy(doc)

    def update_password_if_matches(
        self,
        user_id: str,
        expected_password_hash: str,
        new_password_hash: str,
        *,
        password_scheme: str,
        updated_at: datetime,
        rehashed_at: Optional[datetime] = None,
    ) -> bool:
        doc = self._users.get(user_id)
        if doc is None or doc.get("password") != expected_password_hash:
            return False
        doc["password"] = new_password_hash
        doc["password_scheme"] = password_scheme
        doc["password_updated_at"] = updated_at
        if rehashed_at is not None:
            doc["password_rehashed_at"] = rehashed_at
        return True

    def set_password(
        self,
        user_id: str,
        new_password_hash: str,
        *,
        password_scheme: str,
        updated_at: datetime,
    ) -> bool:
        doc = self._users.get(user_id)
        if doc is None:
            return False
        doc["password"] = new_password_hash
        doc["password_scheme"] = password_scheme
        doc["password_updated_at"] = updated_at
        return True

    def mark_email_verified(
        self,
        user_id: str,
        *,
        verified_at: datetime,
        method: str,
        target_status: Optional[AccountStatus] = None,
    ) -> Optional[Dict[str, Any]]:
        doc = self._users.get(user_id)
        if doc is None:
            return None
        doc["email_verified"] = True
        doc["email_verified_at"] = verified_at
        doc["verification_method"] = method
        if target_status is not None and doc.get("status") == AccountStatus.PENDING_VERIFICATION.value:
            doc["status"] = target_status.value
        return deepcopy(doc)

    def link_external_identity(
        self,
        user_id: str,
        identity: ExternalIdentity,
    ) -> Optional[Dict[str, Any]]:
        doc = self._users.get(user_id)
        if doc is None:
            return None
        links = list(doc.get("external_identities", []))
        links.append(
            {
                "provider": identity.provider.value,
                "provider_subject": identity.provider_subject,
                "email": identity.email.value,
                "email_verified": identity.email_verified,
            }
        )
        doc["external_identities"] = links
        return deepcopy(doc)

    def unlink_external_identity(
        self,
        user_id: str,
        provider: ExternalProvider,
        *,
        updated_at: datetime,
    ) -> Optional[Dict[str, Any]]:
        doc = self._users.get(user_id)
        if doc is None:
            return None
        doc["external_identities"] = [
            link
            for link in doc.get("external_identities", [])
            if link.get("provider") != provider.value
        ]
        doc["updated_at"] = updated_at
        return deepcopy(doc)

    def record_failed_login(
        self,
        user_id: str,
        *,
        now: datetime,
        max_attempts: int = 5,
        lock_minutes: int = 15,
    ) -> Optional[LoginThrottleState]:
        doc = self._users.get(user_id)
        if doc is None:
            return None
        state = LoginThrottleState(
            failed_attempts=int(doc.get("failed_login_attempts", 0)),
            locked_until=doc.get("login_locked_until"),
            max_attempts=max_attempts,
            lock_minutes=lock_minutes,
        ).record_failure(now)
        doc["failed_login_attempts"] = state.failed_attempts
        doc["login_locked_until"] = state.locked_until
        return state

    def reset_login_throttle(self, user_id: str, *, now: datetime) -> bool:
        doc = self._users.get(user_id)
        if doc is None:
            return False
        doc["failed_login_attempts"] = 0
        doc["login_locked_until"] = None
        doc["last_login_at"] = now
        return True

    def update_status(
        self,
        user_id: str,
        target_status: AccountStatus,
        *,
        updated_at: datetime,
        reason: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        doc = self._users.get(user_id)
        if doc is None:
            return None
        doc["status"] = target_status.value
        doc["status_updated_at"] = updated_at
        if reason is not None:
            doc["status_reason"] = reason
        return deepcopy(doc)

    def set_tokens_valid_after(self, user_id: str, *, valid_after: datetime) -> bool:
        doc = self._users.get(user_id)
        if doc is None:
            return False
        doc["tokens_valid_after"] = valid_after
        return True


def test_identity_repository_protocols_are_runtime_checkable():
    repo = InMemoryIdentityRepository()
    assert isinstance(repo, UserRepository)
    assert isinstance(repo, IdentityLookupRepository)
    assert isinstance(repo, IdentityCredentialRepository)
    assert isinstance(repo, ExternalIdentityRepository)
    assert isinstance(repo, IdentitySecurityRepository)
    assert isinstance(repo, IdentityRepository)


def test_identity_repository_contract_cas_links_and_throttling():
    now = datetime(2026, 12, 9, 14, 0, tzinfo=timezone.utc)
    repo = InMemoryIdentityRepository()
    created = repo.create_user(
        {
            "_id": "507f1f77bcf86cd799439021",
            "email": "User@IWS.lk",
            "password": "legacy-bcrypt-hash",
            "status": AccountStatus.PENDING_VERIFICATION.value,
        }
    )
    assert created["normalized_email"] == "user@iws.lk"
    assert repo.get_by_email("  USER@iws.lk ")["_id"] == created["_id"]

    # Compare-and-swap succeeds once and prevents stale concurrent rehash overwrite
    assert repo.update_password_if_matches(
        created["_id"],
        "legacy-bcrypt-hash",
        "$argon2id$v=19$m=65536,t=3,p=1$new",
        password_scheme="argon2id",
        updated_at=now,
        rehashed_at=now,
    )
    assert not repo.update_password_if_matches(
        created["_id"],
        "legacy-bcrypt-hash",
        "stale-overwrite",
        password_scheme="argon2id",
        updated_at=now + timedelta(seconds=1),
    )

    verified = repo.mark_email_verified(
        created["_id"],
        verified_at=now,
        method="otp",
        target_status=AccountStatus.ACTIVE,
    )
    assert verified is not None and verified["status"] == AccountStatus.ACTIVE.value

    google_link = ExternalIdentity(
        provider=ExternalProvider.GOOGLE,
        provider_subject="google-sub-999",
        email=EmailAddress.parse("user@iws.lk"),
        email_verified=True,
        linked_at=now,
    )
    repo.link_external_identity(created["_id"], google_link)
    found = repo.get_by_external_identity(ExternalProvider.GOOGLE, "google-sub-999")
    assert found is not None and found["_id"] == created["_id"]

    throttle = repo.record_failed_login(created["_id"], now=now, max_attempts=1, lock_minutes=15)
    assert throttle is not None and throttle.is_throttled(now)
    assert repo.reset_login_throttle(created["_id"], now=now + timedelta(minutes=16))

    repo.unlink_external_identity(created["_id"], ExternalProvider.GOOGLE, updated_at=now)
    assert repo.get_by_external_identity(ExternalProvider.GOOGLE, "google-sub-999") is None
