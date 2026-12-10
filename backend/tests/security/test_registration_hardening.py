"""Security regression tests for Task 029 registration privilege, race, and metadata hardening."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import mongomock
import pytest
from app.services import otp_auth_service
from fastapi import HTTPException
from fastapi.testclient import TestClient
from main import app


def _valid_payload(email: str = "safe-user@iws.lk", role: str = "CLIENT") -> dict:
    return {
        "first_name": "Ruwan",
        "last_name": "Perera",
        "email": email,
        "phone": "0771234567",
        "role": role,
        "district": "Colombo",
        "town": "Colombo",
        "password": "SafeRegister!2026LongEnough",
    }


def test_registration_blocks_privileged_roles_at_api_and_service_layers(monkeypatch):
    db = mongomock.MongoClient().db
    monkeypatch.setattr(otp_auth_service, "users_collection", db["users"])
    monkeypatch.setattr(otp_auth_service, "send_email", lambda *args, **kwargs: True)

    client = TestClient(app)
    for bad_role in ("ADMIN", "SUPER_ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"):
        res = client.post("/api/v1/auth/register", json=_valid_payload(role=bad_role))
        assert res.status_code == 422

        with pytest.raises(HTTPException) as exc:
            otp_auth_service.register(
                SimpleNamespace(**_valid_payload(role=bad_role))
            )
        assert exc.value.status_code == 403


def test_registration_persists_argon2id_normalized_email_and_resists_lockout_bypass(monkeypatch):
    db = mongomock.MongoClient().db
    db["users"].create_index("email", unique=True)
    db["users"].create_index("normalized_email", unique=True, sparse=True)
    monkeypatch.setattr(otp_auth_service, "users_collection", db["users"])
    monkeypatch.setattr(otp_auth_service, "send_email", lambda *args, **kwargs: True)

    client = TestClient(app)
    body = _valid_payload(email="  MixedCase.User@IWS.LK  ", role="worker")
    body["admin_role"] = "SUPER_ADMIN"  # Attempted mass-assignment must be ignored

    res = client.post("/auth/register", json=body)
    assert res.status_code == 200
    assert res.json()["requires_verification"] is True

    doc = db["users"].find_one({"email": "mixedcase.user@iws.lk"})
    assert doc is not None
    assert doc["normalized_email"] == "mixedcase.user@iws.lk"
    assert doc["role"] == "WORKER"
    assert doc["password"].startswith("$argon2id$")
    assert doc["password_scheme"] == "argon2id"
    assert doc["password_updated_at"] is not None
    assert doc["status"] == "Pending"
    assert doc["email_verified"] is False
    assert "otp" not in doc
    assert "admin_role" not in doc

    # Pending account under OTP lockout cannot bypass lock by re-submitting /register
    future_lock = datetime.now(timezone.utc) + timedelta(minutes=10)
    db["users"].update_one({"_id": doc["_id"]}, {"$set": {"otp_locked_until": future_lock}})
    locked_res = client.post("/auth/register", json=_valid_payload(email="mixedcase.user@iws.lk"))
    assert locked_res.status_code == 423


def test_registration_concurrent_verification_race_returns_409(monkeypatch):
    db = mongomock.MongoClient().db
    monkeypatch.setattr(otp_auth_service, "send_email", lambda *args, **kwargs: True)

    class RacingCollection:
        def __init__(self, inner):
            self._inner = inner

        def find_one(self, query):
            return self._inner.find_one(query)

        def update_one(self, filt, update):
            # Simulate concurrent /verify-otp flipping email_verified=True right before pending update runs
            self._inner.update_one({"_id": filt["_id"]}, {"$set": {"email_verified": True}})
            return self._inner.update_one(filt, update)

    db["users"].insert_one(
        {
            "email": "race@iws.lk",
            "normalized_email": "race@iws.lk",
            "email_verified": False,
            "status": "Pending",
        }
    )
    monkeypatch.setattr(otp_auth_service, "users_collection", RacingCollection(db["users"]))

    with pytest.raises(HTTPException) as exc:
        otp_auth_service.register(SimpleNamespace(**_valid_payload(email="race@iws.lk")))
    assert exc.value.status_code == 409
