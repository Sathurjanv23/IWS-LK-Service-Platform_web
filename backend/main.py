"""
IWS.LK Backend — Application Entry Point

Creates the FastAPI application via the enterprise composition root (app/bootstrap/)
while preserving all module-level symbols expected by Uvicorn and tests.
"""

import os
import re
import sys
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, File, Form, Header, HTTPException, Query, Request, UploadFile, status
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
from app.bootstrap.org_providers import (
    authorize_scoped_record_access,
    authorize_tenant_resource_creation,
    resolve_optional_tenant_context_for_db,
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
from app.modules.organizations.scoping import apply_scoped_resource_filter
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
_MAX_PRIVATE_FILE_BYTES = 5 * 1024 * 1024
_ALLOWED_PRIVATE_MIME_TYPES: dict[str, frozenset[str]] = {
    ".pdf": frozenset({"application/pdf"}),
    ".png": frozenset({"image/png"}),
    ".jpg": frozenset({"image/jpeg", "image/jpg"}),
    ".jpeg": frozenset({"image/jpeg", "image/jpg"}),
    ".webp": frozenset({"image/webp"}),
    ".txt": frozenset({"text/plain"}),
    ".csv": frozenset({"text/csv", "text/plain", "application/csv"}),
}
_VALID_PRIVATE_FILE_CATEGORIES = frozenset({"attachment", "verification", "contract", "invoice"})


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


@app.post("/uploads/private", tags=["Files"], status_code=status.HTTP_201_CREATED)
async def upload_private_file(
    request: Request,
    file: UploadFile = File(...),
    task_id: str | None = Form(default=None),
    file_category: str = Form(default="attachment"),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(_upload_policy_principal),
    auth_db: Database = Depends(_upload_authz_db),
):
    """Upload a private attachment with MIME/size validation and strict tenant scoping."""
    engine = get_authorization_engine()
    audit_logger = AuthzAuditLogger(MongoAuthzAuditRepository(auth_db))
    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.FILE_UPLOAD,
        relationship=RelationshipPredicate.ANY,
        resource_type=ResourceType.FILE,
        request=request,
    )

    user_id = str(current_user.get("_id") or "").strip()
    tenant_ctx = resolve_optional_tenant_context_for_db(
        auth_db=auth_db,
        request=request,
        user_id=user_id,
        x_organization_id=x_organization_id,
    )
    organization_id, _vis = authorize_tenant_resource_creation(
        auth_db=auth_db,
        principal=principal,
        tenant_ctx=tenant_ctx,
        permission=Permission.FILE_UPLOAD,
    )

    cleaned_category = (file_category or "attachment").strip().lower()
    if cleaned_category not in _VALID_PRIVATE_FILE_CATEGORIES:
        raise HTTPException(status_code=400, detail="Unsupported private file category")

    cleaned_task_id = (task_id or "").strip() or None
    if cleaned_task_id:
        active_tasks = tasks_collection if tasks_collection is not default_tasks_collection else auth_db["tasks"]
        try:
            task_oid = ObjectId(cleaned_task_id)
        except InvalidId as exc:
            raise HTTPException(status_code=400, detail="Invalid task_id format") from exc
        task_doc = active_tasks.find_one({"_id": task_oid})
        if not task_doc:
            raise HTTPException(status_code=404, detail="Referenced task not found")
        authorize_scoped_record_access(
            auth_db=auth_db,
            principal=principal,
            tenant_ctx=tenant_ctx,
            record_org_id=task_doc.get("organization_id"),
            tenant_permission=Permission.FILE_UPLOAD,
            allow_non_active_org=False,
        )
        if task_doc.get("organization_id") != organization_id:
            raise AuthorizationError("Cannot link private file across tenant boundaries", code="cross_tenant_denied")

    original_name = os.path.basename((file.filename or "upload.bin").strip()) or "upload.bin"
    ext = os.path.splitext(original_name)[1].lower()
    allowed_mimes = _ALLOWED_PRIVATE_MIME_TYPES.get(ext)
    content_type = (file.content_type or "").split(";", 1)[0].strip().lower()
    if not allowed_mimes or content_type not in allowed_mimes:
        raise HTTPException(
            status_code=415,
            detail="Unsupported private file type. Allowed formats: pdf, png, jpg, jpeg, webp, txt, csv.",
        )

    payload = await file.read()
    if not payload or len(payload) > _MAX_PRIVATE_FILE_BYTES:
        raise HTTPException(status_code=413, detail="Private upload must be between 1 byte and 5 MB.")

    os.makedirs(PRIVATE_UPLOAD_DIR, exist_ok=True)
    file_id = f"pf_{uuid.uuid4().hex[:16]}"
    storage_name = f"{file_id}{ext}"
    target_path = os.path.realpath(os.path.join(PRIVATE_UPLOAD_DIR, storage_name))
    real_base = os.path.realpath(PRIVATE_UPLOAD_DIR)
    if not target_path.startswith(real_base + os.sep):
        raise HTTPException(status_code=400, detail="Invalid upload storage target")
    with open(target_path, "wb") as handle:
        handle.write(payload)

    now = datetime.now(timezone.utc)
    record = {
        "file_id": file_id,
        "owner_id": user_id,
        "organization_id": organization_id,
        "task_id": cleaned_task_id,
        "file_category": cleaned_category,
        "storage_name": storage_name,
        "original_name": original_name[:180],
        "content_type": content_type,
        "size_bytes": len(payload),
        "created_at": now,
    }
    auth_db["files"].insert_one(record)
    return {
        "file_id": file_id,
        "owner_id": user_id,
        "organization_id": organization_id,
        "task_id": cleaned_task_id,
        "file_category": cleaned_category,
        "original_name": record["original_name"],
        "content_type": content_type,
        "size_bytes": len(payload),
        "created_at": now.isoformat(),
    }


