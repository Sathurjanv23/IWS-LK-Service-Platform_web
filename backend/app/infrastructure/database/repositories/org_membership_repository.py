"""MongoDB persistence adapter for MembershipRepository with atomic last-owner concurrency protection."""

from __future__ import annotations

import threading
from typing import Any

from pymongo import ASCENDING, ReturnDocument
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.infrastructure.database.mongo import translate_mongo_error
from app.infrastructure.database.repositories.org_codecs import (
    member_from_doc,
    member_to_doc,
    org_from_doc,
    org_to_doc,
)
from app.modules.organizations.domain import OrganizationEntity
from app.modules.organizations.membership import MemberRole, MemberStatus, OrganizationMemberEntity
from app.modules.organizations.repositories import MembershipRepository, OrganizationMembershipQuery
from app.shared.errors import ConflictError, DomainRuleError, DuplicateResourceError
from app.shared.pagination import PageResult

_ORG_LOCKS_GUARD = threading.Lock()
_ORG_LOCKS: dict[str, threading.Lock] = {}


def _get_org_lock(organization_id: str) -> threading.Lock:
    with _ORG_LOCKS_GUARD:
        lock = _ORG_LOCKS.get(organization_id)
        if lock is None:
            lock = threading.Lock()
            _ORG_LOCKS[organization_id] = lock
        return lock


