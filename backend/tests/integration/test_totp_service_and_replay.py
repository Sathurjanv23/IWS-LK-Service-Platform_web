"""Unit and persistence tests for Task 042 TOTP provisioning, local SVG QR, and replay cache."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import mongomock
import pyotp
import pytest
from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
from app.infrastructure.security.totp_service import TotpService
from app.modules.identity.mfa_domain import compute_totp_slot, normalize_totp_code
from app.shared.errors import ValidationError
from bson import ObjectId


def test_normalize_totp_code_and_slot():
    assert normalize_totp_code(" 123-456 ") == "123456"
    assert compute_totp_slot(65, period=30) == 2
    with pytest.raises(ValidationError):
        normalize_totp_code("12ab56")


def test_totp_provisioning_local_svg_and_replay_protection():
    db = mongomock.MongoClient().db
    uid = ObjectId()
    uid_str = str(uid)
    db["users"].insert_one({"_id": uid, "email": "totp@iws.lk", "mfa_enabled": False})

    svc = TotpService("task-042-totp-master-key-material-64-chars-long-value", issuer="IWS.LK")
    enc, bundle = svc.generate_provisioning(user_id=uid_str, email="totp@iws.lk")

    # QR is rendered strictly locally as inline SVG without third-party image CDN URLs
    assert "<svg" in bundle.qr_svg
    assert "http://" not in bundle.qr_svg and "https://" not in bundle.qr_svg
    assert bundle.otpauth_uri.startswith("otpauth://totp/")
    assert bundle.manual_entry not in enc

    now = datetime(2026, 12, 10, 5, 0, 15, tzinfo=timezone.utc)
    code = pyotp.TOTP(bundle.manual_entry).at(now)
    slot = svc.verify_matching_slot(
        user_id=uid_str,
        encrypted_envelope=enc,
        raw_code=code,
        used_slots=[],
        now=now,
    )
    assert slot == compute_totp_slot(int(now.timestamp()))

    repo = MongoMfaRepository(db)
    assert repo.save_pending_totp(uid_str, enc, now=now) is True
    assert (
        repo.activate_totp(
            uid_str,
            encrypted_envelope=enc,
            first_used_slot=slot,
            recovery_hashes=["hash-1"],
            now=now,
        )
        is True
    )

    stored = db["users"].find_one({"_id": uid})
    assert "mfa_pending_totp_envelope" not in stored
    assert stored["mfa_enabled"] is True

    # Replay inside same slot is rejected both at service check and atomic DB CAS
    replayed = svc.verify_matching_slot(
        user_id=uid_str,
        encrypted_envelope=stored["mfa_totp_envelope"],
        raw_code=code,
        used_slots=stored["mfa_used_totp_slots"],
        now=now,
    )
    assert replayed is None

    # Concurrent slot claims on next window only permit a single winner
    next_slot = slot + 1
    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(lambda _: repo.claim_totp_slot(uid_str, next_slot, now=now), range(6)))
    assert outcomes.count(True) == 1
    assert outcomes.count(False) == 5
