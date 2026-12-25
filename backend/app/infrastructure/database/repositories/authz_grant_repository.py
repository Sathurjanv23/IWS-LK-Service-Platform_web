"""MongoDB adapters for authorization role grants and monotonic policy versions (Task 013)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping, Optional

from pymongo import ASCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.modules.authorization import (
    CATALOG_VERSION,
    GrantEffect,
    GrantScope,
    Permission,
    PolicyVersionRepository,
    RoleGrantEntity,
    RoleGrantRepository,
    RoleId,
    ScopeType,
)
from app.modules.authorization.engine import normalize_utc_timestamp
from app.shared.errors import DuplicateResourceError


def _mongo_utc(value: datetime) -> datetime:
    normalized = normalize_utc_timestamp(value)
    return normalized.replace(tzinfo=None)


def _mongo_utc_opt(value: Optional[datetime]) -> Optional[datetime]:
    return _mongo_utc(value) if value is not None else None


def _domain_utc_opt(value: Any) -> Optional[datetime]:
    if not isinstance(value, datetime):
        return None
    return normalize_utc_timestamp(value)


def _build_active_grant_key(grant: RoleGrantEntity) -> str:
    perms_key = ",".join(sorted(perm.value for perm in grant.permissions))
    role_key = grant.role_id.value if grant.role_id is not None else ""
    return (
        f"{grant.user_id}|{grant.effect.value}|{role_key}|"
        f"{perms_key}|{grant.scope_type.value}|{grant.scope_id}"
    )


def _to_doc(grant: RoleGrantEntity) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "grant_id": grant.grant_id,
        "user_id": grant.user_id,
        "effect": grant.effect.value,
        "role_id": grant.role_id.value if grant.role_id is not None else None,
        "permissions": sorted(perm.value for perm in grant.permissions),
        "scope_type": grant.scope_type.value,
        "scope_id": grant.scope_id,
        "granted_by": grant.granted_by,
        "reason": grant.reason,
        "source": grant.source,
        "created_at": _mongo_utc(grant.created_at),
        "effective_from": _mongo_utc_opt(grant.effective_from),
        "expires_at": _mongo_utc_opt(grant.expires_at),
        "revoked_at": _mongo_utc_opt(grant.revoked_at),
        "revoked_by": grant.revoked_by,
        "revocation_reason": grant.revocation_reason,
        "catalog_version": grant.catalog_version,
    }
    if grant.revoked_at is None:
        doc["active_grant_key"] = _build_active_grant_key(grant)
    return doc


def _from_doc(doc: Mapping[str, Any]) -> RoleGrantEntity:
    raw_role = doc.get("role_id")
    role_id = RoleId(str(raw_role)) if raw_role else None
    raw_perms = doc.get("permissions") or ()
    permissions = frozenset(Permission(str(p)) for p in raw_perms)
    scope = GrantScope(
        scope_type=ScopeType(str(doc.get("scope_type") or ScopeType.PLATFORM.value)),
        scope_id=str(doc.get("scope_id") or "*"),
    )
    created_at = _domain_utc_opt(doc.get("created_at")) or datetime.now(timezone.utc)
    return RoleGrantEntity(
        grant_id=str(doc["grant_id"]),
        user_id=str(doc["user_id"]),
        effect=GrantEffect(str(doc.get("effect") or GrantEffect.ALLOW.value)),
        role_id=role_id,
        permissions=permissions,
        scope=scope,
        granted_by=doc.get("granted_by"),
        reason=doc.get("reason"),
        source=str(doc.get("source") or "admin_grant"),
        created_at=created_at,
        effective_from=_domain_utc_opt(doc.get("effective_from")),
        expires_at=_domain_utc_opt(doc.get("expires_at")),
        revoked_at=_domain_utc_opt(doc.get("revoked_at")),
        revoked_by=doc.get("revoked_by"),
        revocation_reason=doc.get("revocation_reason"),
        catalog_version=str(doc.get("catalog_version") or CATALOG_VERSION),
    )


class MongoRoleGrantRepository(RoleGrantRepository):
    """MongoDB persistence adapter for explicit ALLOW/DENY role & permission grants."""

    def __init__(self, db: Database) -> None:
        self._col = db["authz_role_grants"]

    def create_grant(self, grant: RoleGrantEntity) -> RoleGrantEntity:
        doc = _to_doc(grant)
        try:
            self._col.insert_one(doc)
        except DuplicateKeyError as exc:
            raise DuplicateResourceError(
                "An active authorization grant with the same tuple or ID already exists"
            ) from exc
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return grant

    def upsert_seed_grant(self, grant: RoleGrantEntity) -> RoleGrantEntity:
        if grant.revoked_at is not None:
            return self.create_grant(grant)
        active_key = _build_active_grant_key(grant)
        doc = _to_doc(grant)
        try:
            saved = self._col.find_one_and_update(
                {"active_grant_key": active_key},
                {"$setOnInsert": doc},
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
            if saved is not None:
                return _from_doc(saved)
        except DuplicateKeyError:
            existing = self._col.find_one({"active_grant_key": active_key})
            if existing is not None:
                return _from_doc(existing)
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return grant

    def get_grant_by_id(self, grant_id: str) -> Optional[RoleGrantEntity]:
        try:
            doc = self._col.find_one({"grant_id": grant_id})
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return _from_doc(doc) if doc is not None else None

    def list_grants_for_user(
        self,
        user_id: str,
        *,
        include_inactive: bool = False,
        now: Optional[datetime] = None,
    ) -> tuple[RoleGrantEntity, ...]:
        query: dict[str, Any] = {"user_id": user_id}
        if not include_inactive:
            query["revoked_at"] = None
        try:
            cursor = self._col.find(query).sort("created_at", ASCENDING)
            entities = [_from_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

        if include_inactive:
            return tuple(entities)
        ref_now = normalize_utc_timestamp(now or datetime.now(timezone.utc))
        return tuple(entity for entity in entities if entity.is_active_at(ref_now))

    def list_grants(
        self,
        *,
        user_id: Optional[str] = None,
        role_id: Optional[RoleId] = None,
        effect: Optional[GrantEffect] = None,
        include_inactive: bool = False,
        now: Optional[datetime] = None,
        limit: int = 100,
    ) -> tuple[RoleGrantEntity, ...]:
        """List grants with optional admin filtering for management endpoints."""
        query: dict[str, Any] = {}
        if user_id:
            query["user_id"] = user_id
        if role_id is not None:
            query["role_id"] = role_id.value
        if effect is not None:
            query["effect"] = effect.value
        if not include_inactive:
            query["revoked_at"] = None
        bounded_limit = max(1, min(int(limit), 200))
        try:
            cursor = self._col.find(query).sort("created_at", ASCENDING).limit(bounded_limit)
            entities = [_from_doc(doc) for doc in cursor]
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

        if include_inactive:
            return tuple(entities)
        ref_now = normalize_utc_timestamp(now or datetime.now(timezone.utc))
        return tuple(entity for entity in entities if entity.is_active_at(ref_now))

    def revoke_grant(
        self,
        grant_id: str,
        *,
        revoked_by: str,
        revoked_at: datetime,
        reason: Optional[str] = None,
    ) -> Optional[RoleGrantEntity]:
        try:
            updated = self._col.find_one_and_update(
                {"grant_id": grant_id, "revoked_at": None},
                {
                    "$set": {
                        "revoked_at": _mongo_utc(revoked_at),
                        "revoked_by": revoked_by,
                        "revocation_reason": reason,
                    },
                    "$unset": {"active_grant_key": ""},
                },
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return _from_doc(updated) if updated is not None else None

    def count_active_users_with_role(
        self,
        role_id: RoleId,
        *,
        now: Optional[datetime] = None,
    ) -> int:
        ref_now = normalize_utc_timestamp(now or datetime.now(timezone.utc))
        try:
            cursor = self._col.find(
                {
                    "role_id": role_id.value,
                    "effect": GrantEffect.ALLOW.value,
                    "revoked_at": None,
                }
            )
            users = {
                entity.user_id
                for doc in cursor
                if (entity := _from_doc(doc)).is_active_at(ref_now)
            }
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return len(users)


class MongoPolicyVersionRepository(PolicyVersionRepository):
    """MongoDB persistence adapter storing monotonic global authorization policy version."""

    _META_KEY = "global_policy"

    def __init__(self, db: Database) -> None:
        self._col = db["authz_policy_meta"]

    def get_policy_version(self) -> int:
        try:
            doc = self._col.find_one({"meta_key": self._META_KEY})
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        if doc is None or doc.get("policy_version") is None:
            return 1
        return int(doc["policy_version"])

    def bump_policy_version(
        self,
        *,
        updated_by: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> int:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        try:
            self._col.update_one(
                {"meta_key": self._META_KEY},
                {
                    "$setOnInsert": {
                        "meta_key": self._META_KEY,
                        "policy_version": 1,
                        "catalog_version": CATALOG_VERSION,
                        "created_at": now,
                    }
                },
                upsert=True,
            )
            updated = self._col.find_one_and_update(
                {"meta_key": self._META_KEY},
                {
                    "$inc": {"policy_version": 1},
                    "$set": {
                        "updated_at": now,
                        "updated_by": updated_by,
                        "reason": reason,
                        "catalog_version": CATALOG_VERSION,
                    },
                },
                return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError:
            updated = self._col.find_one_and_update(
                {"meta_key": self._META_KEY},
                {"$inc": {"policy_version": 1}, "$set": {"updated_at": now}},
                return_document=ReturnDocument.AFTER,
            )
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return int(updated["policy_version"]) if updated is not None else 2