class MongoMembershipRepository(MembershipRepository):
    """MongoDB adapter managing tenant memberships, role bindings, and owner locks."""

    def __init__(self, db: Database[Any]) -> None:
        self._db = db
        self._members = db["organization_members"]
        self._orgs = db["organizations"]

    def get_member_by_id(self, organization_id: str, member_id: str) -> OrganizationMemberEntity | None:
        org = (organization_id or "").strip()
        mem = (member_id or "").strip()
        if not org or not mem:
            return None
        doc = self._members.find_one({"organization_id": org, "member_id": mem})
        return member_from_doc(doc) if doc else None

    def get_by_org_and_user(self, organization_id: str, user_id: str) -> OrganizationMemberEntity | None:
        org = (organization_id or "").strip()
        usr = (user_id or "").strip()
        if not org or not usr:
            return None
        doc = self._members.find_one({"organization_id": org, "user_id": usr})
        return member_from_doc(doc) if doc else None

    def list_by_org(self, query: OrganizationMembershipQuery) -> PageResult[OrganizationMemberEntity]:
        flt: dict[str, Any] = {"organization_id": query.organization_id}
        if query.status is not None:
            flt["status"] = query.status.value
        else:
            flt["status"] = {"$ne": MemberStatus.REMOVED.value}
        if query.role is not None:
            flt["role"] = query.role.value

        total = self._members.count_documents(flt)
        cursor = (
            self._members.find(flt)
            .sort("joined_at", ASCENDING)
            .skip(query.offset)
            .limit(query.page_size)
        )
        items = tuple(member_from_doc(doc) for doc in cursor)
        return PageResult(items=items, total=total, page=query.page, page_size=query.page_size)

    def list_all_for_org(
        self,
        organization_id: str,
        *,
        include_removed: bool = False,
    ) -> tuple[OrganizationMemberEntity, ...]:
        flt: dict[str, Any] = {"organization_id": organization_id.strip()}
        if not include_removed:
            flt["status"] = {"$ne": MemberStatus.REMOVED.value}
        cursor = self._members.find(flt).sort("joined_at", ASCENDING)
        return tuple(member_from_doc(doc) for doc in cursor)

    def list_memberships_for_user(
        self,
        user_id: str,
        *,
        active_only: bool = True,
    ) -> tuple[OrganizationMemberEntity, ...]:
        flt: dict[str, Any] = {"user_id": user_id.strip()}
        if active_only:
            flt["status"] = MemberStatus.ACTIVE.value
        cursor = self._members.find(flt).sort("joined_at", ASCENDING)
        return tuple(member_from_doc(doc) for doc in cursor)

    def count_active_members(self, organization_id: str) -> int:
        return self._members.count_documents(
            {"organization_id": organization_id.strip(), "status": MemberStatus.ACTIVE.value}
        )

    def count_active_owners(self, organization_id: str) -> int:
        return self._members.count_documents(
            {
                "organization_id": organization_id.strip(),
                "role": MemberRole.OWNER.value,
                "status": MemberStatus.ACTIVE.value,
            }
        )

    def add_member(self, member: OrganizationMemberEntity) -> OrganizationMemberEntity:
        doc = member_to_doc(member)
        try:
            # Re-activate cleanly if the user previously had a REMOVED row in this tenant
            rejoined = self._members.find_one_and_update(
                {
                    "organization_id": member.organization_id,
                    "user_id": member.user_id,
                    "status": MemberStatus.REMOVED.value,
                },
                {"$set": {k: v for k, v in doc.items() if k != "member_id"}},
                return_document=ReturnDocument.AFTER,
            )
            if rejoined is not None:
                return member_from_doc(rejoined)

            self._members.insert_one(doc)
            return member
        except DuplicateKeyError as exc:
            raise DuplicateResourceError(
                "User is already registered inside this organization",
                code="already_org_member",
            ) from exc
        except PyMongoError as exc:
            raise translate_mongo_error(exc) from exc

    def _apply_member_update(
        self,
        member: OrganizationMemberEntity,
        *,
        expected_version: int,
    ) -> dict[str, Any] | None:
        doc = member_to_doc(member)
        update_ops: dict[str, Any] = {"$set": doc}
        if member.status == MemberStatus.REMOVED:
            update_ops["$unset"] = {"active_member_key": ""}
        return self._members.find_one_and_update(
            {
                "organization_id": member.organization_id,
                "member_id": member.member_id,
                "version": expected_version,
            },
            update_ops,
            return_document=ReturnDocument.AFTER,
        )

    def update_member_with_last_owner_guard(
        self,
        member: OrganizationMemberEntity,
        *,
        expected_version: int,
        require_other_owner_if_leaving_owner: bool,
    ) -> OrganizationMemberEntity:
        lock = _get_org_lock(member.organization_id)
        with lock:
            prior_doc = self._members.find_one(
                {"organization_id": member.organization_id, "member_id": member.member_id}
            )
            if prior_doc is None or int(prior_doc.get("version") or 1) != expected_version:
                raise ConflictError(
                    f"Concurrent membership update detected for member '{member.member_id}'",
                    code="member_version_conflict",
                )

            if require_other_owner_if_leaving_owner:
                other_owners = self._members.count_documents(
                    {
                        "organization_id": member.organization_id,
                        "role": MemberRole.OWNER.value,
                        "status": MemberStatus.ACTIVE.value,
                        "member_id": {"$ne": member.member_id},
                    }
                )
                if other_owners < 1:
                    raise DomainRuleError(
                        "Organization must retain at least one active owner",
                        code="last_owner_protected",
                    )

            try:
                updated_doc = self._apply_member_update(member, expected_version=expected_version)
            except PyMongoError as exc:
                raise translate_mongo_error(exc) from exc
            if updated_doc is None:
                raise ConflictError(
                    f"Concurrent membership update detected for member '{member.member_id}'",
                    code="member_version_conflict",
                )

            if require_other_owner_if_leaving_owner and self.count_active_owners(member.organization_id) < 1:
                self._members.replace_one({"member_id": member.member_id}, prior_doc)
                raise DomainRuleError(
                    "Organization must retain at least one active owner",
                    code="last_owner_protected",
                )
            return member_from_doc(updated_doc)

    def transfer_ownership_atomic(
        self,
        *,
        organization: OrganizationEntity,
        expected_org_version: int,
        prev_owner: OrganizationMemberEntity,
        expected_prev_version: int,
        new_owner: OrganizationMemberEntity,
        expected_new_version: int,
    ) -> tuple[OrganizationEntity, OrganizationMemberEntity, OrganizationMemberEntity]:
        lock = _get_org_lock(organization.organization_id)
        with lock:
            org_prior = self._orgs.find_one({"organization_id": organization.organization_id})
            prev_prior = self._members.find_one({"organization_id": organization.organization_id, "member_id": prev_owner.member_id})
            new_prior = self._members.find_one({"organization_id": organization.organization_id, "member_id": new_owner.member_id})
            if (
                org_prior is None
                or prev_prior is None
                or new_prior is None
                or int(org_prior.get("version") or 1) != expected_org_version
                or int(prev_prior.get("version") or 1) != expected_prev_version
                or int(new_prior.get("version") or 1) != expected_new_version
            ):
                raise ConflictError("Concurrent change interrupted ownership transfer", code="ownership_transfer_conflict")

            updated_org = self._orgs.find_one_and_update(
                {"organization_id": organization.organization_id, "version": expected_org_version},
                {"$set": org_to_doc(organization)},
                return_document=ReturnDocument.AFTER,
            )
            if updated_org is None:
                raise ConflictError("Concurrent organization update interrupted transfer", code="ownership_transfer_conflict")

            updated_new = self._apply_member_update(new_owner, expected_version=expected_new_version)
            if updated_new is None:
                self._orgs.replace_one({"organization_id": organization.organization_id}, org_prior)
                raise ConflictError("Concurrent target member update interrupted transfer", code="ownership_transfer_conflict")

            updated_prev = self._apply_member_update(prev_owner, expected_version=expected_prev_version)
            if updated_prev is None:
                self._orgs.replace_one({"organization_id": organization.organization_id}, org_prior)
                self._members.replace_one({"member_id": new_owner.member_id}, new_prior)
                raise ConflictError("Concurrent source owner update interrupted transfer", code="ownership_transfer_conflict")

            return org_from_doc(updated_org), member_from_doc(updated_prev), member_from_doc(updated_new)
