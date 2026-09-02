"""Pydantic schemas for Review-related requests."""

from typing import Optional
from pydantic import BaseModel, field_validator


class ReviewCreateSchema(BaseModel):
    task_id: str
    reviewee_id: str
    rating: int
    comment: Optional[str] = ""

    @field_validator("rating")
    @classmethod
    def rating_range(cls, v: int) -> int:
        if not (1 <= v <= 5):
            raise ValueError("Rating must be between 1 and 5")
        return v

    @field_validator("comment")
    @classmethod
    def comment_length(cls, v: Optional[str]) -> Optional[str]:
        if v and len(v) > 1000:
            raise ValueError("Comment must not exceed 1000 characters")
        return v.strip() if v else ""