@app.get("/uploads/private", tags=["Files"])
def list_private_files(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    current_user: dict = Depends(get_current_user),
    principal: PolicyPrincipal = Depends(_upload_policy_principal),
    auth_db: Database = Depends(_upload_authz_db),
):
    """List bounded private files isolated to the caller's active workspace or personal scope."""
    authorize_with_facts(
        engine=get_authorization_engine(),
        audit_logger=AuthzAuditLogger(MongoAuthzAuditRepository(auth_db)),
        principal=principal,
        permission=Permission.FILE_READ,
        relationship=RelationshipPredicate.ANY,
        resource_type=ResourceType.FILE,
        request=request,
    )
    user_id = str(current_user.get("_id") or "").strip()
    tenant_ctx = resolve_optional_tenant_context_for_db(
        auth_db=auth_db,
        request=request,
        user_id=user_id,
        x_organization_id=x_organization_id,
    )
    if tenant_ctx.verified_by_server and tenant_ctx.organization_id:
        authorize_scoped_record_access(
            auth_db=auth_db,
            principal=principal,
            tenant_ctx=tenant_ctx,
            record_org_id=tenant_ctx.organization_id,
            tenant_permission=Permission.FILE_READ,
            allow_non_active_org=True,
        )
        query = apply_scoped_resource_filter({}, organization_id=tenant_ctx.organization_id)
    else:
        query = apply_scoped_resource_filter({"owner_id": user_id}, organization_id=None)

    total = auth_db["files"].count_documents(query)
    skip = (page - 1) * page_size
    docs = list(auth_db["files"].find(query).sort("created_at", -1).skip(skip).limit(page_size))
    items = [
        {
            "file_id": str(doc.get("file_id", "")),
            "owner_id": str(doc.get("owner_id", "")),
            "organization_id": doc.get("organization_id"),
            "task_id": doc.get("task_id"),
            "file_category": doc.get("file_category", "attachment"),
            "original_name": doc.get("original_name", ""),
            "content_type": doc.get("content_type", ""),
            "size_bytes": int(doc.get("size_bytes") or 0),
        }
        for doc in docs
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@app.get("/uploads/private/{file_id}", tags=["Files"])
def get_private_file(
    file_id: str,
    request: Request,
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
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

    tenant_ctx = resolve_optional_tenant_context_for_db(
        auth_db=auth_db,
        request=request,
        user_id=principal.user_id or "",
        x_organization_id=x_organization_id,
    )
    record_org_id = record.get("organization_id") or (task or {}).get("organization_id")
    org_role = None
    if record_org_id or tenant_ctx.verified_by_server:
        org_role = authorize_scoped_record_access(
            auth_db=auth_db,
            principal=principal,
            tenant_ctx=tenant_ctx,
            record_org_id=record_org_id,
            tenant_permission=Permission.FILE_READ,
            allow_non_active_org=True,
            allow_external_marketplace=bool(task_id),
            visibility=(task or {}).get("visibility"),
            assigned_worker_id=(task or {}).get("assigned_worker_id"),
            allow_platform_admin=is_privileged_admin,
        )

    is_org_file_member = org_role is not None and record.get("file_category") != "verification"

    authorize_with_facts(
        engine=engine,
        audit_logger=audit_logger,
        principal=principal,
        permission=Permission.FILE_READ,
        relationship=(
            RelationshipPredicate.ANY
            if (is_privileged_admin or is_org_file_member)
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
