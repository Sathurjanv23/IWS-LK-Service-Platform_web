"""Operational health, liveness, readiness, startup, and admin diagnostics endpoints."""

import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pymongo.database import Database

from app.database import db_manager as default_db_manager
from app.database import get_db
from app.infrastructure.database.repositories import (
    MongoAuthzAuditRepository,
    MongoPolicyVersionRepository,
    MongoRoleGrantRepository,
    MongoUserRepository,
)
from app.infrastructure.observability.authz_audit_logger import AuthzAuditLogger
from app.modules.authorization import (
    AuthorizationPolicyEngine,
    Permission,
    PolicyContext,
    PrincipalAuthorizationResolver,
    ResourceType,
)
from app.shared.errors import AuthorizationError
from app.utils.auth import get_current_user

_DIAGNOSTICS_POLICY_ENGINE = AuthorizationPolicyEngine()
logger = logging.getLogger(__name__)


def _collect_multi_tenant_diagnostics(db: Database[Any] | None) -> dict[str, Any]:
    """Return non-sensitive organization, membership, and unscoped resource counts."""
    if db is None:
        return {"available": False}
    unscoped_query: dict[str, Any] = {
        "$or": [{"organization_id": {"$exists": False}}, {"organization_id": None}]
    }
    try:
        return {
            "available": True,
            "total_organizations": int(db["organizations"].count_documents({})),
            "active_organizations": int(db["organizations"].count_documents({"status": "active"})),
            "active_memberships": int(
                db["organization_members"].count_documents({"status": "active"})
            ),
            "orphan_summary": {
                "unscoped_tasks": int(db["tasks"].count_documents(unscoped_query)),
                "unscoped_applications": int(db["applications"].count_documents(unscoped_query)),
                "unscoped_private_files": int(db["files"].count_documents(unscoped_query)),
            },
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed collecting multi-tenant diagnostics summary: %s", exc)
        return {"available": False}


health_router = APIRouter(tags=["Health"])


@health_router.get("/")
def root():
    return {"message": "IWS.LK backend running", "version": "2.0.0"}


@health_router.get("/health")
def health():
    """Legacy liveness probe — returns 200 if the process is alive."""
    return {"status": "healthy", "version": "2.0.0"}


@health_router.get("/health/live")
def liveness():
    """Kubernetes/Docker liveness probe — independent of external dependencies."""
    return {"status": "alive", "version": "2.0.0"}


@health_router.get("/health/startup")
def startup(request: Request):
    """Startup probe — verifies core settings and database manager initialization."""
    ready = getattr(request.app.state, "settings", None) is not None and getattr(request.app.state, "db_manager", None) is not None
    if not ready:
        return JSONResponse(status_code=503, content={"status": "starting"})
    return {"status": "started", "version": "2.0.0"}


@health_router.get("/health/ready")
def readiness(request: Request):
    """Readiness probe — verifies database connectivity without exposing credentials or URLs."""
    mgr = getattr(request.app.state, "db_manager", None)
    cfg = getattr(request.app.state, "settings", None)
    db_ok = bool(mgr and mgr.ping())
    cfg_ok = cfg is not None
    checks = {
        "database": "ok" if db_ok else "unavailable",
        "config": "ok" if cfg_ok else "unavailable",
    }
    if not (db_ok and cfg_ok):
        return JSONResponse(status_code=503, content={"status": "unready", "checks": checks})
    return {"status": "ready", "checks": checks}


@health_router.get("/health/diagnostics")
def diagnostics(
    request: Request,
    current_user: dict = Depends(get_current_user),
    dep_db: Database = Depends(get_db),
):
    """Restricted admin-only non-secret configuration diagnostics."""
    cfg = getattr(request.app.state, "settings", None)
    mgr = getattr(request.app.state, "db_manager", None)
    active_db = dep_db
    has_db_override = get_db in getattr(getattr(request, "app", None), "dependency_overrides", {})
    if not has_db_override and mgr is not None and mgr is not default_db_manager:
        active_db = mgr.get_database()

    resolver = PrincipalAuthorizationResolver(
        grant_repo=MongoRoleGrantRepository(active_db),
        version_repo=MongoPolicyVersionRepository(active_db),
        user_repo=MongoUserRepository(active_db),
    )
    principal = resolver.resolve_principal(
        str(current_user.get("_id") or "").strip(),
        user_doc=current_user,
    )
    decision = _DIAGNOSTICS_POLICY_ENGINE.evaluate(
        principal,
        PolicyContext(permission=Permission.SYSTEM_DIAGNOSTIC_READ),
    )
    AuthzAuditLogger(MongoAuthzAuditRepository(active_db)).log_decision(
        decision,
        resource_type=ResourceType.SYSTEM_DIAGNOSTIC,
        metadata={"method": request.method, "path": str(request.url.path)},
    )
    if not decision.allowed:
        raise AuthorizationError(decision.detail)

    return {
        "status": "ok",
        "database_reachable": bool(mgr and mgr.ping()),
        "config": cfg.redacted_summary() if cfg else {},
        "multi_tenant": _collect_multi_tenant_diagnostics(active_db),
    }
