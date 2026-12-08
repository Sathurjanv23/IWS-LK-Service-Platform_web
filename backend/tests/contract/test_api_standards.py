"""Contract tests for enterprise API standards and safe serialization."""

from datetime import datetime
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.standards import (
    MAX_PAGE_SIZE,
    PaginationMeta,
    PaginatedResponse,
    PaginationQuery,
    SafeUserResponse,
    TaskSummaryResponse,
    serialize_utc_datetime,
)


def test_safe_user_response_strips_secrets_and_utc_formatting():
    raw_doc = {
        "id": "u1",
        "email": "user@iws.lk",
        "first_name": "Nimal",
        "role": "CLIENT",
        "password": "$2b$12$hashed_password",
        "otp_hash": "deadbeef",
        "reset_token": "secret-token",
    }
    dto = SafeUserResponse.model_validate(raw_doc).model_dump()
    assert "password" not in dto
    assert "otp_hash" not in dto
    assert "reset_token" not in dto
    assert serialize_utc_datetime(datetime(2026, 12, 8, 12, 0, 0)) == "2026-12-08T12:00:00Z"


def test_pagination_bounds_enforced():
    mini_app = FastAPI()

    @mini_app.get("/_test/tasks", response_model=PaginatedResponse[TaskSummaryResponse])
    def _list(p: PaginationQuery = Depends()):
        return PaginatedResponse(
            items=[],
            meta=PaginationMeta(page=p.page, page_size=p.page_size, total=0, total_pages=1),
        )

    client = TestClient(mini_app)
    assert client.get("/_test/tasks?page=1&page_size=20").status_code == 200
    assert client.get(f"/_test/tasks?page=1&page_size={MAX_PAGE_SIZE + 1}").status_code == 422
    assert client.get("/_test/tasks?page=0").status_code == 422
