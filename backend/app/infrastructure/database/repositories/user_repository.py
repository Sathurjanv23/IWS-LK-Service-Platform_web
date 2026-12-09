"""MongoDB adapter for UserRepository."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error


def _to_object_id(raw_id: str) -> Optional[ObjectId]:
    try:
        return ObjectId(raw_id)
    except (InvalidId, TypeError):
        return None


def _serialize_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not doc:
        return None
    out = dict(doc)
    if "_id" in out:
        out["id"] = str(out["_id"])
    return out


class MongoUserRepository:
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
        try:
            return _serialize_doc(self._col.find_one({"email": (email or "").strip().lower()}))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def update_profile(self, user_id: str, fields: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(user_id)
        if not oid:
            return None
        safe_fields = {k: v for k, v in fields.items() if k not in ("_id", "id", "role", "password", "otp_hash")}
        safe_fields["updated_at"] = datetime.now(timezone.utc)
        try:
            self._col.update_one({"_id": oid}, {"$set": safe_fields})
            return _serialize_doc(self._col.find_one({"_id": oid}))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
