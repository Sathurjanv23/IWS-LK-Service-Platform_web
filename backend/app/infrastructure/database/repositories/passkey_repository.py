"""MongoDB repository adapter for WebAuthn passkey credentials."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.identity.webauthn_domain import (
    PasskeyCredentialEntity,
    validate_sign_count_progression,
)


def _mongo_utc(ts: Optional[datetime]) -> Optional[datetime]:
    if ts is None:
        return None
    if ts.tzinfo is None:
        return ts
    return ts.astimezone(timezone.utc).replace(tzinfo=None)


def _domain_utc(ts: Optional[datetime]) -> Optional[datetime]:
    if ts is None:
        return None
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _to_doc(entity: PasskeyCredentialEntity) -> Dict[str, Any]:
    return {
        "credential_id": entity.credential_id,
        "user_id": entity.user_id,
        "public_key_b64": entity.public_key_b64,
        "sign_count": int(entity.sign_count),
        "transports": list(entity.transports),
        "device_name": entity.device_name[:80],
        "backup_eligible": bool(entity.backup_eligible),
        "backup_state": bool(entity.backup_state),
        "aaguid": entity.aaguid,
        "created_at": _mongo_utc(entity.created_at),
        "last_used_at": _mongo_utc(entity.last_used_at),
        "revoked_at": _mongo_utc(entity.revoked_at),
    }


def _from_doc(doc: Dict[str, Any]) -> PasskeyCredentialEntity:
    return PasskeyCredentialEntity(
        credential_id=str(doc["credential_id"]),
        user_id=str(doc["user_id"]),
        public_key_b64=str(doc["public_key_b64"]),
        sign_count=int(doc.get("sign_count", 0)),
        transports=tuple(str(t) for t in (doc.get("transports") or ())),
        device_name=str(doc.get("device_name") or "Passkey"),
        backup_eligible=bool(doc.get("backup_eligible", False)),
        backup_state=bool(doc.get("backup_state", False)),
        aaguid=str(doc.get("aaguid") or ""),
        created_at=_domain_utc(doc.get("created_at")) or datetime.now(timezone.utc),
        last_used_at=_domain_utc(doc.get("last_used_at")),
        revoked_at=_domain_utc(doc.get("revoked_at")),
    )


class MongoPasskeyRepository:
    """MongoDB persistence backing ``webauthn_credentials``."""

    def __init__(self, db: Database) -> None:
        self._col = db["webauthn_credentials"]

    def create_credential(self, credential: PasskeyCredentialEntity) -> PasskeyCredentialEntity:
        doc = _to_doc(credential)
        try:
            self._col.insert_one(doc)
            return _from_doc(doc)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def get_active_by_credential_id(self, credential_id: str) -> Optional[PasskeyCredentialEntity]:
        cleaned = (credential_id or "").strip()
        if not cleaned:
            return None
        try:
            doc = self._col.find_one({"credential_id": cleaned, "revoked_at": None})
            return _from_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def list_active_for_user(self, user_id: str) -> List[PasskeyCredentialEntity]:
        try:
            cursor = self._col.find({"user_id": user_id, "revoked_at": None}).sort(
                "created_at", DESCENDING
            )
            return [_from_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def record_assertion_use(
        self,
        credential_id: str,
        *,
        previous_sign_count: int,
        new_sign_count: int,
        now: datetime,
    ) -> bool:
        """Atomically advance credential sign count (or touch synced ``0`` counter safely)."""
        validate_sign_count_progression(previous_sign_count, new_sign_count)
        ref = _mongo_utc(now)
        try:
            updated = self._col.find_one_and_update(
                {
                    "credential_id": credential_id,
                    "revoked_at": None,
                    "sign_count": int(previous_sign_count),
                },
                {
                    "$set": {
                        "sign_count": int(new_sign_count),
                        "last_used_at": ref,
                        "updated_at": ref,
                    }
                },
                return_document=ReturnDocument.AFTER,
            )
            return updated is not None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def rename_for_user(
        self,
        credential_id: str,
        *,
        user_id: str,
        device_name: str,
        now: datetime,
    ) -> Optional[PasskeyCredentialEntity]:
        cleaned_name = (device_name or "").strip()[:80]
        if not cleaned_name:
            return None
        ref = _mongo_utc(now)
        try:
            updated = self._col.find_one_and_update(
                {"credential_id": credential_id, "user_id": user_id, "revoked_at": None},
                {"$set": {"device_name": cleaned_name, "updated_at": ref}},
                return_document=ReturnDocument.AFTER,
            )
            return _from_doc(updated) if updated is not None else None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def revoke_for_user(self, credential_id: str, *, user_id: str, now: datetime) -> bool:
        ref = _mongo_utc(now)
        try:
            res = self._col.update_one(
                {"credential_id": credential_id, "user_id": user_id, "revoked_at": None},
                {"$set": {"revoked_at": ref, "updated_at": ref}},
            )
            return bool(res.modified_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
