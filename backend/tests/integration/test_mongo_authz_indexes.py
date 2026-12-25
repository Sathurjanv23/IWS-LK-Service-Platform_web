"""Integration tests for additive FEAT-005 MongoDB authorization indexes (Task 012)."""

from __future__ import annotations

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from pymongo.errors import DuplicateKeyError


def test_authorization_indexes_registered_and_idempotent(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)

    grants_info = isolated_mongo_db["authz_role_grants"].index_information()
    grants_keys = {tuple(meta["key"]): meta for meta in grants_info.values()}
    assert (("grant_id", 1),) in grants_keys
    assert grants_keys[(("grant_id", 1),)]["unique"] is True
    assert (("active_grant_key", 1),) in grants_keys
    assert grants_keys[(("active_grant_key", 1),)]["unique"] is True
    assert grants_keys[(("active_grant_key", 1),)]["sparse"] is True
    assert (("user_id", 1), ("revoked_at", 1), ("expires_at", 1)) in grants_keys
    assert (("role_id", 1), ("revoked_at", 1)) in grants_keys

    audit_info = isolated_mongo_db["authz_audit_logs"].index_information()
    audit_keys = {tuple(meta["key"]): meta for meta in audit_info.values()}
    assert (("event_id", 1),) in audit_keys
    assert audit_keys[(("event_id", 1),)]["unique"] is True
    assert (("actor_user_id", 1), ("occurred_at", -1)) in audit_keys
    assert (("target_user_id", 1), ("occurred_at", -1)) in audit_keys
    assert (("decision_outcome", 1), ("occurred_at", -1)) in audit_keys
    assert (("correlation_id", 1), ("occurred_at", -1)) in audit_keys
    assert (("expires_at", 1),) in audit_keys
    assert audit_keys[(("expires_at", 1),)]["expireAfterSeconds"] == 0

    meta_info = isolated_mongo_db["authz_policy_meta"].index_information()
    meta_keys = {tuple(meta["key"]): meta for meta in meta_info.values()}
    assert (("meta_key", 1),) in meta_keys
    assert meta_keys[(("meta_key", 1),)]["unique"] is True


def test_active_grant_sparse_uniqueness_allows_revoked_history(isolated_mongo_db) -> None:
    grants = isolated_mongo_db["authz_role_grants"]
    grants.insert_one(
        {
            "grant_id": "g-active-1",
            "user_id": "u-1",
            "active_grant_key": "u-1|allow|SUPPORT_ADMIN||platform|*",
            "revoked_at": None,
        }
    )

    with pytest.raises(DuplicateKeyError):
        grants.insert_one(
            {
                "grant_id": "g-active-2",
                "user_id": "u-1",
                "active_grant_key": "u-1|allow|SUPPORT_ADMIN||platform|*",
                "revoked_at": None,
            }
        )

    # Revoked records omit active_grant_key so multiple historical grants coexist
    grants.insert_one({"grant_id": "g-hist-1", "user_id": "u-1", "revoked_at": "2026-12-01"})
    grants.insert_one({"grant_id": "g-hist-2", "user_id": "u-1", "revoked_at": "2026-12-02"})
    assert grants.count_documents({"user_id": "u-1"}) == 3
