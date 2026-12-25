"""Regression tests for SEC-002: authenticated and resource-authorized file access."""

import os
import mongomock
from bson import ObjectId
from fastapi.testclient import TestClient
import main as main_module
from main import app, PROFILE_PHOTO_DIR, PRIVATE_UPLOAD_DIR
from app.utils.auth import get_current_user


def _make_user(user_id: str, role: str = "CLIENT"):
    return {"_id": user_id, "email": f"{user_id}@example.com", "role": role}


def test_unauthenticated_upload_access_rejected():
    client = TestClient(app)
    assert client.get("/uploads/profile-photos/nonexistent.webp").status_code == 401
    assert client.get("/uploads/private/file123").status_code == 401


def test_authenticated_missing_and_invalid_identifiers(monkeypatch):
    monkeypatch.setattr(main_module, "db", mongomock.MongoClient().db)
    app.dependency_overrides[get_current_user] = lambda: _make_user("507f1f77bcf86cd799439011")
    try:
        client = TestClient(app)
        assert client.get("/uploads/profile-photos/does_not_exist_12345.webp").status_code == 404
        assert client.get("/uploads/profile-photos/bad.exe").status_code == 400
        assert client.get("/uploads/profile-photos/..%2F..%2Fmain.py").status_code in (400, 404)
        assert client.get("/uploads/private/invalid!id").status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_authenticated_profile_photo_served_with_security_headers(monkeypatch):
    monkeypatch.setattr(main_module, "db", mongomock.MongoClient().db)
    os.makedirs(PROFILE_PHOTO_DIR, exist_ok=True)
    test_file = os.path.join(PROFILE_PHOTO_DIR, "_sec002_test_avatar.webp")
    with open(test_file, "wb") as f:
        f.write(b"RIFFfakewebp")
    app.dependency_overrides[get_current_user] = lambda: _make_user("507f1f77bcf86cd799439011")
    try:
        client = TestClient(app)
        res = client.get("/uploads/profile-photos/_sec002_test_avatar.webp")
        assert res.status_code == 200
        assert res.headers.get("x-content-type-options") == "nosniff"
    finally:
        app.dependency_overrides.clear()
        if os.path.exists(test_file):
            os.remove(test_file)


def test_private_file_resource_authorization(monkeypatch):
    os.makedirs(PRIVATE_UPLOAD_DIR, exist_ok=True)
    storage_name = "_sec002_private_doc.pdf"
    test_file = os.path.join(PRIVATE_UPLOAD_DIR, storage_name)
    with open(test_file, "wb") as f:
        f.write(b"%PDF-1.4 fake")

    mock_db = mongomock.MongoClient().db
    owner_id = str(ObjectId())
    worker_id = str(ObjectId())
    stranger_id = str(ObjectId())
    task_id = ObjectId()

    mock_db["tasks"].insert_one({
        "_id": task_id,
        "client_id": owner_id,
        "assigned_worker_id": worker_id,
    })
    mock_db["files"].insert_one({
        "file_id": "doc_001",
        "owner_id": owner_id,
        "task_id": str(task_id),
        "storage_name": storage_name,
        "original_name": "contract.pdf",
    })

    monkeypatch.setattr(main_module, "db", mock_db)
    monkeypatch.setattr(main_module, "tasks_collection", mock_db["tasks"])

    client = TestClient(app)
    try:
        # Owner allowed
        app.dependency_overrides[get_current_user] = lambda: _make_user(owner_id, "CLIENT")
        res = client.get("/uploads/private/doc_001")
        assert res.status_code == 200
        assert res.headers.get("x-content-type-options") == "nosniff"

        # Assigned task participant allowed
        app.dependency_overrides[get_current_user] = lambda: _make_user(worker_id, "WORKER")
        assert client.get("/uploads/private/doc_001").status_code == 200

        # Admin allowed
        app.dependency_overrides[get_current_user] = lambda: _make_user(stranger_id, "ADMIN")
        assert client.get("/uploads/private/doc_001").status_code == 200

        # Unrelated cross-user rejected (403)
        app.dependency_overrides[get_current_user] = lambda: _make_user(stranger_id, "CLIENT")
        assert client.get("/uploads/private/doc_001").status_code == 403
    finally:
        app.dependency_overrides.clear()
        if os.path.exists(test_file):
            os.remove(test_file)
