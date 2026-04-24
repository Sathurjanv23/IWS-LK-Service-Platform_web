import re
from pydantic import BaseModel, EmailStr, field_validator


class RegisterSchema(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    role: str
    district: str
    town: str
    password: str

    @field_validator(
        "first_name",
        "last_name",
        "phone",
        "role",
        "district",
        "town",
        "password",
    )
    @classmethod
    def not_empty(cls, value):
        if not str(value).strip():
            raise ValueError("This field is required")
        return value.strip() if isinstance(value, str) else value

    @field_validator("email")
    @classmethod
    def validate_email_provider(cls, value):
        email = str(value).lower().strip()

        allowed_domains = (
            "gmail.com",
            "yahoo.com",
            "outlook.com",
            "hotmail.com",
            "icloud.com",
        )

        domain = email.split("@")[-1]

        if domain not in allowed_domains:
            raise ValueError(
                "Please use a valid email address like Gmail, Yahoo, Outlook, Hotmail, or iCloud"
            )

        return email

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value):
        phone = value.strip()

        if not re.fullmatch(r"[0-9]{9,12}", phone):
            raise ValueError("Phone number must contain 9 to 12 digits only")

        return phone

    @field_validator("role")
    @classmethod
    def validate_role(cls, value):
        role = value.strip().upper()

        allowed_roles = ("ADMIN", "CLIENT", "WORKER")

        if role not in allowed_roles:
            raise ValueError("Invalid role")

        return role

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        password = value.strip()

        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters long")

        if not re.search(r"[A-Z]", password):
            raise ValueError("Password must contain at least one uppercase letter")

        if not re.search(r"[a-z]", password):
            raise ValueError("Password must contain at least one lowercase letter")

        if not re.search(r"\d", password):
            raise ValueError("Password must contain at least one number")

        if not re.search(r"[@$!%*?&]", password):
            raise ValueError("Password must contain at least one special character")

        return password


class LoginSchema(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).lower().strip()

    @field_validator("password")
    @classmethod
    def password_not_empty(cls, value):
        if not value.strip():
            raise ValueError("Password is required")
        return value


class VerifyOtpSchema(BaseModel):
    email: EmailStr
    otp: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).lower().strip()

    @field_validator("otp")
    @classmethod
    def validate_otp(cls, value):
        otp = value.strip()

        if not re.fullmatch(r"[0-9]{6}", otp):
            raise ValueError("OTP must be exactly 6 digits")

        return otp


class ResendOtpSchema(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).lower().strip()


class ForgotPasswordSchema(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).lower().strip()


class ResetPasswordSchema(BaseModel):
    token: str
    password: str

    @field_validator("token")
    @classmethod
    def token_not_empty(cls, value):
        if not value.strip():
            raise ValueError("Token is required")
        return value.strip()

    @field_validator("password")
    @classmethod
    def validate_password(cls, value):
        password = value.strip()

        if len(password) < 8:
            raise ValueError("Password must be at least 8 characters long")

        if not re.search(r"[A-Z]", password):
            raise ValueError("Password must contain at least one uppercase letter")

        if not re.search(r"[a-z]", password):
            raise ValueError("Password must contain at least one lowercase letter")

        if not re.search(r"\d", password):
            raise ValueError("Password must contain at least one number")

        if not re.search(r"[@$!%*?&]", password):
            raise ValueError("Password must contain at least one special character")

        return password