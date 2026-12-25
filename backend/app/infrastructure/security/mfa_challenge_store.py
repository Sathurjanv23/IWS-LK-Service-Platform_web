"""MongoDB-backed single-use state and attempt-cap tracking for MFA challenge JWTs."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pymongo import ReturnDocument
from pymongo.errors import PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.shared.errors import AuthenticationError

MAX_MFA_CHALLENGE_ATTEMPTS = 5
_COLLECTION = "auth_mfa_challenges"


def _mongo_utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts
    return ts.astimezone(timezone.utc).replace(tzinfo=None)


class MfaChallengeStore:
    """Enforces single-use consumption and bounded failed attempts per ``mfa_challenge`` JTI."""

    def __init__(self, db: Any) -> None:
        self._col = db[_COLLECTION]

    def register_challenge(
        self,
        *,
        jti: str,
        user_id: str,
        expires_at: datetime,
        now: Optional[datetime] = None,
    ) -> None:
        ref = _mongo_utc(now or datetime.now(timezone.utc))
        doc = {
            "jti": jti,
            "user_id": user_id,
            "created_at": ref,
            "expires_at": _mongo_utc(expires_at),
            "attempts": 0,
            "max_attempts": MAX_MFA_CHALLENGE_ATTEMPTS,
            "exhausted": False,
            "used_at": None,
        }
        try:
            self._col.update_one({"jti": jti}, {"$setOnInsert": doc}, upsert=True)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def assert_active(
        self,
        *,
        jti: str,
        user_id: str,
        expires_at: datetime,
        now: Optional[datetime] = None,
    ) -> None:
        ref = _mongo_utc(now or datetime.now(timezone.utc))
        self.register_challenge(jti=jti, user_id=user_id, expires_at=expires_at, now=now)
        try:
            doc = self._col.find_one({"jti": jti})
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        if doc is None or str(doc.get("user_id") or "") != user_id:
            raise AuthenticationError("Authentication challenge is invalid.")
        if doc.get("used_at") is not None or bool(doc.get("exhausted")):
            raise AuthenticationError("Authentication challenge has expired or already been used.")
        if int(doc.get("attempts", 0)) >= int(doc.get("max_attempts", MAX_MFA_CHALLENGE_ATTEMPTS)):
            raise AuthenticationError("Authentication challenge exceeded maximum failed attempts.")
        doc_exp = doc.get("expires_at")
        if isinstance(doc_exp, datetime):
            naive_exp = _mongo_utc(doc_exp)
            if ref >= naive_exp:
                raise AuthenticationError("Authentication challenge has expired or already been used.")

    def record_failed_attempt(
        self,
        *,
        jti: str,
        user_id: str,
        expires_at: datetime,
        now: Optional[datetime] = None,
    ) -> bool:
        self.register_challenge(jti=jti, user_id=user_id, expires_at=expires_at, now=now)
        try:
            updated = self._col.find_one_and_update(
                {"jti": jti, "user_id": user_id, "used_at": None, "exhausted": {"$ne": True}},
                {"$inc": {"attempts": 1}},
                return_document=ReturnDocument.AFTER,
            )
            if updated is None:
                return True
            max_att = int(updated.get("max_attempts", MAX_MFA_CHALLENGE_ATTEMPTS))
            if int(updated.get("attempts", 0)) >= max_att:
                self._col.update_one(
                    {"jti": jti, "exhausted": {"$ne": True}},
                    {"$set": {"exhausted": True}},
                )
                return True
            return False
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def consume_single_use(
        self,
        *,
        jti: str,
        user_id: str,
        now: Optional[datetime] = None,
    ) -> bool:
        ref = _mongo_utc(now or datetime.now(timezone.utc))
        try:
            consumed = self._col.find_one_and_update(
                {
                    "jti": jti,
                    "user_id": user_id,
                    "used_at": None,
                    "exhausted": {"$ne": True},
                    "expires_at": {"$gt": ref},
                },
                {"$set": {"used_at": ref}},
                return_document=ReturnDocument.AFTER,
            )
            return consumed is not None
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
