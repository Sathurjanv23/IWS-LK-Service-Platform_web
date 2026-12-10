"""MongoDB adapter implementing UserRepository and IdentityRepository."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.identity.domain import (
    AccountStatus,
    EmailAddress,
    ExternalIdentity,
    ExternalProvider,
    LoginThrottleState,
)
from app.shared.errors import AuthorizationError, ConflictError

_PROTECTED_PROFILE_FIELDS = frozenset(
    {
        "_id",
        "id",
        "role",
        "password",
        "password_scheme",
        "password_updated_at",
        "password_rehashed_at",
        "otp_hash",
        "otp_expires_at",
        "otp_attempts",
        "status",
        "status_updated_at",
        "status_reason",
        "normalized_email",
        "email_verified",
        "email_verified_at",
        "verification_method",
        "external_identities",
        "google_id",
        "failed_login_attempts",
        "login_locked_until",
        "last_login_at",
        "tokens_valid_after",
        "mfa_enabled",
        "mfa_secret_enc",
        "recovery_codes",
        "passkeys",
    }
)


def _to_object_id(raw_id: str) -> Optional[ObjectId]:
    try:
        return ObjectId(raw_id)
    except (InvalidId, TypeError):
        return None


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _serialize_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not doc:
        return None
    out = dict(doc)
    if "_id" in out:
        out["id"] = str(out["_id"])
    return out


class MongoUserRepository:
    """MongoDB persistence adapter for identity lookup, credentials, linking, and security state."""

    def __init__(self, db: Database) -> None:
        self._col = db["users"]

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        try:
            return _serialize_doc(self._col.find_one({"_id": oid}))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        return self.get_by_normalized_email(email)

    def get_by_normalized_email(self, normalized_email: str) -> Optional[Dict[str, Any]]:
        cleaned = (normalized_email or "").strip().lower()
        if not cleaned:
            return None
        try:
            doc = self._col.find_one(
                {"$or": [{"normalized_email": cleaned}, {"email": cleaned}]}
            )
            return _serialize_doc(doc)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def get_by_external_identity(
        self,
        provider: ExternalProvider,
        provider_subject: str,
    ) -> Optional[Dict[str, Any]]:
        subj = (provider_subject or "").strip()
        if not subj:
            return None
        query: Dict[str, Any] = {
            "external_identities": {
                "$elemMatch": {
                    "provider": provider.value,
                    "provider_subject": subj,
                }
            }
        }
        if provider == ExternalProvider.GOOGLE:
            query = {"$or": [query, {"google_id": subj}]}
        try:
            return _serialize_doc(self._col.find_one(query))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def create_user(self, document: Dict[str, Any]) -> Dict[str, Any]:
        doc = dict(document)
        doc.pop("id", None)
        normalized = EmailAddress.parse(str(doc.get("email", ""))).value
        doc["email"] = normalized
        doc["normalized_email"] = normalized
        doc.setdefault("external_identities", [])
        if "_id" not in doc:
            doc["_id"] = ObjectId()
        try:
            self._col.insert_one(doc)
            serialized = _serialize_doc(doc)
            if serialized is None:
                raise RuntimeError("Failed to serialize created user document")
            return serialized
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def update_profile(self, user_id: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        safe_fields = {k: v for k, v in fields.items() if k not in _PROTECTED_PROFILE_FIELDS}
        safe_fields["updated_at"] = datetime.now(timezone.utc)
        try:
            updated = self._col.find_one_and_update(
                {"_id": oid},
                {"$set": safe_fields},
                return_document=ReturnDocument.AFTER,
            )
            return _serialize_doc(updated)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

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
        oid = _to_object_id(user_id)
        if not oid:
            return False
        updates: Dict[str, Any] = {
            "password": new_password_hash,
            "password_scheme": password_scheme,
            "password_updated_at": updated_at,
            "updated_at": updated_at,
        }
        if rehashed_at is not None:
            updates["password_rehashed_at"] = rehashed_at
        try:
            result = self._col.update_one(
                {"_id": oid, "password": expected_password_hash},
                {"$set": updates},
            )
            return bool(result.modified_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def set_password(
        self,
        user_id: str,
        new_password_hash: str,
        *,
        password_scheme: str,
        updated_at: datetime,
    ) -> bool:
        oid = _to_object_id(user_id)
        if not oid:
            return False
        try:
            result = self._col.update_one(
                {"_id": oid},
                {
                    "$set": {
                        "password": new_password_hash,
                        "password_scheme": password_scheme,
                        "password_updated_at": updated_at,
                        "updated_at": updated_at,
                    }
                },
            )
            return bool(result.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def mark_email_verified(
        self,
        user_id: str,
        *,
        verified_at: datetime,
        method: str,
        target_status: Optional[AccountStatus] = None,
    ) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        base_updates: Dict[str, Any] = {
            "email_verified": True,
            "email_verified_at": verified_at,
            "verification_method": method,
            "updated_at": verified_at,
        }
        blocked_statuses = [AccountStatus.SUSPENDED.value, AccountStatus.DISABLED.value]
        try:
            if target_status is not None:
                activated = self._col.find_one_and_update(
                    {"_id": oid, "status": AccountStatus.PENDING_VERIFICATION.value},
                    {"$set": {**base_updates, "status": target_status.value}},
                    return_document=ReturnDocument.AFTER,
                )
                if activated is not None:
                    return _serialize_doc(activated)

                existing = self._col.find_one({"_id": oid})
                if existing is None:
                    return None
                if existing.get("status") in blocked_statuses:
                    raise AuthorizationError("Suspended or disabled account cannot be activated")

            updated = self._col.find_one_and_update(
                {"_id": oid, "status": {"$nin": blocked_statuses}},
                {"$set": base_updates},
                return_document=ReturnDocument.AFTER,
            )
            if updated is not None:
                return _serialize_doc(updated)
            return _serialize_doc(self._col.find_one({"_id": oid}))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def link_external_identity(
        self,
        user_id: str,
        identity: ExternalIdentity,
    ) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        linked_at = identity.linked_at or datetime.now(timezone.utc)
        entry = {
            "provider": identity.provider.value,
            "provider_subject": identity.provider_subject,
            "email": identity.email.value,
            "email_verified": identity.email_verified,
            "linked_at": linked_at,
        }
        try:
            user_doc = self._col.find_one({"_id": oid})
            if user_doc is None:
                return None

            conflict_query: Dict[str, Any] = {
                "_id": {"$ne": oid},
                "external_identities": {
                    "$elemMatch": {
                        "provider": identity.provider.value,
                        "provider_subject": identity.provider_subject,
                    }
                },
            }
            if identity.provider == ExternalProvider.GOOGLE:
                conflict_query = {
                    "_id": {"$ne": oid},
                    "$or": [
                        {
                            "external_identities": conflict_query["external_identities"],
                        },
                        {"google_id": identity.provider_subject},
                    ],
                }
            if self._col.find_one(conflict_query, {"_id": 1}) is not None:
                raise ConflictError("External identity is already linked to another account")

            existing_links = list(user_doc.get("external_identities") or [])
            for link in existing_links:
                if link.get("provider") == identity.provider.value:
                    if link.get("provider_subject") == identity.provider_subject:
                        return _serialize_doc(user_doc)
                    raise ConflictError(
                        f"Provider {identity.provider.value} is already linked to a different subject"
                    )

            updates: Dict[str, Any] = {
                "external_identities": [*existing_links, entry],
                "updated_at": linked_at,
            }
            if identity.provider == ExternalProvider.GOOGLE:
                updates["google_id"] = identity.provider_subject

            updated = self._col.find_one_and_update(
                {"_id": oid},
                {"$set": updates},
                return_document=ReturnDocument.AFTER,
            )
            return _serialize_doc(updated)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def unlink_external_identity(
        self,
        user_id: str,
        provider: ExternalProvider,
        *,
        updated_at: datetime,
    ) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        update_doc: Dict[str, Any] = {
            "$pull": {"external_identities": {"provider": provider.value}},
            "$set": {"updated_at": updated_at},
        }
        if provider == ExternalProvider.GOOGLE:
            update_doc["$unset"] = {"google_id": ""}
        try:
            updated = self._col.find_one_and_update(
                {"_id": oid},
                update_doc,
                return_document=ReturnDocument.AFTER,
            )
            return _serialize_doc(updated)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def record_failed_login(
        self,
        user_id: str,
        *,
        now: datetime,
        max_attempts: int = 5,
        lock_minutes: int = 15,
    ) -> Optional[LoginThrottleState]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        try:
            for _ in range(8):
                doc = self._col.find_one({"_id": oid})
                if doc is None:
                    return None
                current_attempts = int(doc.get("failed_login_attempts", 0))
                current_state = LoginThrottleState(
                    failed_attempts=current_attempts,
                    locked_until=_utc(doc.get("login_locked_until")),
                    max_attempts=max_attempts,
                    lock_minutes=lock_minutes,
                )
                next_state = current_state.record_failure(now)
                cas_filter: Dict[str, Any] = {"_id": oid}
                if "failed_login_attempts" in doc:
                    cas_filter["failed_login_attempts"] = current_attempts
                else:
                    cas_filter["failed_login_attempts"] = {"$exists": False}

                res = self._col.update_one(
                    cas_filter,
                    {
                        "$set": {
                            "failed_login_attempts": next_state.failed_attempts,
                            "login_locked_until": next_state.locked_until,
                            "updated_at": now,
                        }
                    },
                )
                if res.matched_count == 1:
                    return next_state

            doc = self._col.find_one({"_id": oid})
            if doc is None:
                return None
            fallback = LoginThrottleState(
                failed_attempts=int(doc.get("failed_login_attempts", 0)),
                locked_until=_utc(doc.get("login_locked_until")),
                max_attempts=max_attempts,
                lock_minutes=lock_minutes,
            ).record_failure(now)
            self._col.update_one(
                {"_id": oid},
                {
                    "$set": {
                        "failed_login_attempts": fallback.failed_attempts,
                        "login_locked_until": fallback.locked_until,
                        "updated_at": now,
                    }
                },
            )
            return fallback
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def reset_login_throttle(self, user_id: str, *, now: datetime) -> bool:
        oid = _to_object_id(user_id)
        if not oid:
            return False
        try:
            res = self._col.update_one(
                {"_id": oid},
                {
                    "$set": {
                        "failed_login_attempts": 0,
                        "login_locked_until": None,
                        "locked_until": None,
                        "last_login_at": now,
                        "updated_at": now,
                    }
                },
            )
            return bool(res.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def update_status(
        self,
        user_id: str,
        target_status: AccountStatus,
        *,
        updated_at: datetime,
        reason: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        updates: Dict[str, Any] = {
            "status": target_status.value,
            "status_updated_at": updated_at,
            "updated_at": updated_at,
        }
        if reason is not None:
            updates["status_reason"] = reason
        try:
            updated = self._col.find_one_and_update(
                {"_id": oid},
                {"$set": updates},
                return_document=ReturnDocument.AFTER,
            )
            return _serialize_doc(updated)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def set_tokens_valid_after(self, user_id: str, *, valid_after: datetime) -> bool:
        oid = _to_object_id(user_id)
        if not oid:
            return False
        utc_ts = _utc(valid_after) or datetime.now(timezone.utc)
        try:
            res = self._col.update_one(
                {"_id": oid},
                {
                    "$set": {
                        "tokens_valid_after": utc_ts,
                        "updated_at": utc_ts,
                    }
                },
            )
            return bool(res.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
