"""Operational health, liveness, readiness, startup, and admin diagnostics endpoints."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.utils.auth import require_roles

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
def diagnostics(request: Request, _admin: dict = Depends(require_roles(["ADMIN", "SUPER_ADMIN"]))):
    """Restricted admin-only non-secret configuration diagnostics."""
    cfg = getattr(request.app.state, "settings", None)
    mgr = getattr(request.app.state, "db_manager", None)
    return {
        "status": "ok",
        "database_reachable": bool(mgr and mgr.ping()),
        "config": cfg.redacted_summary() if cfg else {},
    }
