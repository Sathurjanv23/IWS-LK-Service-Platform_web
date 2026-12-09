"""MongoDB idempotency store and optimistic concurrency CAS helpers."""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.shared.errors import ConflictError
from app.shared.idempotency import IdempotencyRecord


def compute_request_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class MongoIdempotencyStore:
    def __init__(self, db: Database) -> None:
        self._col = db["idempotency_keys"]

    def ensure_indexes(self) -> None:
        self._col.create_index([("scope", ASCENDING), ("key", ASCENDING)], unique=True)
        self._col.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)

    def get(self, scope: str, key: str) -> Optional[IdempotencyRecord]:
        doc = self._col.find_one({"scope": scope, "key": key})
        if not doc:
            return None
        return IdempotencyRecord(
            scope=doc["scope"],
            key=doc["key"],
            request_hash=doc["request_hash"],
            status_code=doc["status_code"],
            response_body=doc["response_body"],
        )

    def save(self, record: IdempotencyRecord, ttl_seconds: int = 86400) -> None:
        now = datetime.now(timezone.utc)
        try:
            self._col.insert_one({
                "scope": record.scope,
                "key": record.key,
                "request_hash": record.request_hash,
                "status_code": record.status_code,
                "response_body": record.response_body,
                "created_at": now,
                "expires_at": now + timedelta(seconds=ttl_seconds),
            })
        except DuplicateKeyError as exc:
            existing = self.get(record.scope, record.key)
            if existing and existing.request_hash != record.request_hash:
                raise ConflictError("Idempotency key reused with different request payload") from exc


def execute_idempotent(
    store: MongoIdempotencyStore,
    *,
    scope: str,
    key: str,
    payload: Dict[str, Any],
    handler,
) -> Dict[str, Any]:
    req_hash = compute_request_hash(payload)
    existing = store.get(scope, key)
    if existing:
        if existing.request_hash != req_hash:
            raise ConflictError("Idempotency key reused with different request payload")
        return existing.response_body
    result = handler()
    store.save(
        IdempotencyRecord(
            scope=scope,
            key=key,
            request_hash=req_hash,
            status_code=200,
            response_body=result,
        )
    )
    return result


def atomic_versioned_update(
    db: Database,
    collection_name: str,
    doc_id: str,
    *,
    expected_version: int,
    updates: Dict[str, Any],
) -> Dict[str, Any]:
    try:
        oid = ObjectId(doc_id)
    except (InvalidId, TypeError) as exc:
        raise ConflictError("Invalid resource identifier") from exc
    payload = dict(updates)
    payload["updated_at"] = datetime.now(timezone.utc)
    updated = db[collection_name].find_one_and_update(
        {"_id": oid, "version": expected_version},
        {"$set": payload, "$inc": {"version": 1}},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise ConflictError("Concurrent modification detected; version mismatch")
    updated["id"] = str(updated.pop("_id"))
    return updated
