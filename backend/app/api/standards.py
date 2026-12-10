"""Enterprise API contract standards: typed schemas, pagination bounds, UTC serialization."""

from datetime import datetime, timezone
from typing import Generic, List, Optional, TypeVar

from fastapi import Query
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")
MAX_PAGE_SIZE = 100


def serialize_utc_datetime(dt: Optional[datetime]) -> Optional[str]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class PaginationQuery:
    def __init__(
        self,
        page: int = Query(1, ge=1, description="1-based page number"),
        page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE, description="Items per page (max 100)"),
    ) -> None:
        self.page = page
        self.page_size = page_size


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    meta: PaginationMeta


class SafeUserResponse(BaseModel):
    """Explicit public/self user schema preventing accidental secret/hash exposure."""

    model_config = ConfigDict(extra="ignore")

    id: str
    email: str
    first_name: str = ""
    last_name: str = ""
    role: str = "CLIENT"
    status: str = "Active"
    district: str = ""
    town: str = ""
    phone: str = ""
    bio: str = ""
    avatar_url: str = ""
    email_verified: bool = False


class TaskSummaryResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    title: str
    description: str = ""
    category: str
    district: str
    town: str = ""
    budget_lkr: float = Field(0.0, ge=0.0)
    urgency: str = "MEDIUM"
    status: str = "OPEN"
    client_id: str
    assigned_worker_id: Optional[str] = None


class ActiveSessionResponse(BaseModel):
    """Sanitized active session metadata never exposing digests or raw tokens."""

    model_config = ConfigDict(extra="ignore")

    session_id: str
    device_label: str
    ip_prefix: str
    amr: List[str] = Field(default_factory=list)
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime
    is_current: bool = False


class ActiveSessionsResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    sessions: List[ActiveSessionResponse]
    total: int
