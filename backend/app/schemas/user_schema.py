"""Pydantic schemas for User-related requests and responses."""

import re
from typing import Optional, List
from pydantic import BaseModel, EmailStr, field_validator, model_validator


PASSWORD_REGEX_RULES = [
    (r".{8,}", "at least 8 characters"),
    (r"[A-Z]", "at least one uppercase letter"),
    (r"[a-z]", "at least one lowercase letter"),
    (r"\d", "at least one number"),
    (r"[@$!%*?&#^()_\-+=\[\]{}|]", "at least one special character"),
]


def validate_password_strength(password: str) -> str:
    for pattern, message in PASSWORD_REGEX_RULES:
        if not re.search(pattern, password):
            raise ValueError(f"Password must contain {message}")
    return password


class RegisterSchema(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    role: str
    district: str
    town: str
    password: str

    @field_validator("first_name", "last_name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Name fields cannot be empty")
        if len(v) > 50:
            raise ValueError("Name must not exceed 50 characters")
        return v

    @field_validator("phone")
    @classmethod
    def phone_valid(cls, v: str) -> str:
        v = v.strip()
        if not re.match(r"^[\d\s\+\-\(\)]{7,20}$", v):
            raise ValueError("Invalid phone number format")
        return v

    @field_validator("role")
    @classmethod
    def role_valid(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in ("CLIENT", "WORKER", "BUSINESS"):
            raise ValueError("Role must be CLIENT, WORKER, or BUSINESS (ADMIN registration is not permitted)")
        return v

    @field_validator("password")
    @classmethod
    def password_strong(cls, v: str) -> str:
        return validate_password_strength(v.strip())

    @field_validator("district", "town")
    @classmethod
    def location_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Location fields cannot be empty")
        return v


class LoginSchema(BaseModel):
    email: EmailStr
    password: str


class VerifyOtpSchema(BaseModel):
    email: EmailStr
    otp: str

    @field_validator("otp")
    @classmethod
    def otp_digits(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit() or len(v) != 6:
            raise ValueError("OTP must be exactly 6 digits")
        return v


class ResendOtpSchema(BaseModel):
    email: EmailStr


class MagicLinkRequestSchema(BaseModel):
    email: EmailStr


class MagicLinkVerifySchema(BaseModel):
    token: str


class ForgotPasswordSchema(BaseModel):
    email: EmailStr


class ResetPasswordSchema(BaseModel):
    token: str
    password: str

    @field_validator("password")
    @classmethod
    def password_strong(cls, v: str) -> str:
        return validate_password_strength(v.strip())


class UpdateProfileSchema(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    district: Optional[str] = None
    town: Optional[str] = None
    bio: Optional[str] = None
    skills: Optional[List[str]] = None
    experience: Optional[str] = None
    preferred_categories: Optional[List[str]] = None
    availability: Optional[bool] = None

    @field_validator("bio")
    @classmethod
    def bio_length(cls, v: Optional[str]) -> Optional[str]:
        if v and len(v) > 500:
            raise ValueError("Bio must not exceed 500 characters")
        return v


class ChangePasswordSchema(BaseModel):
    current_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_strong(cls, v: str) -> str:
        return validate_password_strength(v.strip())


class AdminLoginSchema(BaseModel):
    email: EmailStr
    password: str


class AdminInviteSchema(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str
    admin_role: str = "ADMIN"

    @field_validator("admin_role")
    @classmethod
    def valid_admin_role(cls, v: str) -> str:
        v = v.strip().upper()
        if v not in ("SUPER_ADMIN", "ADMIN", "SUPPORT_ADMIN", "VERIFICATION_ADMIN"):
            raise ValueError("Invalid admin role specified")
        return v


class AcceptAdminInviteSchema(BaseModel):
    token: str
    password: str
    phone: Optional[str] = "0770000000"

    @field_validator("password")
    @classmethod
    def password_strong(cls, v: str) -> str:
        return validate_password_strength(v.strip())