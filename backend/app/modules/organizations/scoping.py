"""Pure domain helpers for multi-tenant isolation across tasks, applications, and private files."""

from __future__ import annotations

from typing import Any

from app.shared.errors import AuthorizationError, ValidationError

MARKETPLACE_PUBLIC_VISIBILITY = "marketplace_public"
ORGANIZATION_ONLY_VISIBILITY = "organization_only"
_VALID_TASK_VISIBILITIES = frozenset({MARKETPLACE_PUBLIC_VISIBILITY, ORGANIZATION_ONLY_VISIBILITY})


def personal_scope_filter() -> dict[str, Any]:
    """Match legacy or personal-mode documents that are not scoped to any organization."""
    return {"$or": [{"organization_id": None}, {"organization_id": {"$exists": False}}]}


def _combine_filter(base_query: dict[str, Any], constraint: dict[str, Any]) -> dict[str, Any]:
    query = dict(base_query)
    if "$or" in constraint and "$or" in query:
        existing_and = list(query.pop("$and", []))
        existing_and.append({"$or": query.pop("$or")})
        existing_and.append(constraint)
        query["$and"] = existing_and
        return query
    for key, val in constraint.items():
        if key in query and key == "$and" and isinstance(query[key], list) and isinstance(val, list):
            query[key] = [*query[key], *val]
        else:
            query[key] = val
    return query


def normalize_task_visibility(
    requested: str | None,
    *,
    org_default_visibility: str | None = None,
    organization_id: str | None = None,
) -> str:
    """Resolve safe task visibility while blocking private org visibility in Personal Mode."""
    cleaned = (requested or "").strip().lower()
    if cleaned and cleaned not in _VALID_TASK_VISIBILITIES:
        raise ValidationError(f"Unsupported task visibility '{requested}'")
    if not (organization_id or "").strip():
        if cleaned == ORGANIZATION_ONLY_VISIBILITY:
            raise AuthorizationError(
                "Personal-mode tasks cannot specify organization_only visibility",
                code="tenant_unverified",
            )
        return MARKETPLACE_PUBLIC_VISIBILITY
    if cleaned:
        return cleaned
    default_vis = (org_default_visibility or "").strip().lower()
    return default_vis if default_vis in _VALID_TASK_VISIBILITIES else MARKETPLACE_PUBLIC_VISIBILITY


def apply_task_tenant_filter(
    base_query: dict[str, Any],
    *,
    organization_id: str | None,
    include_public_org_tasks: bool = False,
) -> dict[str, Any]:
    """Apply fail-closed organization or legacy personal-mode filter to a Mongo task query."""
    cleaned_org = (organization_id or "").strip()
    if cleaned_org:
        return _combine_filter(base_query, {"organization_id": cleaned_org})
    if include_public_org_tasks:
        return _combine_filter(
            base_query,
            {
                "$or": [
                    {"organization_id": None},
                    {"organization_id": {"$exists": False}},
                    {"visibility": MARKETPLACE_PUBLIC_VISIBILITY},
                ]
            },
        )
    return _combine_filter(base_query, personal_scope_filter())


def apply_scoped_resource_filter(
    base_query: dict[str, Any],
    *,
    organization_id: str | None,
) -> dict[str, Any]:
    """Apply strict tenant or personal-mode scope filter for private files and applications."""
    cleaned_org = (organization_id or "").strip()
    if cleaned_org:
        return _combine_filter(base_query, {"organization_id": cleaned_org})
    return _combine_filter(base_query, personal_scope_filter())


def ensure_tenant_isolation_match(
    *,
    claimed_org_id: str | None,
    verified_by_server: bool,
    record_org_id: str | None,
) -> None:
    """Reject cross-tenant and mixed personal/org access when caller operates in an org workspace."""
    rec_org = (record_org_id or "").strip() or None
    active_org = (claimed_org_id or "").strip() or None
    if verified_by_server and rec_org != active_org:
        raise AuthorizationError(
            "Cross-tenant resource access is denied for the active workspace",
            code="cross_tenant_denied",
        )
