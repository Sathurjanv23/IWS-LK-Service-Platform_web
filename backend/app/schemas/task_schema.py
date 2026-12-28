"""Pydantic schemas for Task-related requests and responses."""

from typing import Literal, Optional
from pydantic import BaseModel, field_validator


class TaskCreateSchema(BaseModel):
    title: str
    category: str
    budget: float
    description: str
    district: Optional[str] = ""
    town: Optional[str] = ""
    address: Optional[str] = ""
    contact_number: Optional[str] = ""
    urgency: Optional[str] = "MEDIUM"
    visibility: Optional[Literal["organization_only", "marketplace_public"]] = None

    @field_validator("title")
    @classmethod
    def title_valid(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Title is required")
        if len(v) > 200:
            raise ValueError("Title must not exceed 200 characters")
        return v

    @field_validator("description")
    @classmethod
    def description_valid(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Description is required")
        if len(v) > 2000:
            raise ValueError("Description must not exceed 2000 characters")
        return v

    @field_validator("budget")
    @classmethod
    def budget_positive(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Budget must be a positive number")
        if v > 10_000_000:
            raise ValueError("Budget exceeds maximum allowed value")
        return v

    @field_validator("urgency")
    @classmethod
    def urgency_valid(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in ("LOW", "MEDIUM", "HIGH", "URGENT"):
            return "MEDIUM"
        return v

    @field_validator("category")
    @classmethod
    def category_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Category is required")
        return v


class TaskUpdateSchema(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    budget: Optional[float] = None
    urgency: Optional[str] = None
    district: Optional[str] = None
    town: Optional[str] = None
    address: Optional[str] = None
    contact_number: Optional[str] = None