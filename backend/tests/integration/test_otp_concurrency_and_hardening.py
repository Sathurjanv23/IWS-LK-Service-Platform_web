"""Concurrency & security tests for Task 032 atomic OTP verify/resend hardening."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import mongomock
from app.services import otp_auth_service
from fastapi.testclient import TestClient
from main import app


def _register_user(monkeypatch, *, email: str):
    db = mongomock.MongoClient().db
    sent: dict[str, list[str]] = {}

    def fake_send_email(to_email, subject, body, html_body=None, raise_on_error=True, **kwargs):
        match = re.search(r"\b(\d{6})\b", body)
        if match:
            sent.setdefault(to_email, []).append(match.group(1))
        return True

    monkeypatch.setattr(otp_auth_service, "users_collection", db["users"])
    monkeypatch.setattr(otp_auth_service, "send_email", fake_send_email)

    client = TestClient(app)
    res = client.post(
        "/auth/register",
        json={
            "first_name": "Malith",
            "last_name": "Silva",
            "email": email,
            "phone": "0771234567",
            "role": "CLIENT",
            "district": "Colombo",
            "town": "Colombo",
            "password": "OtpHardened!2026LongEnough",
        },
    )
    assert res.status_code == 200
    return client, db, sent


def test_concurrent_verify_otp_allows_single_atomic_success(monkeypatch):
    _, db, sent = _register_user(monkeypatch, email="race-otp@iws.lk")
    otp = sent["race-otp@iws.lk"][-1]

    def _submit():
        c = TestClient(app)
        return c.post("/auth/verify-otp", json={"email": "race-otp@iws.lk", "otp": otp}).status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(lambda _: _submit(), range(6)))

    assert codes.count(200) == 1
    assert codes.count(409) == 5
    doc = db["users"].find_one({"email": "race-otp@iws.lk"})
    assert doc["email_verified"] is True
    assert doc["status"] == "Active"


def test_cross_email_otp_rejection_and_exhausted_attempt_lock(monkeypatch):
    client, db, sent = _register_user(monkeypatch, email="user-one@iws.lk")
    client.post(
        "/auth/register",
        json={
            "first_name": "Nimal",
            "last_name": "Perera",
            "email": "user-two@iws.lk",
            "phone": "0777654321",
            "role": "WORKER",
            "district": "Kandy",
            "town": "Kandy",
            "password": "OtpHardened!2026LongEnough",
        },
    )
    otp_one = sent["user-one@iws.lk"][-1]

    # Submitting user-one's code for user-two must fail
    cross = client.post("/auth/verify-otp", json={"email": "user-two@iws.lk", "otp": otp_one})
    assert cross.status_code == 400

    # Once otp_attempts reaches max without otp_locked_until written yet, valid OTP still fails closed -> 423
    db["users"].update_one(
        {"email": "user-one@iws.lk"},
        {"$set": {"otp_attempts": otp_auth_service.settings.OTP_MAX_ATTEMPTS}},
    )
    locked = client.post("/auth/verify-otp", json={"email": "user-one@iws.lk", "otp": otp_one})
    assert locked.status_code == 423
    assert db["users"].find_one({"email": "user-one@iws.lk"})["otp_locked_until"] is not None


def test_resend_cas_blocks_concurrent_duplicate_sends(monkeypatch):
    client, db, sent = _register_user(monkeypatch, email="cas-resend@iws.lk")
    past = otp_auth_service.utcnow() - timedelta(minutes=5)
    db["users"].update_one(
        {"email": "cas-resend@iws.lk"},
        {"$set": {"otp_last_sent_at": past}},
    )

    class RacingResendCollection:
        def __init__(self, inner):
            self._inner = inner
            self._raced = False

        def find_one(self, query):
            return self._inner.find_one(query)

        def update_one(self, filt, update):
            if not self._raced:
                self._raced = True
                # Simulate winning concurrent request updating otp_last_sent_at first
                self._inner.update_one(
                    {"_id": filt["_id"]},
                    {"$set": {"otp_last_sent_at": otp_auth_service.utcnow()}},
                )
            return self._inner.update_one(filt, update)

    monkeypatch.setattr(otp_auth_service, "users_collection", RacingResendCollection(db["users"]))
    res = client.post("/api/v1/auth/resend-otp", json={"email": "cas-resend@iws.lk"})
    assert res.status_code == 429
    # Only the initial registration email was sent; lost race never emailed a duplicate OTP
    assert len(sent["cas-resend@iws.lk"]) == 1
