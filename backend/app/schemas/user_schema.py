"""Pydantic schemas for User-related requests and responses."""

import re
from typing import Any, Dict, List, Optional

from app.modules.identity.password_policy import (
    PASSWORD_REGEX_RULES,
    validate_password_confirmation,
    validate_password_policy,
)
from app.shared.errors import ValidationError as DomainValidationError
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


def validate_password_strength(password: str, *, email: Optional[str] = None) -> str:
    try:
        return validate_password_policy(password, email=email)
    except DomainValidationError as exc:
        raise ValueError(exc.message) from exc


__all__ = [
    "PASSWORD_REGEX_RULES",
    "validate_password_strength",
    "RegisterSchema",
    "LoginSchema",
    "VerifyOtpSchema",
    "ResendOtpSchema",
    "MagicLinkRequestSchema",
    "MagicLinkVerifySchema",
    "ForgotPasswordSchema",
    "ResetPasswordSchema",
    "UpdateProfileSchema",
    "ChangePasswordSchema",
    "AdminLoginSchema",
    "AdminInviteSchema",
    "AcceptAdminInviteSchema",
    "EmailChangeRequestSchema",
    "EmailChangeConfirmSchema",
    "OAuthExchangeSchema",
]


class RegisterSchema(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    role: str
    district: str
    town: str
    password: str
    confirm_password: Optional[str] = None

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
        return validate_password_strength(v)

    @model_validator(mode="after")
    def verify_password_context(self) -> "RegisterSchema":
        try:
            validate_password_policy(self.password, email=str(self.email))
            validate_password_confirmation(self.password, self.confirm_password)
        except DomainValidationError as exc:
            raise ValueError(exc.message) from exc
        return self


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
    confirm_password: Optional[str] = None

    @field_validator("password")
    @classmethod
    def password_strong(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def verify_confirmation(self) -> "ResetPasswordSchema":
        try:
            validate_password_confirmation(self.password, self.confirm_password)
        except DomainValidationError as exc:
            raise ValueError(exc.message) from exc
        return self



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
    current_password: str = ""
    new_password: str
    confirm_password: Optional[str] = None
    keep_current_session: bool = True
    code: Optional[str] = None

    @field_validator("new_password")
    @classmethod
    def password_strong(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def verify_confirmation(self) -> "ChangePasswordSchema":
        try:
            validate_password_confirmation(self.new_password, self.confirm_password)
        except DomainValidationError as exc:
            raise ValueError(exc.message) from exc
        return self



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
    confirm_password: Optional[str] = None
    phone: Optional[str] = "0770000000"

    @field_validator("password")
    @classmethod
    def password_strong(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def verify_confirmation(self) -> "AcceptAdminInviteSchema":
        try:
            validate_password_confirmation(self.password, self.confirm_password)
        except DomainValidationError as exc:
            raise ValueError(exc.message) from exc
        return self


class EmailChangeRequestSchema(BaseModel):
    new_email: EmailStr
    current_password: Optional[str] = None


class EmailChangeConfirmSchema(BaseModel):
    new_email: EmailStr
    otp: str

    @field_validator("otp")
    @classmethod
    def otp_digits(cls, v: str) -> str:
        v = v.strip()
        if not v.isdigit() or len(v) != 6:
            raise ValueError("OTP must be a 6-digit number")
        return v


class OAuthExchangeSchema(BaseModel):
    code: str


class TotpConfirmSchema(BaseModel):
    code: str


class MfaReauthActionSchema(BaseModel):
    current_password: Optional[str] = None
    code: Optional[str] = None


class MfaChallengeVerifySchema(BaseModel):
    mfa_token: str
    code: str
    method: Optional[str] = None


class PasskeyRegisterOptionsSchema(BaseModel):
    device_name: Optional[str] = "Passkey"


class PasskeyRegisterVerifySchema(BaseModel):
    challenge_token: str
    credential: Dict[str, Any]
    device_name: Optional[str] = None


class PasskeyRenameSchema(BaseModel):
    device_name: str = Field(..., min_length=1, max_length=80)

    @field_validator("device_name")
    @classmethod
    def validate_device_name(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Device name cannot be empty.")
        return cleaned[:80]


class PasskeyLoginOptionsSchema(BaseModel):
    email: Optional[EmailStr] = None
    mfa_token: Optional[str] = None


class PasskeyLoginVerifySchema(BaseModel):
    challenge_token: str = Field(..., min_length=8)
    credential: Dict[str, Any]
    mfa_token: Optional[str] = None
