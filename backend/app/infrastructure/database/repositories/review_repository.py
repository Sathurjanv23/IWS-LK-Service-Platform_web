"""MongoDB adapter for ReviewRepository."""

from datetime import datetime, timezone
from typing import Any, Dict, List

from pymongo import DESCENDING
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error


class MongoReviewRepository:
    def __init__(self, db: Database) -> None:
        self._col = db["reviews"]

    def create(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(doc)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self._col.insert_one(payload)
            payload["id"] = str(res.inserted_id)
            payload.pop("_id", None)
            return payload
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def list_for_reviewee(self, reviewee_id: str) -> List[Dict[str, Any]]:
        try:
            docs = self._col.find({"reviewee_id": reviewee_id}).sort("created_at", DESCENDING)
            out: List[Dict[str, Any]] = []
            for d in docs:
                item = dict(d)
                if "_id" in item:
                    item["id"] = str(item.pop("_id"))
                out.append(item)
            return out
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
