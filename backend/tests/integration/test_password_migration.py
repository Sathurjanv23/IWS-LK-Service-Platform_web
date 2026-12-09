"""Integration tests for Task 016 transparent CAS password migration on login."""

import bcrypt
import mongomock
from app import database as app_db
from app.routes import auth_routes
from bson import ObjectId
from fastapi.testclient import TestClient
from main import app


def test_legacy_bcrypt_login_upgrades_transparently_to_argon2id(monkeypatch):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    legacy_hash = bcrypt.hashpw(b"LegacyLogin!2026", bcrypt.gensalt(rounds=4)).decode("utf-8")
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Nimal",
            "last_name": "Perera",
            "email": "legacy@iws.lk",
            "password": legacy_hash,
            "password_scheme": "bcrypt",
            "role": "CLIENT",
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])

    client = TestClient(app)
    first = client.post(
        "/auth/login",
        json={"email": "legacy@iws.lk", "password": "LegacyLogin!2026"},
    )
    assert first.status_code == 200
    assert "access_token" in first.json()

    upgraded_doc = db["users"].find_one({"_id": uid})
    assert upgraded_doc is not None
    assert upgraded_doc["password"].startswith("$argon2id$")
    assert upgraded_doc["password"] != legacy_hash
    assert upgraded_doc["password_scheme"] == "argon2id"
    assert upgraded_doc["password_rehashed_at"] is not None

    # Subsequent login continues seamlessly against upgraded Argon2id hash
    second = client.post(
        "/auth/login",
        json={"email": "legacy@iws.lk", "password": "LegacyLogin!2026"},
    )
    assert second.status_code == 200


def test_cas_rehash_aborts_when_password_changed_concurrently_and_skips_suspended(monkeypatch):
    db = mongomock.MongoClient().db
    uid = ObjectId()
    legacy_hash = bcrypt.hashpw(b"AdminLegacy!2026", bcrypt.gensalt(rounds=4)).decode("utf-8")
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Root",
            "last_name": "Admin",
            "email": "admin-legacy@iws.lk",
            "password": legacy_hash,
            "role": "ADMIN",
            "status": "Active",
            "email_verified": True,
        }
    )
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(app_db, "audit_collection", db["audit_log"])

    client = TestClient(app)
    res = client.post(
        "/auth/admin/login",
        json={"email": "admin-legacy@iws.lk", "password": "AdminLegacy!2026"},
    )
    assert res.status_code == 200
    admin_doc = db["users"].find_one({"_id": uid})
    assert admin_doc is not None and admin_doc["password"].startswith("$argon2id$")

    # Stale expected hash CAS helper must never overwrite a newer hash
    newer_hash = admin_doc["password"]
    assert (
        auth_routes._cas_rehash_password_if_needed(
            admin_doc,
            "AdminLegacy!2026",
            legacy_hash,
            True,
        )
        is False
    )
    assert (db["users"].find_one({"_id": uid}) or {})["password"] == newer_hash

    # Suspended user gets 403 without triggering rehash
    susp_uid = ObjectId()
    susp_hash = bcrypt.hashpw(b"Suspended!2026", bcrypt.gensalt(rounds=4)).decode("utf-8")
    db["users"].insert_one(
        {
            "_id": susp_uid,
            "email": "susp@iws.lk",
            "password": susp_hash,
            "role": "CLIENT",
            "status": "Suspended",
            "email_verified": True,
        }
    )
    susp_res = client.post(
        "/auth/login",
        json={"email": "susp@iws.lk", "password": "Suspended!2026"},
    )
    assert susp_res.status_code == 403
    assert (db["users"].find_one({"_id": susp_uid}) or {})["password"] == susp_hash
