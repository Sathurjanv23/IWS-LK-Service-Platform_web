"""Integration tests for additive FEAT-006 MongoDB organization and tenant scoping indexes."""

from __future__ import annotations

import pytest
from app.infrastructure.database.mongo import ensure_indexes
from pymongo.errors import DuplicateKeyError


def test_organization_indexes_registered_and_idempotent(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    # Second call remains completely idempotent
    ensure_indexes(isolated_mongo_db)

    org_keys = {tuple(meta["key"]): meta for meta in isolated_mongo_db["organizations"].index_information().values()}
    assert (("organization_id", 1),) in org_keys and org_keys[(("organization_id", 1),)]["unique"] is True
    assert (("slug", 1),) in org_keys and org_keys[(("slug", 1),)]["unique"] is True
    assert (("owner_user_id", 1), ("status", 1)) in org_keys

    mem_keys = {tuple(meta["key"]): meta for meta in isolated_mongo_db["organization_members"].index_information().values()}
    assert (("organization_id", 1), ("user_id", 1)) in mem_keys and mem_keys[(("organization_id", 1), ("user_id", 1))]["unique"] is True
    assert (("active_member_key", 1),) in mem_keys and mem_keys[(("active_member_key", 1),)]["sparse"] is True

    inv_keys = {tuple(meta["key"]): meta for meta in isolated_mongo_db["organization_invitations"].index_information().values()}
    assert (("token_hash", 1),) in inv_keys and inv_keys[(("token_hash", 1),)]["unique"] is True
    assert (("active_pending_key", 1),) in inv_keys and inv_keys[(("active_pending_key", 1),)]["sparse"] is True

    audit_keys = {tuple(meta["key"]): meta for meta in isolated_mongo_db["organization_audit_logs"].index_information().values()}
    assert (("organization_id", 1), ("occurred_at", -1)) in audit_keys

    task_keys = {tuple(meta["key"]): meta for meta in isolated_mongo_db["tasks"].index_information().values()}
    assert (("organization_id", 1), ("status", 1), ("created_at", -1)) in task_keys
    assert task_keys[(("organization_id", 1), ("status", 1), ("created_at", -1))]["sparse"] is True


def test_sparse_uniqueness_enforces_single_active_pending_invite_while_preserving_history(isolated_mongo_db) -> None:
    ensure_indexes(isolated_mongo_db)
    orgs = isolated_mongo_db["organizations"]
    orgs.insert_one({"organization_id": "o1", "slug": "lanka-ops"})
    with pytest.raises(DuplicateKeyError):
        orgs.insert_one({"organization_id": "o2", "slug": "lanka-ops"})

    invites = isolated_mongo_db["organization_invitations"]
    invites.insert_one(
        {
            "invite_id": "i1",
            "organization_id": "o1",
            "invited_email": "worker@iws.lk",
            "token_hash": "hash-1",
            "status": "pending",
            "active_pending_key": "o1|worker@iws.lk",
        }
    )
    with pytest.raises(DuplicateKeyError):
        invites.insert_one(
            {
                "invite_id": "i2",
                "organization_id": "o1",
                "invited_email": "worker@iws.lk",
                "token_hash": "hash-2",
                "status": "pending",
                "active_pending_key": "o1|worker@iws.lk",
            }
        )
    # Historical revoked invites omit active_pending_key and coexist cleanly
    invites.insert_one({"invite_id": "i3", "organization_id": "o1", "invited_email": "worker@iws.lk", "token_hash": "hash-3", "status": "revoked"})
    invites.insert_one({"invite_id": "i4", "organization_id": "o1", "invited_email": "worker@iws.lk", "token_hash": "hash-4", "status": "expired"})
    assert invites.count_documents({"organization_id": "o1"}) == 3
