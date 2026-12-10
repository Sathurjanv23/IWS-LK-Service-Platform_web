"""MongoDB adapter for purpose-bound hashed auth tokens and atomic consumption."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.identity.token_domain import AuthTokenEntity, AuthTokenPurpose


def _mongo_utc_req(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts
    return ts.astimezone(timezone.utc).replace(tzinfo=None)


def _mongo_utc(ts: Optional[datetime]) -> Optional[datetime]:
    if ts is None:
        return None
    return _mongo_utc_req(ts)


def _domain_utc(ts: Optional[datetime]) -> Optional[datetime]:
    if ts is None:
        return None
    if ts.tzinfo is None:
        return ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def _to_doc(entity: AuthTokenEntity) -> Dict[str, Any]:
    return {
        "token_id": entity.token_id,
        "token_hash": entity.token_hash,
        "purpose": entity.purpose.value,
        "destination": entity.destination.strip().lower(),
        "user_id": entity.user_id,
        "created_at": _mongo_utc_req(entity.created_at),
        "expires_at": _mongo_utc_req(entity.expires_at),
        "attempts": entity.attempts,
        "max_attempts": entity.max_attempts,
        "exhausted": entity.exhausted,
        "used_at": _mongo_utc(entity.used_at),
        "metadata": dict(entity.metadata),
    }


def _from_doc(doc: Dict[str, Any]) -> AuthTokenEntity:
    return AuthTokenEntity(
        token_id=str(doc["token_id"]),
        token_hash=str(doc["token_hash"]),
        purpose=AuthTokenPurpose(str(doc["purpose"])),
        destination=str(doc.get("destination") or ""),
        user_id=doc.get("user_id"),
        created_at=_domain_utc(doc["created_at"]) or datetime.now(timezone.utc),
        expires_at=_domain_utc(doc["expires_at"]) or datetime.now(timezone.utc),
        attempts=int(doc.get("attempts", 0)),
        max_attempts=int(doc.get("max_attempts", 5)),
        exhausted=bool(doc.get("exhausted", False)),
        used_at=_domain_utc(doc.get("used_at")),
        metadata=dict(doc.get("metadata") or {}),
    )


class MongoAuthTokenRepository:
    """MongoDB persistence adapter backed by the ``auth_tokens`` collection."""

    def __init__(self, db: Database) -> None:
        self._col = db["auth_tokens"]

    def issue_token(
        self,
        entity: AuthTokenEntity,
        *,
        replace_active: bool = True,
    ) -> AuthTokenEntity:
        doc = _to_doc(entity)
        try:
            if replace_active:
                self.invalidate_active(
                    purpose=entity.purpose,
                    destination=None if entity.user_id is not None else entity.destination,
                    user_id=entity.user_id,
                )
            self._col.insert_one(doc)
            return _from_doc(doc)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def consume_by_hash(
        self,
        *,
        token_hash: str,
        purpose: AuthTokenPurpose,
        now: datetime,
        destination: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> Optional[AuthTokenEntity]:
        ref = _mongo_utc_req(now)
        filt: Dict[str, Any] = {
            "token_hash": token_hash,
            "purpose": purpose.value,
            "used_at": None,
            "exhausted": {"$ne": True},
            "expires_at": {"$gt": ref},
        }
        if destination is not None:
            filt["destination"] = destination.strip().lower()
        if user_id is not None:
            filt["user_id"] = user_id

        try:
            doc = self._col.find_one_and_update(
                filt,
                {"$set": {"used_at": ref}},
                return_document=ReturnDocument.AFTER,
            )
            return _from_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def record_failed_attempt(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: str,
        now: datetime,
        max_attempts: int,
        user_id: Optional[str] = None,
    ) -> Optional[AuthTokenEntity]:
        ref = _mongo_utc_req(now)
        filt: Dict[str, Any] = {
            "purpose": purpose.value,
            "destination": destination.strip().lower(),
            "used_at": None,
            "exhausted": {"$ne": True},
            "expires_at": {"$gt": ref},
        }
        if user_id is not None:
            filt["user_id"] = user_id

        try:
            updated = self._col.find_one_and_update(
                filt,
                {"$inc": {"attempts": 1}},
                sort=[("created_at", DESCENDING)],
                return_document=ReturnDocument.AFTER,
            )
            if updated is None:
                return None
            if int(updated.get("attempts", 0)) >= max_attempts:
                updated = (
                    self._col.find_one_and_update(
                        {"_id": updated["_id"], "exhausted": {"$ne": True}},
                        {"$set": {"exhausted": True}},
                        return_document=ReturnDocument.AFTER,
                    )
                    or updated
                )
            return _from_doc(updated)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def get_active(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: str,
        user_id: Optional[str] = None,
    ) -> Optional[AuthTokenEntity]:
        filt: Dict[str, Any] = {
            "purpose": purpose.value,
            "destination": destination.strip().lower(),
            "used_at": None,
        }
        if user_id is not None:
            filt["user_id"] = user_id

        try:
            doc = self._col.find_one(filt, sort=[("created_at", DESCENDING)])
            return _from_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def invalidate_active(
        self,
        *,
        purpose: AuthTokenPurpose,
        destination: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> int:
        filt: Dict[str, Any] = {
            "purpose": purpose.value,
            "used_at": None,
        }
        if destination is not None:
            filt["destination"] = destination.strip().lower()
        if user_id is not None:
            filt["user_id"] = user_id
        try:
            res = self._col.delete_many(filt)
            return int(getattr(res, "deleted_count", 0))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
