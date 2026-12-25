"""
IWS.LK Backend — Application Entry Point

Creates the FastAPI application via the enterprise composition root (app/bootstrap/)
while preserving all module-level symbols expected by Uvicorn and tests.
"""

import os
import re
import sys

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException, Request
from fastapi.responses import FileResponse
from pymongo.database import Database

# ── Fail fast on bad configuration before importing anything else ─────────────
try:
    from app.config import settings
except ValueError as exc:
    print(f"\n[STARTUP ERROR] {exc}\n", file=sys.stderr)
    sys.exit(1)

from app.bootstrap.app_factory import create_app
from app.bootstrap.authz_providers import (
    authorize_with_facts,
    get_authorization_engine,
    get_authz_snapshot_cache,
    resolve_authz_db,
)
from app.database import db as default_db
from app.database import get_db
from app.database import tasks_collection as default_tasks_collection
from app.infrastructure.database.repositories import (
    MongoAuthzAuditRepository,
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
    MongoUserRepository,
)
from app.infrastructure.observability import AuthzAuditLogger, configure_logging
from app.modules.authorization import (
    Permission,
    PolicyContext,
    PolicyPrincipal,
    PrincipalAuthorizationResolver,
    RelationshipPredicate,
    ResourceFacts,
    ResourceType,
    RoleId,
    effective_roles_for_principal,
)
from app.shared.errors import AuthorizationError
from app.utils.auth import get_current_user

configure_logging(settings.logging.level, json_format=settings.logging.json_format)

db = default_db
tasks_collection = default_tasks_collection

app = create_app(settings)

# ── Authenticated File Serving (SEC-002) ──────────────────────────────────────
UPLOAD_DIR = settings.storage.upload_dir
PROFILE_PHOTO_DIR = os.path.join(UPLOAD_DIR, "profile-photos")
PRIVATE_UPLOAD_DIR = os.path.join(UPLOAD_DIR, "private")
os.makedirs(PROFILE_PHOTO_DIR, exist_ok=True)
os.makedirs(PRIVATE_UPLOAD_DIR, exist_ok=True)

_SAFE_PHOTO_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}\.(webp|jpg|jpeg|png)$")
_SAFE_FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _resolve_confined_file(base_dir: str, filename: str) -> str:
    """Resolve a filename safely inside base_dir, rejecting traversal and symlinks."""
    safe_name = os.path.basename(filename)
    if safe_name != filename or ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    candidate = os.path.join(base_dir, safe_name)
    if os.path.islink(candidate):
        raise HTTPException(status_code=403, detail="Symbolic links are not permitted")
    file_path = os.path.realpath(candidate)
    real_base = os.path.realpath(base_dir)
    if not file_path.startswith(real_base + os.sep):
        raise HTTPException(status_code=400, detail="Invalid file path")
    if not os.path.isfile(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    return file_path


def _upload_authz_db(dep_db: Database = Depends(get_db)) -> Database:
    if db is not default_db:
        return db
    return resolve_authz_db(dep_db)


def _upload_policy_principal(
    request: Request,
    current_user: dict = Depends(get_current_user),
    auth_db: Database = Depends(_upload_authz_db),
) -> PolicyPrincipal:
    user_id = str(current_user.get("_id") or "").strip()
    resolver = PrincipalAuthorizationResolver(
        grant_repo=MongoRoleGrantRepository(auth_db),
        version_repo=MongoPolicyVersionRepository(auth_db),
        user_repo=MongoUserRepository(auth_db),
        cache=get_authz_snapshot_cache(request),
    )
    return resolver.resolve_principal(
        user_id,
        user_doc=current_user,
        recent_auth_verified=bool(current_user.get("_recent_auth_verified", False)),
    )


@app.get("/uploads/profile-photos/{filename}", tags=["Files"])
def get_profile_photo(
    filename: str,
    request: Request,
    principal: PolicyPrincipal = Depends(_upload_policy_principal),
    auth_db: Database = Depends(_upload_authz_db),
):
    """Serve profile photos only to authenticated users with strict path/symlink protection."""
    authorize_with_facts(
        engine=get_authorization_engine(),
        audit_logger=AuthzAuditLogger(MongoAuthzAuditRepository(auth_db)),
        principal=principal,
        permission=Permission.FILE_READ,
        relationship=RelationshipPredicate.ANY,
        resource_type=ResourceType.FILE,
        request=request,
    )
    if not _SAFE_PHOTO_NAME_RE.match(filename):
        raise HTTPException(status_code=400, detail="Invalid file identifier")
    file_path = _resolve_confined_file(PROFILE_PHOTO_DIR, filename)
    return FileResponse(
        file_path,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600",
            "Content-Disposition": "inline",
        },
    )


@app.get("/uploads/private/{file_id}", tags=["Files"])
def get_private_file(
    file_id: str,
    request: Request,
    principal: PolicyPrincipal = Depends(_upload_policy_principal),
    auth_db: Database = Depends(_upload_authz_db),
):
    """Serve private files with resource-level authorization (owner, admin, or task participant)."""
    engine = get_authorization_engine()
    audit_logger = AuthzAuditLogger(MongoAuthzAuditRepository(auth_db))
    cap_decision = engine.evaluate(principal, PolicyContext(permission=Permission.FILE_READ))
    if not cap_decision.allowed:
        audit_logger.log_decision(
            cap_decision,
            resource_type=ResourceType.FILE,
            resource_id=file_id,
            metadata={"method": request.method, "path": str(request.url.path)},
        )
        raise AuthorizationError(cap_decision.detail)

    if not _SAFE_FILE_ID_RE.match(file_id):
        raise HTTPException(status_code=400, detail="Invalid file identifier")

    record = auth_db["files"].find_one({"file_id": file_id})
    if not record:
        raise HTTPException(status_code=404, detail="File not found")

    active_tasks = (
        tasks_collection
        if tasks_collection is not default_tasks_collection
        else auth_db["tasks"]
    )
    task = None
    task_id = record.get("task_id")
    if task_id:
        try:
            task = active_tasks.find_one({"_id": ObjectId(task_id)})
        except InvalidId:
            task = None

    participant_ids = {
        str(uid)
        for uid in (
            record.get("owner_id"),
            (task or {}).get("client_id"),
            (task or {}).get("assigned_worker_id"),
            *(record.get("participant_ids") or ()),
        )
        if uid
    }
    effective_roles = frozenset(effective_roles_for_principal(principal))
    is_privileged_admin = bool(
        effective_roles & {RoleId.ADMIN, RoleId.SUPER_ADMIN}
    ) or (
        record.get("file_category") == "verification"
        and RoleId.VERIFICATION_ADMIN in effective_roles
    )

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.FILE_READ,
        relationship=(
            RelationshipPredicate.ANY
            if is_privileged_admin
            else RelationshipPredicate.FILE_PARTICIPANT
        ),
        facts=ResourceFacts(
            resource_type=ResourceType.FILE,
            resource_id=file_id,
            owner_id=record.get("owner_id"),
            assigned_worker_id=(task or {}).get("assigned_worker_id"),
            participant_ids=frozenset(participant_ids),
        ),
        request=request,
    )

    storage_name = record.get("storage_name", "")
    file_path = _resolve_confined_file(PRIVATE_UPLOAD_DIR, storage_name)
    return FileResponse(
        file_path,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
            "Content-Disposition": f'attachment; filename="{os.path.basename(record.get("original_name", storage_name))}"',
        },
    )
