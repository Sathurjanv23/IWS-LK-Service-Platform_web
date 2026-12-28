"""Deterministic E2E MongoDB seed and verification helper against isolated test DB."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from datetime import datetime, timedelta, timezone

import pyotp
from bson import ObjectId

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]


def _ensure_backend_path() -> None:
    backend_dir = str(REPO_ROOT / "backend")
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)


def cmd_seed_user(args: argparse.Namespace) -> None:
    _ensure_backend_path()
    from app.config import settings
    from app.database import db_manager
    from app.infrastructure.database.repositories.mfa_repository import MongoMfaRepository
    from app.infrastructure.security.totp_service import TotpService
    from app.modules.identity.domain import HashScheme
    from app.modules.identity.recovery_codes import generate_recovery_code_set
    from app.utils.auth import hash_password

    db = db_manager.get_database()
    try:
        email = args.email.strip().lower()
        db["users"].delete_many({"$or": [{"email": email}, {"normalized_email": email}]})

        uid = ObjectId()
        uid_str = str(uid)
        now = datetime.now(timezone.utc)
        doc = {
            "_id": uid,
            "first_name": "E2E",
            "last_name": "Tester",
            "email": email,
            "normalized_email": email,
            "phone": "0771234567",
            "district": "Colombo",
            "town": "Colombo",
            "role": args.role.upper(),
            "status": "Active",
            "email_verified": True,
            "password": hash_password(args.password),
            "password_scheme": HashScheme.ARGON2ID.value,
            "mfa_enabled": False,
            "created_at": now,
            "updated_at": now,
        }
        if args.admin_role:
            doc["admin_role"] = args.admin_role.strip().upper()
        db["users"].insert_one(doc)

        totp_secret = ""
        if args.mfa:
            enc, bundle = TotpService(settings.MFA_ENCRYPTION_KEY).generate_provisioning(
                user_id=uid_str,
                email=email,
            )
            recovery = generate_recovery_code_set(user_id=uid_str, pepper=settings.OTP_PEPPER, count=4)
            MongoMfaRepository(db).activate_totp(
                uid_str,
                encrypted_envelope=enc,
                first_used_slot=1,
                recovery_hashes=list(recovery.digests),
                now=now,
            )
            totp_secret = bundle.manual_entry

        print(json.dumps({"user_id": uid_str, "email": email, "totp_secret": totp_secret}))
    finally:
        db_manager.close()


def cmd_set_verify_otp(args: argparse.Namespace) -> None:
    _ensure_backend_path()
    from app.database import db_manager
    from app.services.otp_auth_service import hash_otp

    db = db_manager.get_database()
    try:
        email = args.email.strip().lower()
        res = db["users"].update_one(
            {"$or": [{"normalized_email": email}, {"email": email}]},
            {
                "$set": {
                    "otp_hash": hash_otp(email, args.otp),
                    "otp_expires_at": datetime.now(timezone.utc) + timedelta(minutes=10),
                    "otp_attempts": 0,
                    "otp_locked_until": None,
                }
            },
        )
        print(json.dumps({"matched": res.matched_count}))
    finally:
        db_manager.close()


def cmd_totp_code(args: argparse.Namespace) -> None:
    print(json.dumps({"code": pyotp.TOTP(args.secret.strip()).now()}))


def cmd_issue_reset(args: argparse.Namespace) -> None:
    _ensure_backend_path()
    from app.config import settings
    from app.database import db_manager
    from app.infrastructure.database.repositories.token_repository import MongoAuthTokenRepository
    from app.modules.identity.token_domain import AuthTokenPurpose
    from app.modules.identity.token_service import AuthTokenService

    db = db_manager.get_database()
    try:
        email = args.email.strip().lower()
        user = db["users"].find_one({"$or": [{"normalized_email": email}, {"email": email}]})
        if not user:
            raise SystemExit(f"User not found: {email}")
        issued = AuthTokenService(MongoAuthTokenRepository(db), pepper=settings.OTP_PEPPER).issue_secret_token(
            purpose=AuthTokenPurpose.CREDENTIAL_RECOVERY,
            destination=email,
            user_id=str(user["_id"]),
            ttl_minutes=15,
        )
        print(json.dumps({"token": issued.plaintext_value}))
    finally:
        db_manager.close()


def cmd_issue_org_invite(args: argparse.Namespace) -> None:
    _ensure_backend_path()
    from app.config import settings
    from app.database import db_manager
    from app.infrastructure.database.repositories import (
        MongoPolicyVersionRepository,
        MongoRoleGrantRepository,
        MongoUserRepository,
    )
    from app.infrastructure.database.repositories.org_audit_repository import (
        MongoOrgAuditRepository,
    )
    from app.infrastructure.database.repositories.org_invitation_repository import (
        MongoInvitationRepository,
    )
    from app.infrastructure.database.repositories.org_membership_repository import (
        MongoMembershipRepository,
    )
    from app.infrastructure.database.repositories.org_repository import (
        MongoOrganizationRepository,
    )
    from app.modules.authorization import PrincipalAuthorizationResolver
    from app.modules.organizations.invitation_service import InvitationWorkflowService

    db = db_manager.get_database()
    try:
        actor_email = args.actor_email.strip().lower()
        actor = db["users"].find_one({"$or": [{"normalized_email": actor_email}, {"email": actor_email}]})
        if not actor:
            raise SystemExit(f"Actor user not found: {actor_email}")

        org_query = {"organization_id": args.org_id.strip()} if args.org_id else {"slug": args.slug.strip().lower()}
        org_doc = db["organizations"].find_one(org_query)
        if not org_doc:
            raise SystemExit(f"Organization not found for query: {org_query}")

        resolver = PrincipalAuthorizationResolver(
            grant_repo=MongoRoleGrantRepository(db),
            version_repo=MongoPolicyVersionRepository(db),
            user_repo=MongoUserRepository(db),
        )
        principal = resolver.resolve_principal(str(actor["_id"]), user_doc=actor)
        service = InvitationWorkflowService(
            org_repo=MongoOrganizationRepository(db),
            membership_repo=MongoMembershipRepository(db),
            invite_repo=MongoInvitationRepository(db),
            invite_pepper=settings.organizations.invite_pepper,
            audit_repo=MongoOrgAuditRepository(db),
        )
        issued = service.issue_invitation(
            principal=principal,
            organization_id=str(org_doc["organization_id"]),
            invited_email=args.invited_email,
            role=args.role,
        )
        print(
            json.dumps(
                {
                    "organization_id": issued.invitation.organization_id,
                    "invite_id": issued.invitation.invite_id,
                    "token": issued.raw_token,
                }
            )
        )
    finally:
        db_manager.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_seed = sub.add_parser("seed-user")
    p_seed.add_argument("--email", required=True)
    p_seed.add_argument("--password", required=True)
    p_seed.add_argument("--role", default="CLIENT")
    p_seed.add_argument("--admin-role", default=None)
    p_seed.add_argument("--mfa", action="store_true")
    p_seed.set_defaults(func=cmd_seed_user)

    p_otp = sub.add_parser("set-verify-otp")
    p_otp.add_argument("--email", required=True)
    p_otp.add_argument("--otp", required=True)
    p_otp.set_defaults(func=cmd_set_verify_otp)

    p_totp = sub.add_parser("totp-code")
    p_totp.add_argument("--secret", required=True)
    p_totp.set_defaults(func=cmd_totp_code)

    p_reset = sub.add_parser("issue-reset")
    p_reset.add_argument("--email", required=True)
    p_reset.set_defaults(func=cmd_issue_reset)

    p_org_inv = sub.add_parser("issue-org-invite")
    p_org_inv.add_argument("--org-id", default="")
    p_org_inv.add_argument("--slug", default="")
    p_org_inv.add_argument("--actor-email", required=True)
    p_org_inv.add_argument("--invited-email", required=True)
    p_org_inv.add_argument("--role", default="member")
    p_org_inv.set_defaults(func=cmd_issue_org_invite)

    ns = parser.parse_args()
    ns.func(ns)


if __name__ == "__main__":
    main()
