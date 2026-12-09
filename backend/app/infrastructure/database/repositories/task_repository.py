"""MongoDB adapters for TaskRepository and ApplicationRepository."""

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.shared.pagination import PageRequest, PageResult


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
        out["id"] = str(out.pop("_id"))
    return out


class MongoTaskRepository:
    def __init__(self, db: Database) -> None:
        self._col = db["tasks"]

    def get_by_id(self, task_id: str) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(task_id)
        if not oid:
            return None
        try:
            return _serialize_doc(self._col.find_one({"_id": oid}))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def list_available(
        self,
        *,
        category: Optional[str] = None,
        district: Optional[str] = None,
        urgency: Optional[str] = None,
        search: Optional[str] = None,
        page: PageRequest = PageRequest(),
    ) -> PageResult[Dict[str, Any]]:
        query: Dict[str, Any] = {"status": "OPEN"}
        if category:
            query["category"] = category
        if district:
            query["district"] = district
        if urgency:
            query["urgency"] = urgency.upper()
        if search:
            escaped = re.escape(search.strip())
            query["$or"] = [
                {"title": {"$regex": escaped, "$options": "i"}},
                {"description": {"$regex": escaped, "$options": "i"}},
            ]
        try:
            total = self._col.count_documents(query)
            cursor = (
                self._col.find(query)
                .sort("created_at", DESCENDING)
                .skip(page.offset)
                .limit(page.page_size)
            )
            items = [item for item in (_serialize_doc(d) for d in cursor) if item is not None]
            return PageResult(items=items, total=total, page=page.page, page_size=page.page_size)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def create(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(doc)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        payload.setdefault("updated_at", payload["created_at"])
        try:
            res = self._col.insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def conditional_status_update(
        self,
        task_id: str,
        *,
        expected_status: str,
        new_status: str,
        extra_fields: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(task_id)
        if not oid:
            return None
        updates: Dict[str, Any] = {
            "status": new_status,
            "updated_at": datetime.now(timezone.utc),
        }
        if extra_fields:
            updates.update(extra_fields)
        try:
            updated = self._col.find_one_and_update(
                {"_id": oid, "status": expected_status},
                {"$set": updates, "$inc": {"version": 1}},
                return_document=ReturnDocument.AFTER,
            )
            return _serialize_doc(updated)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc


class MongoApplicationRepository:
    def __init__(self, db: Database) -> None:
        self._col = db["applications"]

    def get_by_id(self, application_id: str) -> Optional[Dict[str, Any]]:
        oid = _to_object_id(application_id)
        if not oid:
            return None
        try:
            return _serialize_doc(self._col.find_one({"_id": oid}))
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def create(self, doc: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(doc)
        payload.setdefault("created_at", datetime.now(timezone.utc))
        try:
            res = self._col.insert_one(payload)
            payload["_id"] = res.inserted_id
            return _serialize_doc(payload)  # type: ignore[return-value]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def list_by_task(self, task_id: str) -> List[Dict[str, Any]]:
        try:
            return [_serialize_doc(d) for d in self._col.find({"task_id": task_id})]  # type: ignore[misc]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
