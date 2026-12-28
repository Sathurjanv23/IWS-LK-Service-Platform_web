"""Integration tests for organization invitation issue, list, resend, revoke, and recipient accept/reject routes (Task 026)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import mongomock
from app.bootstrap.app_factory import create_app
from app.bootstrap.org_providers import get_org_invite_delivery_port
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.organizations.invitations import InviteDeliveryPort, OrganizationInviteEntity
from app.routes import auth_routes
from app.utils import auth as auth_utils
from bson import ObjectId
from fastapi.testclient import TestClient


class _CapturingDeliveryPort(InviteDeliveryPort):
    def __init__(self) -> None:
        self.sent: list[dict[str, str]] = []

    def send_organization_invite(
        self,
        *,
        invitation: OrganizationInviteEntity,
        organization_name: str,
        raw_token: str,
        invited_by_name: str,
    ) -> bool:
        self.sent.append(
            {
                "invite_id": invitation.invite_id,
                "email": invitation.invited_email,
                "org": organization_name,
                "raw_token": raw_token,
                "invited_by": invited_by_name,
            }
        )
        return True


def _build_env(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "org-invite-routes-test-secret-key-at-least-64-characters-long-here",
            "OTP_PEPPER": "org-invite-routes-otp-pepper-for-testing-purposes-here",
            "INVITE_PEPPER": "org-invite-routes-hmac-pepper-for-testing-purposes",
            "ORG_INVITE_RESEND_COOLDOWN_SECONDS": "0",
            "ORG_INVITE_MAX_RESENDS": "2",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )

    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "settings", cfg)

    capturer = _CapturingDeliveryPort()
    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_org_invite_delivery_port] = lambda: capturer
    return db, cfg, TestClient(app), capturer


def _insert_user(db, *, email: str, role: str = "BUSINESS") -> str:
    uid = ObjectId()
    db["users"].insert_one(
        {
            "_id": uid,
            "first_name": "Invite",
            "last_name": "User",
            "email": email,
            "role": role,
            "status": "Active",
            "email_verified": True,
        }
    )
    return str(uid)


def _auth_header(cfg: EnterpriseSettings, uid: str, email: str, role: str = "BUSINESS") -> dict[str, str]:
    token = AccessTokenService(cfg.auth).create_access_token(
        user_id=uid,
        email=email,
        role=role,
        expires_minutes=15,
        now=datetime.now(timezone.utc),
    )
    return {"Authorization": f"Bearer {token}"}


def test_org_invitation_issue_resend_revoke_mine_accept_reject_and_multi_org(monkeypatch) -> None:
    db, cfg, client, capturer = _build_env(monkeypatch)
    owner_a = _insert_user(db, email="owner-a@iws.lk")
    owner_b = _insert_user(db, email="owner-b@iws.lk")
    invitee_id = _insert_user(db, email="engineer@iws.lk", role="CLIENT")
    other_id = _insert_user(db, email="stranger@iws.lk", role="CLIENT")

    h_owner_a = _auth_header(cfg, owner_a, "owner-a@iws.lk")
    h_owner_b = _auth_header(cfg, owner_b, "owner-b@iws.lk")
    h_invitee = _auth_header(cfg, invitee_id, "engineer@iws.lk", role="CLIENT")
    h_other = _auth_header(cfg, other_id, "stranger@iws.lk", role="CLIENT")

    org_a = client.post("/organizations", headers=h_owner_a, json={"display_name": "Org Alpha"}).json()[
        "organization"
    ]["organization_id"]
    org_b = client.post("/organizations", headers=h_owner_b, json={"display_name": "Org Beta"}).json()[
        "organization"
    ]["organization_id"]

    # Unauthenticated calls fail closed with 401
    assert client.get("/organizations/invitations/mine").status_code == 401
    assert client.post("/api/v1/organizations/invitations/accept", json={"token": "x" * 24}).status_code == 401

    # Owner invite role forbidden
    assert (
        client.post(
            f"/organizations/{org_a}/invitations",
            headers=h_owner_a,
            json={"invited_email": "engineer@iws.lk", "role": "owner"},
        ).status_code
        == 400
    )

    # 1. Issue invitation for Org A & confirm secret hash/raw token stay out of HTTP response & DB plaintext
    inv_a_res = client.post(
        f"/organizations/{org_a}/invitations",
        headers=h_owner_a,
        json={"invited_email": "Engineer@IWS.LK", "role": "admin"},
    )
    assert inv_a_res.status_code == 201
    inv_a_body = inv_a_res.json()
    assert inv_a_body["delivered"] is True
    assert "raw_token" not in inv_a_body and "token_hash" not in inv_a_body["invitation"]
    inv_a_id = inv_a_body["invitation"]["invite_id"]
    token_a1 = capturer.sent[-1]["raw_token"]

    stored_doc = db["organization_invitations"].find_one({"invite_id": inv_a_id})
    assert stored_doc is not None and stored_doc["token_hash"] != token_a1

    # 2. List org invitations & recipient /invitations/mine (route ordering not shadowed by /{org_id})
    assert client.get(f"/organizations/{org_a}/invitations", headers=h_other).status_code == 403
    org_list = client.get(f"/api/v1/organizations/{org_a}/invitations", headers=h_owner_a)
    assert org_list.status_code == 200
    assert org_list.json()["meta"]["total"] == 1

    mine_res = client.get("/organizations/invitations/mine", headers=h_invitee)
    assert mine_res.status_code == 200
    assert mine_res.json()["meta"]["total"] == 1

    # 3. Immediate resend respects cooldown (429), then after cooldown rotates token digest
    cooldown_hit = client.post(f"/organizations/{org_a}/invitations/{inv_a_id}/resend", headers=h_owner_a)
    assert cooldown_hit.status_code == 429
    db["organization_invitations"].update_one(
        {"invite_id": inv_a_id},
        {"$set": {"last_sent_at": datetime.now(timezone.utc) - timedelta(minutes=10)}},
    )
    resend1 = client.post(f"/organizations/{org_a}/invitations/{inv_a_id}/resend", headers=h_owner_a)
    assert resend1.status_code == 200
    assert resend1.json()["invitation"]["resend_count"] == 1
    token_a2 = capturer.sent[-1]["raw_token"]
    assert token_a2 != token_a1

    # Old rotated token fails
    assert (
        client.post(
            "/organizations/invitations/accept",
            headers=h_invitee,
            json={"token": token_a1},
        ).status_code
        == 404
    )

    # Wrong recipient user email fails fail-closed
    assert (
        client.post(
            "/organizations/invitations/accept",
            headers=h_other,
            json={"token": token_a2},
        ).status_code
        == 403
    )

    # 4. Invitee accepts Org A invite and joins multi-org Org B too!
    accept_a = client.post(
        "/api/v1/organizations/invitations/accept",
        headers=h_invitee,
        json={"token": token_a2},
    )
    assert accept_a.status_code == 200
    assert accept_a.json()["invitation"]["status"] == "accepted"
    assert accept_a.json()["membership"]["role"] == "admin"

    # Token reuse blocked
    assert (
        client.post(
            "/organizations/invitations/accept",
            headers=h_invitee,
            json={"token": token_a2},
        ).status_code
        in (400, 409)
    )

    inv_b_res = client.post(
        f"/organizations/{org_b}/invitations",
        headers=h_owner_b,
        json={"invited_email": "engineer@iws.lk", "role": "member"},
    )
    assert inv_b_res.status_code == 201
    token_b = capturer.sent[-1]["raw_token"]
    accept_b = client.post("/organizations/invitations/accept", headers=h_invitee, json={"token": token_b})
    assert accept_b.status_code == 200

    my_orgs = client.get("/organizations", headers=h_invitee)
    assert my_orgs.status_code == 200
    assert my_orgs.json()["meta"]["total"] == 2

    # 5. Revoke & reject flows for another invite
    inv_reject = client.post(
        f"/organizations/{org_a}/invitations",
        headers=h_owner_a,
        json={"invited_email": "stranger@iws.lk", "role": "viewer"},
    )
    assert inv_reject.status_code == 201
    rej_id = inv_reject.json()["invitation"]["invite_id"]
    rejected = client.post(
        "/api/v1/organizations/invitations/reject",
        headers=h_other,
        json={"organization_id": org_a, "invite_id": rej_id},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    inv_rev = client.post(
        f"/organizations/{org_a}/invitations",
        headers=h_owner_a,
        json={"invited_email": "stranger@iws.lk", "role": "viewer"},
    )
    rev_id = inv_rev.json()["invitation"]["invite_id"]
    revoked = client.post(f"/api/v1/organizations/{org_a}/invitations/{rev_id}/revoke", headers=h_owner_a)
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
    # Revoked invite cannot be accepted
    rev_tok = capturer.sent[-1]["raw_token"]
    assert (
        client.post(
            "/organizations/invitations/accept",
            headers=h_other,
            json={"token": rev_tok},
        ).status_code
        == 409
    )

    # Expired invite rejection test
    inv_exp = client.post(
        f"/organizations/{org_a}/invitations",
        headers=h_owner_a,
        json={"invited_email": "stranger@iws.lk", "role": "viewer"},
    )
    exp_id = inv_exp.json()["invitation"]["invite_id"]
    exp_tok = capturer.sent[-1]["raw_token"]
    db["organization_invitations"].update_one(
        {"invite_id": exp_id},
        {
            "$set": {
                "created_at": datetime.now(timezone.utc) - timedelta(hours=10),
                "expires_at": datetime.now(timezone.utc) - timedelta(hours=1),
            }
        },
    )
    assert (
        client.post(
            "/organizations/invitations/accept",
            headers=h_other,
            json={"token": exp_tok},
        ).status_code
        == 400
    )
