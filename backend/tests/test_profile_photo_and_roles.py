import io
import pytest
from PIL import Image
from bson import ObjectId
from fastapi.testclient import TestClient

from main import app
from app.database import users_collection
from app.utils.auth import create_access_token, hash_password


client = TestClient(app)


@pytest.fixture(autouse=True)
def cleanup_users():
    users_collection.delete_many({"email": {"$regex": "@test-profile\\.com$"}})
    yield
    users_collection.delete_many({"email": {"$regex": "@test-profile\\.com$"}})


def create_test_user(email: str, role: str) -> dict:
    user_id = ObjectId()
    doc = {
        "_id": user_id,
        "first_name": "Test",
        "last_name": "User",
        "email": email,
        "phone": "0771234567",
        "password": hash_password("Password123!"),
        "role": role,
        "status": "Active",
        "district": "Colombo",
        "town": "Moratuwa",
    }
    users_collection.insert_one(doc)
    token = create_access_token(user_id=str(user_id), email=email, role=role)
    return {"user": doc, "token": token, "id": str(user_id)}


def test_client_blocked_from_worker_endpoints():
    """Client role must receive 403 when hitting worker endpoints."""
    client_user = create_test_user("client1@test-profile.com", "CLIENT")
    headers = {"Authorization": f"Bearer {client_user['token']}"}

    res = client.get("/worker/profile", headers=headers)
    assert res.status_code == 403
    assert "access denied" in res.json().get("detail", "").lower()

    res = client.post("/worker/skills", json={"skill_name": "Plumbing"}, headers=headers)
    assert res.status_code == 403


def test_worker_allowed_on_worker_endpoints():
    """Worker role must succeed on worker endpoints."""
    worker_user = create_test_user("worker1@test-profile.com", "WORKER")
    headers = {"Authorization": f"Bearer {worker_user['token']}"}

    res = client.get("/worker/profile", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == "worker1@test-profile.com"
    assert "trust_score_data" in data


def test_missing_and_invalid_token_returns_401():
    """Missing or invalid token returns 401."""
    res = client.get("/worker/profile")
    assert res.status_code == 401

    res = client.get("/worker/profile", headers={"Authorization": "Bearer invalid.token.payload"})
    assert res.status_code == 401


def test_worker_add_skill_and_duplicate_prevention():
    """Worker can add skill, but duplicates and invalid lengths are rejected."""
    worker_user = create_test_user("worker2@test-profile.com", "WORKER")
    headers = {"Authorization": f"Bearer {worker_user['token']}"}

    # Valid add
    res = client.post(
        "/worker/skills",
        json={"skill_name": "Electrical Wiring", "category": "Electrical", "level": "Expert"},
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["skill"]["skill_name"] == "Electrical Wiring"

    # Duplicate add (case-insensitive)
    res = client.post(
        "/worker/skills",
        json={"skill_name": "electrical wiring", "category": "Electrical"},
        headers=headers,
    )
    assert res.status_code == 400
    assert "already exists" in res.json()["detail"].lower()

    # Short skill name
    res = client.post(
        "/worker/skills",
        json={"skill_name": "E"},
        headers=headers,
    )
    assert res.status_code == 400


def generate_test_image_bytes(fmt="JPEG", size=(100, 100), color="blue") -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_profile_photo_upload_and_delete_flow():
    """User can upload JPG, PNG, WebP and delete profile photo."""
    user = create_test_user("photo_user@test-profile.com", "CLIENT")
    headers = {"Authorization": f"Bearer {user['token']}"}

    # 1. Upload valid JPEG
    jpeg_bytes = generate_test_image_bytes("JPEG")
    res = client.post(
        "/user/profile-photo",
        headers=headers,
        files={"file": ("avatar.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert res.status_code == 200
    avatar_url = res.json().get("avatar_url")
    assert avatar_url is not None
    assert avatar_url.endswith(".webp")

    # 2. Check user record updated in database
    db_user = users_collection.find_one({"email": "photo_user@test-profile.com"})
    assert db_user.get("avatar_url") == avatar_url

    # 3. Delete profile photo
    del_res = client.delete("/user/profile-photo", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json().get("avatar_url") is None

    db_user = users_collection.find_one({"email": "photo_user@test-profile.com"})
    assert not db_user.get("avatar_url")


def test_profile_photo_rejected_conditions():
    """Unsupported formats, corrupted images, and oversized files are rejected."""
    user = create_test_user("reject_user@test-profile.com", "CLIENT")
    headers = {"Authorization": f"Bearer {user['token']}"}

    # Unsupported format (e.g. text/plain or gif)
    res = client.post(
        "/user/profile-photo",
        headers=headers,
        files={"file": ("test.gif", b"fake gif", "image/gif")},
    )
    assert res.status_code == 415

    # Corrupted / fake image with image/jpeg header
    res = client.post(
        "/user/profile-photo",
        headers=headers,
        files={"file": ("corrupt.jpg", b"not an image", "image/jpeg")},
    )
    assert res.status_code == 400

    # Oversized file (> 5MB)
    fake_large_bytes = b"0" * (5 * 1024 * 1024 + 100)
    res = client.post(
        "/user/profile-photo",
        headers=headers,
        files={"file": ("large.jpg", fake_large_bytes, "image/jpeg")},
    )
    assert res.status_code == 413

    # Spoofed Content-Type wrapping a non-allowlisted TIFF (including mode I) must be rejected
    tiff_buf = io.BytesIO()
    Image.new("I", (4, 4), -1).save(tiff_buf, format="TIFF")
    res = client.post(
        "/user/profile-photo",
        headers=headers,
        files={"file": ("crafted.png", tiff_buf.getvalue(), "image/png")},
    )
    assert res.status_code == 400
