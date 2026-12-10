"""MongoDB repository adapter for MFA secrets, atomic TOTP slot replay protection, and status."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.identity.mfa_domain import MfaStatusView


def _to_oid(user_id: str) -> Optional[ObjectId]:
    if not ObjectId.is_valid(user_id):
        return None
    try:
        return ObjectId(user_id)
    except InvalidId:
        return None


def _utc_or_none(value: Any) -> Optional[datetime]:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class MongoMfaRepository:
    """Persists encrypted MFA enrollment state and atomic replay guards in ``users``."""

    def __init__(self, db: Database) -> None:
        self._users = db["users"]
        self._passkeys = db["webauthn_credentials"]

    def get_status(self, user_id: str) -> Optional[MfaStatusView]:
        oid = _to_oid(user_id)
        if not oid:
            return None
        try:
            doc = self._users.find_one({"_id": oid})
            if doc is None:
                return None
            passkey_count = int(
                self._passkeys.count_documents({"user_id": user_id, "revoked_at": None})
            )
            recovery_hashes = list(doc.get("mfa_recovery_hashes") or [])
            return MfaStatusView(
                enabled=bool(doc.get("mfa_enabled")),
                totp_configured=bool(doc.get("mfa_totp_envelope")),
                pending_setup=bool(doc.get("mfa_pending_totp_envelope")),
                recovery_codes_remaining=len(recovery_hashes),
                passkey_count=passkey_count,
                mfa_enrolled_at=_utc_or_none(doc.get("mfa_enrolled_at")),
            )
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def save_pending_totp(self, user_id: str, encrypted_envelope: str, *, now: datetime) -> bool:
        oid = _to_oid(user_id)
        if not oid:
            return False
        try:
            res = self._users.update_one(
                {"_id": oid},
                {
                    "$set": {
                        "mfa_pending_totp_envelope": encrypted_envelope,
                        "mfa_pending_started_at": now,
                        "updated_at": now,
                    }
                },
            )
            return bool(res.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def activate_totp(
        self,
        user_id: str,
        *,
        encrypted_envelope: str,
        first_used_slot: int,
        recovery_hashes: List[str],
        now: datetime,
    ) -> bool:
        oid = _to_oid(user_id)
        if not oid:
            return False
        try:
            res = self._users.update_one(
                {"_id": oid},
                {
                    "$set": {
                        "mfa_enabled": True,
                        "mfa_totp_envelope": encrypted_envelope,
                        "mfa_enrolled_at": now,
                        "mfa_used_totp_slots": [int(first_used_slot)],
                        "mfa_recovery_hashes": list(recovery_hashes),
                        "updated_at": now,
                    },
                    "$unset": {
                        "mfa_pending_totp_envelope": 1,
                        "mfa_pending_started_at": 1,
                    },
                },
            )
            return bool(res.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def claim_totp_slot(self, user_id: str, slot: int, *, now: datetime, keep_last: int = 10) -> bool:
        """Atomically record a TOTP time slot as used, rejecting concurrent or replay attempts."""
        oid = _to_oid(user_id)
        if not oid:
            return False
        int_slot = int(slot)
        try:
            updated = self._users.find_one_and_update(
                {"_id": oid, "mfa_used_totp_slots": {"$ne": int_slot}},
                {
                    "$push": {
                        "mfa_used_totp_slots": {
                            "$each": [int_slot],
                            "$slice": -max(3, keep_last),
                        }
                    },
                    "$set": {"updated_at": now},
                },
                return_document=ReturnDocument.AFTER,
            )
            return updated is not None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def replace_recovery_hashes(self, user_id: str, hashes: List[str], *, now: datetime) -> bool:
        oid = _to_oid(user_id)
        if not oid:
            return False
        try:
            res = self._users.update_one(
                {"_id": oid, "mfa_enabled": True},
                {"$set": {"mfa_recovery_hashes": list(hashes), "updated_at": now}},
            )
            return bool(res.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def consume_recovery_hash(self, user_id: str, digest: str, *, now: datetime) -> bool:
        """Atomically remove one recovery code digest via CAS filter preventing concurrent reuse."""
        oid = _to_oid(user_id)
        if not oid or not digest:
            return False
        try:
            updated: Optional[Dict[str, Any]] = self._users.find_one_and_update(
                {"_id": oid, "mfa_enabled": True, "mfa_recovery_hashes": digest},
                {"$pull": {"mfa_recovery_hashes": digest}, "$set": {"updated_at": now}},
                return_document=ReturnDocument.AFTER,
            )
            return updated is not None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def disable_totp(self, user_id: str, *, now: datetime) -> bool:
        oid = _to_oid(user_id)
        if not oid:
            return False
        try:
            res = self._users.update_one(
                {"_id": oid},
                {
                    "$set": {
                        "mfa_enabled": False,
                        "mfa_disabled_at": now,
                        "updated_at": now,
                    },
                    "$unset": {
                        "mfa_totp_envelope": 1,
                        "mfa_pending_totp_envelope": 1,
                        "mfa_pending_started_at": 1,
                        "mfa_used_totp_slots": 1,
                        "mfa_recovery_hashes": 1,
                    },
                },
            )
            return bool(res.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
