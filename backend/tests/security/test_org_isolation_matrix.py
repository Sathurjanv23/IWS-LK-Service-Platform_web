"""Security isolation matrix, spoofing, BOLA, lifecycle locks, and concurrency race suite (Task 029)."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import main as main_module
import mongomock
from app.bootstrap.app_factory import create_app
from app.bootstrap.org_providers import get_org_invite_delivery_port
from app.core.settings import EnterpriseSettings
from app.database import get_db
from app.infrastructure.database.mongo import ensure_indexes
from app.infrastructure.database.repositories.org_audit_repository import MongoOrgAuditRepository
from app.infrastructure.database.repositories.org_invitation_repository import MongoInvitationRepository
from app.infrastructure.database.repositories.org_membership_repository import MongoMembershipRepository
from app.infrastructure.database.repositories.org_repository import MongoOrganizationRepository
from app.infrastructure.security.jwt_service import AccessTokenService
from app.modules.organizations.invitation_service import InvitationWorkflowService
from app.modules.organizations.invitations import InviteDeliveryPort, OrganizationInviteEntity
from app.modules.organizations.membership import JoinMethod, MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.membership_service import MembershipManagementService
from app.routes import (
    admin_routes,
    application_routes,
    auth_routes,
    client_routes,
    task_routes,
    user_routes,
)
from app.shared.errors import ConflictError, DomainRuleError, DuplicateResourceError
from app.utils import auth as auth_utils
from app.utils import helpers as helpers_mod
from bson import ObjectId
from fastapi.testclient import TestClient


class _CaptureInvitePort(InviteDeliveryPort):
    def __init__(self) -> None:
        self.tokens: list[str] = []

    def send_organization_invite(
        self,
        *,
        invitation: OrganizationInviteEntity,
        organization_name: str,
        raw_token: str,
        invited_by_name: str,
    ) -> bool:
        self.tokens.append(raw_token)
        return True


def _build_multi_tenant_universe(monkeypatch):
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    cfg = EnterpriseSettings(
        {
            "APP_ENV": "test",
            "SECRET_KEY": "org-security-matrix-secret-key-at-least-64-characters-long-here",
            "OTP_PEPPER": "org-security-matrix-otp-pepper-for-testing-purposes-here",
            "INVITE_PEPPER": "org-security-matrix-hmac-pepper-for-testing-purposes",
            "FRONTEND_URL": "http://localhost:5173",
            "ALLOWED_ORIGINS": "http://localhost:5173",
        }
    )

    monkeypatch.setattr(auth_utils, "users_collection", db["users"])
    monkeypatch.setattr(auth_utils, "settings", cfg)
    monkeypatch.setattr(auth_routes, "users_collection", db["users"])
    monkeypatch.setattr(auth_routes, "settings", cfg)
    monkeypatch.setattr(admin_routes, "users_collection", db["users"])
    monkeypatch.setattr(admin_routes, "audit_collection", db["audit_log"])
    monkeypatch.setattr(task_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(task_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(client_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(client_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(client_routes, "users_collection", db["users"])
    monkeypatch.setattr(application_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(application_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(user_routes, "tasks_collection", db["tasks"])
    monkeypatch.setattr(user_routes, "applications_collection", db["applications"])
    monkeypatch.setattr(user_routes, "users_collection", db["users"])
    monkeypatch.setattr(helpers_mod, "users_collection", db["users"])
    monkeypatch.setattr(helpers_mod, "notifications_collection", db["notifications"])
    monkeypatch.setattr(main_module, "db", db)
    monkeypatch.setattr(main_module, "tasks_collection", db["tasks"])

    port = _CaptureInvitePort()
    app = create_app(custom_settings=cfg, init_db_on_startup=False)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_org_invite_delivery_port] = lambda: port

    def insert_user(email: str, role: str = "BUSINESS", admin_role: str | None = None) -> tuple[str, dict[str, str]]:
        uid = ObjectId()
        doc = {
            "_id": uid,
            "first_name": role.title(),
            "last_name": "Matrix",
            "email": email,
            "role": role,
            "status": "Active",
            "email_verified": True,
        }
        if admin_role:
            doc["admin_role"] = admin_role
        db["users"].insert_one(doc)
        tok = AccessTokenService(cfg.auth).create_access_token(
            user_id=str(uid),
            email=email,
            role=role,
            expires_minutes=15,
            now=datetime.now(timezone.utc),
        )
        return str(uid), {"Authorization": f"Bearer {tok}"}

    client = TestClient(app)
    owner_a, h_owner_a = insert_user("owner-a@matrix.lk", "BUSINESS")
    admin_a, h_admin_a = insert_user("admin-a@matrix.lk", "CLIENT")
    member_a, h_member_a = insert_user("member-a@matrix.lk", "CLIENT")
    viewer_a, h_viewer_a = insert_user("viewer-a@matrix.lk", "CLIENT")
    owner_b, h_owner_b = insert_user("owner-b@matrix.lk", "BUSINESS")
    personal_u, h_personal = insert_user("personal@matrix.lk", "CLIENT")
    worker_ext, h_worker = insert_user("worker@matrix.lk", "WORKER")
    ver_admin, h_ver_admin = insert_user("ver@matrix.lk", "ADMIN", "VERIFICATION_ADMIN")
    sup_admin, h_sup_admin = insert_user("sup@matrix.lk", "ADMIN", "SUPPORT_ADMIN")

    org_a_view = client.post("/organizations", headers=h_owner_a, json={"display_name": "Alpha Corp"}).json()
    org_b_view = client.post("/organizations", headers=h_owner_b, json={"display_name": "Beta Corp"}).json()
    org_c_view = client.post("/organizations", headers=h_owner_a, json={"display_name": "Gamma Hold"}).json()
    org_d_view = client.post("/organizations", headers=h_owner_a, json={"display_name": "Delta Archived"}).json()

    org_a = org_a_view["organization"]["organization_id"]
    org_b = org_b_view["organization"]["organization_id"]
    org_c = org_c_view["organization"]["organization_id"]
    org_d = org_d_view["organization"]["organization_id"]

    t0 = datetime.now(timezone.utc)
    mem_repo = MongoMembershipRepository(db)
    for mid, uid, role in (
        ("mat_adm_a", admin_a, MemberRole.ADMIN),
        ("mat_mem_a", member_a, MemberRole.MEMBER),
        ("mat_view_a", viewer_a, MemberRole.VIEWER),
    ):
        mem_repo.add_member(
            OrganizationMemberEntity(
                member_id=mid,
                organization_id=org_a,
                user_id=uid,
                role=role,
                status=MemberStatus.ACTIVE,
                joined_at=t0,
                updated_at=t0,
                join_method=JoinMethod.INVITATION,
            )
        )

    assert client.post(f"/organizations/{org_c}/suspend", headers=h_owner_a, json={"reason": "Suspension matrix check"}).status_code == 200
    assert client.post(f"/organizations/{org_d}/archive", headers=h_owner_a).status_code == 200

    return {
        "db": db,
        "cfg": cfg,
        "client": client,
        "port": port,
        "orgs": {"a": org_a, "b": org_b, "c": org_c, "d": org_d},
        "users": {
            "owner_a": (owner_a, h_owner_a),
            "admin_a": (admin_a, h_admin_a),
            "member_a": (member_a, h_member_a),
            "viewer_a": (viewer_a, h_viewer_a),
            "owner_b": (owner_b, h_owner_b),
            "personal": (personal_u, h_personal),
            "worker": (worker_ext, h_worker),
            "ver_admin": (ver_admin, h_ver_admin),
            "sup_admin": (sup_admin, h_sup_admin),
        },
    }


def test_cross_tenant_spoofing_and_bola_matrix(monkeypatch) -> None:
    env = _build_multi_tenant_universe(monkeypatch)
    db = env["db"]
    client: TestClient = env["client"]
    orgs = env["orgs"]
    users = env["users"]

    _, h_owner_a = users["owner_a"]
    _, h_admin_a = users["admin_a"]
    _, h_member_a = users["member_a"]
    _, h_viewer_a = users["viewer_a"]
    _, h_owner_b = users["owner_b"]
    _, h_personal = users["personal"]
    _, h_ver_admin = users["ver_admin"]

    # Seed Org A internal task, Org A invite, and Personal task
    org_a_task_res = client.post(
        "/tasks/",
        headers={**h_owner_a, "X-Organization-Id": orgs["a"]},
        json={
            "title": "Org A Vault Maintenance",
            "category": "Security",
            "budget": 15000,
            "description": "Internal tenant work",
            "visibility": "organization_only",
            "organization_id": orgs["b"],  # Spoofed body field ignored in favor of schema + verified header
        },
    )
    assert org_a_task_res.status_code == 200
    org_a_task_id = org_a_task_res.json()["id"]
    assert org_a_task_res.json()["task"]["organizationId"] == orgs["a"]

    personal_task_id = client.post(
        "/tasks/",
        headers=h_personal,
        json={
            "title": "Personal Lawn Service",
            "category": "Gardening",
            "budget": 2500,
            "description": "Home garden work",
        },
    ).json()["id"]

    inv_a = client.post(
        f"/organizations/{orgs['a']}/invitations",
        headers=h_owner_a,
        json={"invited_email": "new-hire@matrix.lk", "role": "member"},
    )
    assert inv_a.status_code == 201
    inv_a_id = inv_a.json()["invitation"]["invite_id"]

    # Spoofed X-Organization-Id matrix across different users & archived org fails closed with 403
    for hdr, bad_org in (
        (h_owner_b, orgs["a"]),
        (h_personal, orgs["a"]),
        (h_owner_b, "org_does_not_exist"),
        (h_owner_a, orgs["d"]),  # Archived org cannot be selected via header
    ):
        spoofed = {**hdr, "X-Organization-Id": bad_org}
        assert client.get("/tasks/my-tasks", headers=spoofed).status_code == 403
        assert client.get("/client/tasks", headers=spoofed).status_code == 403
        assert client.get(f"/tasks/{org_a_task_id}", headers=spoofed).status_code == 403

    assert db["organization_audit_logs"].count_documents({"event_type": "tenant_context_denied"}) >= 4

    # Header-vs-path mismatch blocked with 403 even for Owner A
    assert (
        client.get(
            f"/organizations/{orgs['a']}",
            headers={**h_owner_a, "X-Organization-Id": orgs["b"]},
        ).status_code
        == 403
    )

    # BOLA Matrix: Org B Owner, Personal user, Viewer A, Verification Admin denied on Org A privileged routes
    for intruder in (h_owner_b, h_personal, h_ver_admin):
        assert client.get(f"/organizations/{orgs['a']}", headers=intruder).status_code == 403
        assert client.patch(f"/organizations/{orgs['a']}", headers=intruder, json={"display_name": "Pwned"}).status_code == 403
        assert client.get(f"/organizations/{orgs['a']}/settings", headers=intruder).status_code == 403
        assert client.put(f"/organizations/{orgs['a']}/settings", headers=intruder, json={"data_export_enabled": False}).status_code == 403
        assert client.post(f"/organizations/{orgs['a']}/export-summary", headers=intruder).status_code == 403
        assert client.get(f"/organizations/{orgs['a']}/members", headers=intruder).status_code == 403
        assert client.get(f"/organizations/{orgs['a']}/invitations", headers=intruder).status_code == 403
        assert client.post(f"/organizations/{orgs['a']}/invitations/{inv_a_id}/revoke", headers=intruder).status_code == 403
        assert client.get(f"/organizations/{orgs['a']}/audit-logs", headers=intruder).status_code == 403
        assert client.get(f"/tasks/{org_a_task_id}", headers=intruder).status_code == 403
        assert client.delete(f"/tasks/{org_a_task_id}", headers=intruder).status_code == 403

    # Intra-tenant RBAC boundaries: Viewer/Member cannot modify org settings, audit logs, invites, or roles
    for low_priv in (h_viewer_a, h_member_a):
        assert client.patch(f"/organizations/{orgs['a']}", headers=low_priv, json={"display_name": "Nope"}).status_code == 403
        assert client.get(f"/organizations/{orgs['a']}/audit-logs", headers=low_priv).status_code == 403
        assert client.post(f"/organizations/{orgs['a']}/export-summary", headers=low_priv).status_code == 403
        assert client.post(f"/organizations/{orgs['a']}/suspend", headers=low_priv, json={"reason": "No power here"}).status_code == 403

    # Cross-boundary Personal vs Org isolation: Org A header cannot read Personal task
    assert client.get(f"/tasks/{personal_task_id}", headers={**h_personal, "X-Organization-Id": orgs["a"]}).status_code == 403
    assert client.get(f"/tasks/{personal_task_id}", headers={**h_owner_a, "X-Organization-Id": orgs["a"]}).status_code == 403

    # Admin A CAN read audit logs & export summary, CANNOT suspend or archive
    assert client.get(f"/organizations/{orgs['a']}/audit-logs", headers=h_admin_a).status_code == 200
    assert client.post(f"/organizations/{orgs['a']}/suspend", headers=h_admin_a, json={"reason": "Blocked suspend"}).status_code == 403


def test_suspended_archived_and_private_file_isolation_matrix(monkeypatch) -> None:
    env = _build_multi_tenant_universe(monkeypatch)
    db = env["db"]
    orgs = env["orgs"]
    users = env["users"]

    _, h_owner_a = users["owner_a"]
    _, h_viewer_a = users["viewer_a"]
    _, h_owner_b = users["owner_b"]
    _, h_sup_admin = users["sup_admin"]

    upload_app = main_module.app
    upload_app.dependency_overrides[get_db] = lambda: db
    client = TestClient(upload_app)
    created_files: list[str] = []

    try:
        # Private upload in Org A vs suspended Org C & archived Org D
        assert (
            client.post(
                "/uploads/private",
                headers={**h_owner_a, "X-Organization-Id": orgs["c"]},
                files={"file": ("suspended.txt", b"blocked", "text/plain")},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/uploads/private",
                headers={**h_owner_a, "X-Organization-Id": orgs["d"]},
                files={"file": ("archived.txt", b"blocked", "text/plain")},
            ).status_code
            == 403
        )

        up_a = client.post(
            "/uploads/private",
            headers={**h_owner_a, "X-Organization-Id": orgs["a"]},
            files={"file": ("alpha-kyb.pdf", b"%PDF-1.4 alpha kyb", "application/pdf")},
        )
        assert up_a.status_code == 201
        fid_a = up_a.json()["file_id"]
        doc_a = db["files"].find_one({"file_id": fid_a})
        assert doc_a is not None
        created_files.append(os.path.join(main_module.PRIVATE_UPLOAD_DIR, doc_a["storage_name"]))

        # Cross-tenant & viewer file reads denied with 403
        assert client.get(f"/uploads/private/{fid_a}", headers=h_viewer_a).status_code == 403
        assert client.get(f"/uploads/private/{fid_a}", headers={**h_owner_b, "X-Organization-Id": orgs["b"]}).status_code == 403
        assert client.get(f"/uploads/private/{fid_a}", headers=h_owner_b).status_code == 403

        # Suspended Org C denies all operational mutations while allowing read-only inspection
        assert client.patch(f"/organizations/{orgs['c']}", headers=h_owner_a, json={"display_name": "Suspended Edit"}).status_code == 403
        assert client.put(f"/organizations/{orgs['c']}/settings", headers=h_owner_a, json={"default_locale": "ta"}).status_code == 403
        assert client.post(
            "/tasks/",
            headers={**h_owner_a, "X-Organization-Id": orgs["c"]},
            json={"title": "Suspended Task", "category": "Plumbing", "budget": 1000, "description": "Blocked"},
        ).status_code == 400
        assert client.get(f"/organizations/{orgs['c']}", headers=h_owner_a).status_code == 200

        # Platform support inspection on archived org works with reason, fails without reason
        assert client.get(f"/admin/organizations/{orgs['d']}", headers=h_sup_admin).status_code == 422
        assert (
            client.get(
                f"/admin/organizations/{orgs['d']}",
                headers={**h_sup_admin, "X-Support-Reason": "Security audit review for archived workspace"},
            ).status_code
            == 200
        )
    finally:
        upload_app.dependency_overrides.clear()
        for p in created_files:
            if os.path.exists(p):
                os.remove(p)


def test_concurrency_invite_acceptance_and_owner_safety_races(monkeypatch) -> None:
    env = _build_multi_tenant_universe(monkeypatch)
    db = env["db"]
    cfg = env["cfg"]
    orgs = env["orgs"]
    users = env["users"]
    owner_a, h_owner_a = users["owner_a"]
    admin_a, _ = users["admin_a"]

    port = _CaptureInvitePort()
    invite_svc = InvitationWorkflowService(
        org_repo=MongoOrganizationRepository(db),
        membership_repo=MongoMembershipRepository(db),
        invite_repo=MongoInvitationRepository(db),
        invite_pepper=cfg.organizations.invite_pepper or cfg.auth.otp_pepper,
        audit_repo=MongoOrgAuditRepository(db),
        delivery_port=port,
    )
    from app.modules.authorization.engine import PolicyPrincipal

    owner_principal = PolicyPrincipal.from_legacy_user(user_id=owner_a, role="BUSINESS")
    issued = invite_svc.issue_invitation(
        principal=owner_principal,
        organization_id=orgs["a"],
        invited_email="race-candidate@matrix.lk",
        role=MemberRole.MEMBER,
    )
    raw_token = issued.raw_token

    # Simultaneous invite accept race: strictly one succeeds
    def _attempt_accept(_idx: int):
        try:
            invite_svc.accept_invitation(
                actor_user_id="u_race_candidate",
                actor_email="race-candidate@matrix.lk",
                raw_token=raw_token,
            )
            return "accepted"
        except (ConflictError, DomainRuleError, DuplicateResourceError) as exc:
            return type(exc).__name__

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(_attempt_accept, (1, 2)))

    assert outcomes.count("accepted") == 1
    assert db["organization_members"].count_documents({"organization_id": orgs["a"], "user_id": "u_race_candidate"}) == 1

    # Last-owner safety under concurrent demotion attempts against Org B sole owner
    owner_b, _ = users["owner_b"]
    mem_repo = MongoMembershipRepository(db)
    owner_b_member = mem_repo.get_by_org_and_user(orgs["b"], owner_b)
    assert owner_b_member is not None
    mem_svc = MembershipManagementService(
        org_repo=MongoOrganizationRepository(db),
        membership_repo=mem_repo,
        audit_repo=MongoOrgAuditRepository(db),
    )
    owner_b_principal = PolicyPrincipal.from_legacy_user(user_id=owner_b, role="BUSINESS")

    def _attempt_demote(_idx: int):
        try:
            mem_svc.change_member_role(
                principal=owner_b_principal,
                organization_id=orgs["b"],
                member_id=owner_b_member.member_id,
                new_role=MemberRole.ADMIN,
            )
            return "demoted"
        except DomainRuleError:
            return "protected"

    with ThreadPoolExecutor(max_workers=2) as pool:
        demote_outcomes = list(pool.map(_attempt_demote, (1, 2)))

    assert demote_outcomes == ["protected", "protected"]
    assert db["organization_members"].count_documents({"organization_id": orgs["b"], "role": "owner", "status": "active"}) == 1
