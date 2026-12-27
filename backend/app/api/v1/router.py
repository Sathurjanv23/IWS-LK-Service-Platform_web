"""Versioned /api/v1 router sharing application services and legacy route handlers."""

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.standards import (
    PaginatedResponse,
    PaginationMeta,
    PaginationQuery,
    SafeUserResponse,
    TaskSummaryResponse,
)
from app.bootstrap.providers import (
    get_actor_context,
    get_identity_profile_service,
    get_task_application_service,
)
from app.modules.identity.application import IdentityProfileService, UpdateUserProfileCommand
from app.modules.jobs.application import CreateTaskCommand, TaskApplicationService
from app.routes.admin_routes import router as admin_router
from app.routes.ai_routes import router as ai_router
from app.routes.application_routes import router as application_router
from app.routes.auth_routes import router as auth_router
from app.routes.chat_routes import router as chat_router
from app.routes.client_routes import router as client_router
from app.routes.notification_routes import router as notification_router
from app.routes.organization_routes import router as organization_router
from app.routes.recommendation_routes import router as recommendation_router
from app.routes.review_routes import router as review_router
from app.routes.task_routes import router as task_router
from app.routes.user_routes import router as user_router
from app.routes.worker_routes import router as worker_router
from app.schemas.user_schema import UpdateProfileSchema
from app.shared.context import ActorContext


class V1CreateTaskRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field("", max_length=3000)
    category: str = Field(..., min_length=2)
    district: str = Field(..., min_length=2)
    town: str = ""
    budget_lkr: float = Field(0.0, ge=0.0)
    urgency: str = "MEDIUM"


v1_router = APIRouter(prefix="/api/v1")


@v1_router.get("/user/profile", response_model=SafeUserResponse, tags=["API v1 - User"])
def v1_get_profile(
    actor: ActorContext = Depends(get_actor_context),
    svc: IdentityProfileService = Depends(get_identity_profile_service),
):
    return svc.get_profile(actor)


@v1_router.put("/user/profile", tags=["API v1 - User"])
def v1_update_profile(
    data: UpdateProfileSchema,
    actor: ActorContext = Depends(get_actor_context),
    svc: IdentityProfileService = Depends(get_identity_profile_service),
):
    updated = svc.update_profile(
        actor,
        UpdateUserProfileCommand(
            first_name=data.first_name,
            last_name=data.last_name,
            phone=data.phone,
            district=data.district,
            town=data.town,
            bio=data.bio,
        ),
    )
    return {"message": "Profile updated successfully", "user": updated}


@v1_router.get("/tasks/available", response_model=PaginatedResponse[TaskSummaryResponse], tags=["API v1 - Tasks"])
def v1_list_available_tasks(
    category: Optional[str] = None,
    district: Optional[str] = None,
    urgency: Optional[str] = None,
    search: Optional[str] = None,
    pagination: PaginationQuery = Depends(),
    svc: TaskApplicationService = Depends(get_task_application_service),
):
    result = svc.list_available_tasks(
        category=category,
        district=district,
        urgency=urgency,
        search=search,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse(
        items=[TaskSummaryResponse.model_validate(item) for item in result.items],
        meta=PaginationMeta(
            page=result.page,
            page_size=result.page_size,
            total=result.total,
            total_pages=result.total_pages,
        ),
    )


@v1_router.post("/tasks", response_model=TaskSummaryResponse, status_code=201, tags=["API v1 - Tasks"])
def v1_create_task(
    data: V1CreateTaskRequest,
    actor: ActorContext = Depends(get_actor_context),
    svc: TaskApplicationService = Depends(get_task_application_service),
):
    return svc.create_task(
        actor,
        CreateTaskCommand(
            title=data.title,
            description=data.description,
            category=data.category,
            district=data.district,
            town=data.town,
            budget_lkr=data.budget_lkr,
            urgency=data.urgency,
        ),
    )


# Mount shared legacy domain routers under /api/v1 for full forward compatibility
for router in (
    auth_router,
    client_router,
    worker_router,
    ai_router,
    task_router,
    application_router,
    notification_router,
    chat_router,
    review_router,
    user_router,
    admin_router,
    organization_router,
    recommendation_router,
):
    v1_router.include_router(router)
