"""MongoDB persistence adapter for InvitationRepository with sparse pending uniqueness and atomic transitions."""

from __future__ import annotations

from typing import Any, Mapping

from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.infrastructure.database.repositories.org_codecs import (
    domain_utc,
    domain_utc_opt,
    mongo_utc,
    mongo_utc_opt,
)
from app.modules.organizations.invitations import (
    InvitationStatus,
    OrganizationInviteEntity,
)
from app.modules.organizations.membership import MemberRole
from app.modules.organizations.repositories import InvitationRepository
from app.shared.errors import ConflictError, DuplicateResourceError
from app.shared.pagination import PageRequest, PageResult


def _invite_to_doc(invite: OrganizationInviteEntity) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "invite_id": invite.invite_id,
        "organization_id": invite.organization_id,
        "invited_email": invite.invited_email,
        "role": invite.role.value,
        "token_hash": invite.token_hash,
        "status": invite.status.value,
        "invited_by_user_id": invite.invited_by_user_id,
        "created_at": mongo_utc(invite.created_at),
        "expires_at": mongo_utc(invite.expires_at),
        "updated_at": mongo_utc(invite.updated_at),
        "last_sent_at": mongo_utc(invite.last_sent_at),
        "resend_count": invite.resend_count,
        "max_resends": invite.max_resends,
        "accepted_at": mongo_utc_opt(invite.accepted_at),
        "accepted_by_user_id": invite.accepted_by_user_id,
        "rejected_at": mongo_utc_opt(invite.rejected_at),
        "revoked_at": mongo_utc_opt(invite.revoked_at),
        "revoked_by_user_id": invite.revoked_by_user_id,
        "version": invite.version,
    }
    if invite.status == InvitationStatus.PENDING:
        doc["active_pending_key"] = f"{invite.organization_id}|{invite.invited_email}"
    return doc


def _invite_from_doc(doc: Mapping[str, Any]) -> OrganizationInviteEntity:
    created_at = domain_utc(doc.get("created_at"))
    updated_at = domain_utc(doc.get("updated_at"), fallback=created_at)
    last_sent_at = domain_utc(doc.get("last_sent_at"), fallback=created_at)
    return OrganizationInviteEntity(
        invite_id=str(doc["invite_id"]),
        organization_id=str(doc["organization_id"]),
        invited_email=str(doc["invited_email"]),
        role=MemberRole(str(doc["role"])),
        token_hash=str(doc["token_hash"]),
        status=InvitationStatus(str(doc["status"])),
        invited_by_user_id=str(doc["invited_by_user_id"]),
        created_at=created_at,
        expires_at=domain_utc(doc.get("expires_at")),
        updated_at=updated_at,
        last_sent_at=last_sent_at,
        resend_count=int(doc.get("resend_count") or 0),
        max_resends=int(doc.get("max_resends") or 5),
        accepted_at=domain_utc_opt(doc.get("accepted_at")),
        accepted_by_user_id=doc.get("accepted_by_user_id"),
        rejected_at=domain_utc_opt(doc.get("rejected_at")),
        revoked_at=domain_utc_opt(doc.get("revoked_at")),
        revoked_by_user_id=doc.get("revoked_by_user_id"),
        version=int(doc.get("version") or 1),
    )


class MongoInvitationRepository(InvitationRepository):
    """MongoDB adapter persisting hashed organization invitations with CAS transitions."""

    def __init__(self, db: Database[Any]) -> None:
        self._col = db["organization_invitations"]

    def create(self, invite: OrganizationInviteEntity) -> OrganizationInviteEntity:
        try:
            self._col.insert_one(_invite_to_doc(invite))
        except DuplicateKeyError as exc:
            raise DuplicateResourceError(
                "An active pending invitation already exists for this organization and email",
                code="duplicate_pending_invite",
            ) from exc
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc
        return invite

    def get_invite_by_id(self, organization_id: str, invite_id: str) -> OrganizationInviteEntity | None:
        org = (organization_id or "").strip()
        inv = (invite_id or "").strip()
        if not org or not inv:
            return None
        doc = self._col.find_one({"organization_id": org, "invite_id": inv})
        return _invite_from_doc(doc) if doc else None

    def get_by_token_hash(self, token_hash: str) -> OrganizationInviteEntity | None:
        cleaned = (token_hash or "").strip()
        if not cleaned:
            return None
        doc = self._col.find_one({"token_hash": cleaned})
        return _invite_from_doc(doc) if doc else None

    def list_pending_for_org(
        self,
        organization_id: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[OrganizationInviteEntity]:
        req = PageRequest(page=page, page_size=page_size, max_page_size=100)
        flt = {"organization_id": organization_id.strip(), "status": InvitationStatus.PENDING.value}
        total = self._col.count_documents(flt)
        cursor = (
            self._col.find(flt)
            .sort("created_at", DESCENDING)
            .skip(req.offset)
            .limit(req.page_size)
        )
        items = tuple(_invite_from_doc(doc) for doc in cursor)
        return PageResult(items=items, total=total, page=req.page, page_size=req.page_size)

    def list_pending_for_email(
        self,
        normalized_email: str,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> PageResult[OrganizationInviteEntity]:
        req = PageRequest(page=page, page_size=page_size, max_page_size=100)
        flt = {"invited_email": normalized_email.strip().lower(), "status": InvitationStatus.PENDING.value}
        total = self._col.count_documents(flt)
        cursor = (
            self._col.find(flt)
            .sort("created_at", DESCENDING)
            .skip(req.offset)
            .limit(req.page_size)
        )
        items = tuple(_invite_from_doc(doc) for doc in cursor)
        return PageResult(items=items, total=total, page=req.page, page_size=req.page_size)

    def count_pending_for_org(self, organization_id: str) -> int:
        return self._col.count_documents(
            {"organization_id": organization_id.strip(), "status": InvitationStatus.PENDING.value}
        )

    def save_transition(
        self,
        invite: OrganizationInviteEntity,
        *,
        expected_version: int,
        expected_status: InvitationStatus | None = None,
    ) -> OrganizationInviteEntity:
        flt: dict[str, Any] = {
            "organization_id": invite.organization_id,
            "invite_id": invite.invite_id,
            "version": expected_version,
        }
        if expected_status is not None:
            flt["status"] = expected_status.value

        doc = _invite_to_doc(invite)
        update_ops: dict[str, Any] = {"$set": doc}
        if invite.status != InvitationStatus.PENDING:
            update_ops["$unset"] = {"active_pending_key": ""}

        try:
            updated = self._col.find_one_and_update(
                flt,
                update_ops,
                return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError as exc:
            raise DuplicateResourceError(
                "Invitation transition conflicts with another active invitation",
                code="duplicate_pending_invite",
            ) from exc
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

        if updated is None:
            raise ConflictError(
                f"Concurrent invitation transition detected for '{invite.invite_id}'",
                code="invite_state_conflict",
            )
        return _invite_from_doc(updated)
