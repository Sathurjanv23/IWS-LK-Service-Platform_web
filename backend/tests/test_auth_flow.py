import os
import re
from datetime import timedelta

os.environ.setdefault("SECRET_KEY", "test-only-secret-key-that-is-long-and-random-enough")
os.environ.setdefault("OTP_PEPPER", "test-only-otp-pepper-that-is-long-and-random-enough")
os.environ.setdefault("MAIL_USERNAME", "sender@example.com")
os.environ.setdefault("MAIL_PASSWORD", "test-app-password")
os.environ.setdefault("MAIL_FROM", "sender@example.com")

import mongomock
import pytest
from fastapi.testclient import TestClient

from main import app
from app.routes import auth_routes
from app.services import otp_auth_service
from app.utils import auth as auth_utils


@pytest.fixture()
def client(monkeypatch):
    collection = mongomock.MongoClient().db.users
    collection.create_index("email", unique=True)
    sent = {}

    def fake_email(to_email, subject, body, html_body=None, raise_on_error=True, **kwargs):
        match = re.search(r"\b(\d{6})\b", body)
        sent[to_email] = match.group(1) if match else None
        return True

    monkeypatch.setattr(otp_auth_service, "users_collection", collection)
    monkeypatch.setattr(otp_auth_service, "send_email", fake_email)
    monkeypatch.setattr(auth_routes, "users_collection", collection)
    monkeypatch.setattr(auth_utils, "users_collection", collection)
    return TestClient(app), collection, sent


def payload(email="person@example.com"):
    return {"first_name": "Test", "last_name": "User", "email": email,
            "phone": "0771234567", "role": "CLIENT", "district": "Colombo",
            "town": "Colombo", "password": "Strong1!Password"}


def register(client, email="person@example.com"):
    return client.post("/auth/register", json=payload(email))


def test_complete_register_verify_login_me_and_secret_filtering(client):
    api, users, sent = client
    response = register(api)
    assert response.status_code == 200
    document = users.find_one({"email": "person@example.com"})
    assert "otp_hash" in document and "otp" not in document
    assert sent["person@example.com"] not in response.text
    assert api.post("/auth/login", json={"email": "person@example.com", "password": "Strong1!Password"}).status_code == 403
    verified = api.post("/auth/verify-otp", json={"email": "person@example.com", "otp": sent["person@example.com"]})
    assert verified.status_code == 200
    login = api.post("/auth/login", json={"email": "person@example.com", "password": "Strong1!Password"})
    assert login.status_code == 200
    body = login.json()
    assert body["access_token"] and all(key not in login.text for key in ("otp_hash", "password"))
    me = api.get("/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["email_verified"] is True
    assert api.post("/auth/verify-otp", json={"email": "person@example.com", "otp": sent["person@example.com"]}).status_code == 409
    assert register(api).status_code == 409


def test_registration_validation_duplicates_and_pending_retry(client):
    api, _, _ = client
    bad = payload()
    bad["password"] = "weak"
    assert api.post("/auth/register", json=bad).status_code == 422
    assert register(api).status_code == 200
    pending = register(api)
    assert pending.status_code == 200 and pending.json()["requires_verification"] is True


def test_smtp_failure_leaves_recoverable_pending_account(client, monkeypatch):
    api, users, _ = client
    monkeypatch.setattr(otp_auth_service, "send_email", lambda *args, **kwargs: False)
    response = register(api, "smtp@example.com")
    assert response.status_code == 503
    assert users.find_one({"email": "smtp@example.com", "email_verified": False})


def test_invalid_expired_attempt_lock_and_reuse(client):
    api, users, _ = client
    register(api)
    assert api.post("/auth/verify-otp", json={"email": "person@example.com", "otp": "000000"}).status_code == 400
    users.update_one({"email": "person@example.com"}, {"$set": {"otp_expires_at": otp_auth_service.utcnow() - timedelta(seconds=1)}})
    assert api.post("/auth/verify-otp", json={"email": "person@example.com", "otp": "000000"}).status_code == 400
    users.update_one({"email": "person@example.com"}, {"$set": {
        "otp_expires_at": otp_auth_service.utcnow() + timedelta(minutes=5),
        "otp_attempts": otp_auth_service.settings.OTP_MAX_ATTEMPTS - 1}})
    assert api.post("/auth/verify-otp", json={"email": "person@example.com", "otp": "000000"}).status_code == 423


def test_resend_cooldown_limit_and_old_otp_invalidation(client):
    api, users, sent = client
    register(api)
    old = sent["person@example.com"]
    assert api.post("/auth/resend-otp", json={"email": "person@example.com"}).status_code == 429
    users.update_one({"email": "person@example.com"}, {"$set": {"otp_last_sent_at": otp_auth_service.utcnow() - timedelta(minutes=2)}})
    assert api.post("/auth/resend-otp", json={"email": "person@example.com"}).status_code == 200
    new = sent["person@example.com"]
    assert api.post("/auth/verify-otp", json={"email": "person@example.com", "otp": old}).status_code == 400
    users.update_one({"email": "person@example.com"}, {"$set": {
        "otp_last_sent_at": otp_auth_service.utcnow() - timedelta(minutes=2),
        "otp_resend_count": otp_auth_service.settings.OTP_MAX_RESENDS_PER_HOUR}})
    assert api.post("/auth/resend-otp", json={"email": "person@example.com"}).status_code == 429
    assert new != old


@pytest.mark.parametrize("path", ["/auth/register", "/auth/login", "/auth/verify-otp", "/auth/resend-otp"])
def test_cors_preflight(client, path):
    api, _, _ = client
    response = api.options(path, headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"})
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_unrelated_health_route(client):
    api, _, _ = client
    assert api.get("/health").status_code == 200


def test_google_oauth_url(client, monkeypatch):
    api, _, _ = client
    monkeypatch.setattr(auth_routes.settings, "GOOGLE_CLIENT_ID", "test-google-client-id.apps.googleusercontent.com")
    monkeypatch.setattr(auth_routes.settings, "GOOGLE_CLIENT_SECRET", "test-google-client-secret-placeholder")
    res = api.get("/auth/google/url")
    assert res.status_code == 200
    assert "accounts.google.com" in res.json()["url"]
    assert "test-google-client-id.apps.googleusercontent.com" in res.json()["url"]
