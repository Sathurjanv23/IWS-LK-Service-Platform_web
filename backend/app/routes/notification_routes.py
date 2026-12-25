"""
Notification routes: list, mark read, mark all read, unread count.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.bootstrap.authz_providers import (
    authorize_with_facts,
    get_authz_audit_logger,
    get_authorization_engine,
    get_policy_principal,
    require_permission,
)
from app.database import notifications_collection
from app.infrastructure.observability.authz_audit_logger import AuthzAuditLogger
from app.modules.authorization import (
    Permission,
    PolicyDecision,
    PolicyPrincipal,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
)
from app.modules.authorization.engine import AuthorizationPolicyEngine
from app.utils.auth import get_current_user
from app.utils.helpers import parse_object_id

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/")
def get_notifications(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.NOTIFICATION_READ,
            resource_type=ResourceType.NOTIFICATION,
        )
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(30, ge=1, le=100),
    unread_only: bool = Query(False),
):
    user_id = str(current_user["_id"])
    query: dict = {"user_id": user_id}
    if unread_only:
        query["read"] = False

    skip = (page - 1) * limit
    total = notifications_collection.count_documents(query)
    unread_count = notifications_collection.count_documents({"user_id": user_id, "read": False})

    items = [
        {
            "id": str(n["_id"]),
            "message": n.get("message", ""),
            "type": n.get("type", "GENERAL"),
            "read": n.get("read", False),
            "createdAt": str(n.get("created_at", "")),
        }
        for n in notifications_collection.find(query).sort("created_at", -1).skip(skip).limit(limit)
    ]

    return {
        "notifications": items,
        "total": total,
        "unread_count": unread_count,
        "page": page,
        "limit": limit,
    }


@router.put("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(get_policy_principal),
    engine: AuthorizationPolicyEngine = Depends(get_authorization_engine),
    audit_logger: AuthzAuditLogger = Depends(get_authz_audit_logger),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.NOTIFICATION_UPDATE,
            resource_type=ResourceType.NOTIFICATION,
        )
    ),
):
    notif = notifications_collection.find_one({"_id": parse_object_id(notification_id)})
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.NOTIFICATION_UPDATE,
        relationship=RelationshipPredicate.SELF,
        facts=ResourceFacts(
            resource_type=ResourceType.NOTIFICATION,
            resource_id=notification_id,
            owner_id=notif.get("user_id"),
            target_user_id=notif.get("user_id"),
        ),
        request=request,
    )

    notifications_collection.update_one({"_id": notif["_id"]}, {"$set": {"read": True}})
    return {"message": "Notification marked as read"}


@router.put("/read-all")
def mark_all_read(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.NOTIFICATION_UPDATE,
            resource_type=ResourceType.NOTIFICATION,
        )
    ),
):
    user_id = str(current_user["_id"])
    result = notifications_collection.update_many(
        {"user_id": user_id, "read": False},
        {"$set": {"read": True}},
    )
    return {"message": f"{result.modified_count} notification(s) marked as read"}


@router.get("/unread-count")
def get_unread_count(
    current_user: dict = Depends(get_current_user),
    _decision: PolicyDecision = Depends(
        require_permission(
            Permission.NOTIFICATION_READ,
            resource_type=ResourceType.NOTIFICATION,
        )
    ),
):
    user_id = str(current_user["_id"])
    count = notifications_collection.count_documents({"user_id": user_id, "read": False})
    return {"unread_count": count}
