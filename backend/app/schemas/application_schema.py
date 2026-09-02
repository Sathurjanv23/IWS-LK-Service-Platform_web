"""Pydantic schemas for Application-related requests."""

from typing import Optional
from pydantic import BaseModel, field_validator


class ApplicationCreateSchema(BaseModel):
    task_id: str
    proposal_message: Optional[str] = ""
    proposed_price: Optional[float] = None

    @field_validator("proposal_message")
    @classmethod
    def message_length(cls, v: str) -> str:
        if v and len(v) > 1000:
            raise ValueError("Proposal message must not exceed 1000 characters")
        return v.strip() if v else ""

    @field_validator("proposed_price")
    @classmethod
    def price_valid(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            if v <= 0:
                raise ValueError("Proposed price must be positive")
            if v > 10_000_000:
                raise ValueError("Proposed price exceeds maximum")
        return v
