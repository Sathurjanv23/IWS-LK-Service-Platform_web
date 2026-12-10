"""MongoDB adapter implementing SessionRepository with atomic refresh rotation."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.identity.session_domain import (
    DeviceMetadata,
    SessionEntity,
    SessionRevocationReason,
    SessionStatus,
)
from app.modules.identity.session_repositories import (
    RefreshRotationResult,
    RotationOutcome,
)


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


def _to_doc(session: SessionEntity) -> Dict[str, Any]:
    return {
        "session_id": session.session_id,
        "user_id": session.user_id,
        "token_family_id": session.token_family_id,
        "refresh_token_digest": session.refresh_token_digest,
        "previous_refresh_digest": session.previous_refresh_digest,
        "previous_digest_grace_until": _mongo_utc(session.previous_digest_grace_until),
        "rotation_generation": session.rotation_generation,
        "status": session.status.value,
        "amr": list(session.amr),
        "device": {
            "user_agent": session.device.user_agent,
            "device_label": session.device.device_label,
            "ip_prefix": session.device.ip_prefix,
        },
        "created_at": _mongo_utc(session.created_at),
        "expires_at": _mongo_utc(session.expires_at),
        "last_seen_at": _mongo_utc(session.last_seen_at),
        "revoked_at": _mongo_utc(session.revoked_at),
        "revocation_reason": session.revocation_reason,
    }


def _from_doc(doc: Dict[str, Any]) -> SessionEntity:
    dev_raw = doc.get("device") or {}
    return SessionEntity(
        session_id=str(doc["session_id"]),
        user_id=str(doc["user_id"]),
        token_family_id=str(doc["token_family_id"]),
        refresh_token_digest=str(doc["refresh_token_digest"]),
        previous_refresh_digest=doc.get("previous_refresh_digest"),
        previous_digest_grace_until=_domain_utc(doc.get("previous_digest_grace_until")),
        rotation_generation=int(doc.get("rotation_generation", 1)),
        status=SessionStatus(str(doc.get("status", SessionStatus.ACTIVE.value))),
        amr=tuple(str(item) for item in (doc.get("amr") or ("pwd",))),
        device=DeviceMetadata(
            user_agent=str(dev_raw.get("user_agent") or ""),
            device_label=str(dev_raw.get("device_label") or "Unknown Device"),
            ip_prefix=str(dev_raw.get("ip_prefix") or "unknown"),
        ),
        created_at=_domain_utc(doc["created_at"]) or datetime.now(timezone.utc),
        expires_at=_domain_utc(doc["expires_at"]) or datetime.now(timezone.utc),
        last_seen_at=_domain_utc(doc["last_seen_at"]) or datetime.now(timezone.utc),
        revoked_at=_domain_utc(doc.get("revoked_at")),
        revocation_reason=doc.get("revocation_reason"),
    )


class MongoSessionRepository:
    """MongoDB persistence adapter for single-use rotating refresh sessions."""

    def __init__(self, db: Database) -> None:
        self._col = db["auth_sessions"]

    def create_session(self, session: SessionEntity) -> SessionEntity:
        doc = _to_doc(session)
        try:
            self._col.insert_one(doc)
            return _from_doc(doc)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def get_by_id(self, session_id: str) -> Optional[SessionEntity]:
        try:
            doc = self._col.find_one({"session_id": session_id})
            return _from_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def get_by_refresh_digest(self, digest: str) -> Optional[SessionEntity]:
        if not digest:
            return None
        try:
            doc = self._col.find_one({"refresh_token_digest": digest})
            return _from_doc(doc) if doc is not None else None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def list_active_for_user(
        self,
        user_id: str,
        *,
        now: datetime,
    ) -> List[SessionEntity]:
        ref = _mongo_utc(now)
        try:
            cursor = self._col.find(
                {
                    "user_id": user_id,
                    "status": SessionStatus.ACTIVE.value,
                    "expires_at": {"$gt": ref},
                }
            ).sort("last_seen_at", DESCENDING)
            return [_from_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def list_recent_for_user(
        self,
        user_id: str,
        *,
        limit: int = 20,
    ) -> List[SessionEntity]:
        try:
            cursor = (
                self._col.find({"user_id": user_id})
                .sort("created_at", DESCENDING)
                .limit(max(1, limit))
            )
            return [_from_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def rotate_refresh_token(
        self,
        *,
        presented_digest: str,
        new_digest: str,
        new_expires_at: datetime,
        now: datetime,
        grace_seconds: int = 10,
    ) -> RefreshRotationResult:
        ref = _mongo_utc_req(now)
        new_exp = _mongo_utc_req(new_expires_at)
        grace_until = ref + timedelta(seconds=grace_seconds) if grace_seconds > 0 else ref

        try:
            rotated = self._col.find_one_and_update(
                {
                    "refresh_token_digest": presented_digest,
                    "status": SessionStatus.ACTIVE.value,
                    "expires_at": {"$gt": ref},
                },
                {
                    "$set": {
                        "previous_refresh_digest": presented_digest,
                        "previous_digest_grace_until": grace_until,
                        "refresh_token_digest": new_digest,
                        "expires_at": new_exp,
                        "last_seen_at": ref,
                        "updated_at": ref,
                    },
                    "$inc": {"rotation_generation": 1},
                },
                return_document=ReturnDocument.AFTER,
            )
            if rotated is not None:
                entity = _from_doc(rotated)
                return RefreshRotationResult(
                    outcome=RotationOutcome.ROTATED,
                    session=entity,
                    family_id=entity.token_family_id,
                    user_id=entity.user_id,
                )

            existing = self._col.find_one(
                {
                    "$or": [
                        {"refresh_token_digest": presented_digest},
                        {"previous_refresh_digest": presented_digest},
                    ]
                }
            )
            if existing is None:
                return RefreshRotationResult(outcome=RotationOutcome.NOT_FOUND)

            entity = _from_doc(existing)
            if entity.status != SessionStatus.ACTIVE:
                return RefreshRotationResult(
                    outcome=RotationOutcome.REVOKED,
                    session=entity,
                    family_id=entity.token_family_id,
                    user_id=entity.user_id,
                )

            if entity.is_expired(now):
                return RefreshRotationResult(
                    outcome=RotationOutcome.EXPIRED,
                    session=entity,
                    family_id=entity.token_family_id,
                    user_id=entity.user_id,
                )

            if entity.matches_previous_within_grace(presented_digest, now):
                grace_claimed = self._col.find_one_and_update(
                    {
                        "_id": existing["_id"],
                        "previous_refresh_digest": presented_digest,
                        "previous_digest_grace_until": {"$gte": ref},
                        "status": SessionStatus.ACTIVE.value,
                    },
                    {
                        "$set": {
                            "previous_digest_grace_until": None,
                            "last_seen_at": ref,
                            "updated_at": ref,
                        }
                    },
                    return_document=ReturnDocument.AFTER,
                )
                if grace_claimed is not None:
                    claimed_entity = _from_doc(grace_claimed)
                    return RefreshRotationResult(
                        outcome=RotationOutcome.GRACE_REPLAY,
                        session=claimed_entity,
                        family_id=claimed_entity.token_family_id,
                        user_id=claimed_entity.user_id,
                    )

            self.revoke_family(
                entity.token_family_id,
                now=now,
                reason=SessionRevocationReason.REUSE_DETECTED,
            )
            return RefreshRotationResult(
                outcome=RotationOutcome.REUSE_DETECTED,
                session=entity,
                family_id=entity.token_family_id,
                user_id=entity.user_id,
            )
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def touch_activity(self, session_id: str, *, now: datetime) -> bool:
        ref = _mongo_utc(now)
        try:
            res = self._col.update_one(
                {"session_id": session_id, "status": SessionStatus.ACTIVE.value},
                {"$set": {"last_seen_at": ref, "updated_at": ref}},
            )
            return bool(res.matched_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def revoke_session(
        self,
        session_id: str,
        *,
        user_id: Optional[str] = None,
        now: datetime,
        reason: SessionRevocationReason,
    ) -> bool:
        ref = _mongo_utc(now)
        status_value = (
            SessionStatus.COMPROMISED.value
            if reason == SessionRevocationReason.REUSE_DETECTED
            else SessionStatus.REVOKED.value
        )
        flt: Dict[str, Any] = {
            "session_id": session_id,
            "status": SessionStatus.ACTIVE.value,
        }
        if user_id is not None:
            flt["user_id"] = user_id
        try:
            res = self._col.update_one(
                flt,
                {
                    "$set": {
                        "status": status_value,
                        "revoked_at": ref,
                        "revocation_reason": reason.value,
                        "previous_digest_grace_until": None,
                        "updated_at": ref,
                    }
                },
            )
            return bool(res.modified_count == 1)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def revoke_family(
        self,
        token_family_id: str,
        *,
        now: datetime,
        reason: SessionRevocationReason,
    ) -> int:
        ref = _mongo_utc(now)
        status_value = (
            SessionStatus.COMPROMISED.value
            if reason == SessionRevocationReason.REUSE_DETECTED
            else SessionStatus.REVOKED.value
        )
        try:
            res = self._col.update_many(
                {"token_family_id": token_family_id, "status": SessionStatus.ACTIVE.value},
                {
                    "$set": {
                        "status": status_value,
                        "revoked_at": ref,
                        "revocation_reason": reason.value,
                        "previous_digest_grace_until": None,
                        "updated_at": ref,
                    }
                },
            )
            return int(res.modified_count)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def revoke_all_for_user(
        self,
        user_id: str,
        *,
        now: datetime,
        reason: SessionRevocationReason,
        except_session_id: Optional[str] = None,
    ) -> int:
        ref = _mongo_utc(now)
        flt: Dict[str, Any] = {
            "user_id": user_id,
            "status": SessionStatus.ACTIVE.value,
        }
        if except_session_id:
            flt["session_id"] = {"$ne": except_session_id}
        try:
            res = self._col.update_many(
                flt,
                {
                    "$set": {
                        "status": SessionStatus.REVOKED.value,
                        "revoked_at": ref,
                        "revocation_reason": reason.value,
                        "previous_digest_grace_until": None,
                        "updated_at": ref,
                    }
                },
            )
            return int(res.modified_count)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
