"""Unit tests for Task 014 UTF-8 password policy, confirmation, and breach rejection."""

import pytest
from app.modules.identity.password_policy import (
    MAX_PASSWORD_BYTES,
    validate_password_confirmation,
    validate_password_policy,
)
from app.schemas.user_schema import (
    ChangePasswordSchema,
    RegisterSchema,
    ResetPasswordSchema,
)
from app.shared.errors import ValidationError
from pydantic import ValidationError as PydanticValidationError


def test_utf8_passphrase_and_long_password_preserved_without_truncation():
    long_pw = ("K" * 80) + "a1!සිංහල-தமிழ்"
    assert validate_password_policy(long_pw) == long_pw

    # Over byte ceiling or containing control chars fails cleanly
    with pytest.raises(ValidationError, match="UTF-8 bytes"):
        validate_password_policy(("A" * MAX_PASSWORD_BYTES) + "b1!")

    with pytest.raises(ValidationError, match="control characters"):
        validate_password_policy("ValidPass1!\x00extra")

    with pytest.raises(ValidationError, match="empty"):
        validate_password_policy("   ")


def test_common_passwords_and_email_similarity_rejected():
    for bad in ("Qwerty123!", "Admin@123", "Welcome123!", "P@ssw0rd1"):
        with pytest.raises(ValidationError, match="common"):
            validate_password_policy(bad)

    with pytest.raises(ValidationError, match="email"):
        validate_password_policy("NimalPerera123!", email="nimal@iws.lk")


def test_confirmation_and_schema_validation_rules():
    validate_password_confirmation("Strong1!Password", None)
    validate_password_confirmation("Strong1!Password", "Strong1!Password")
    with pytest.raises(ValidationError, match="do not match"):
        validate_password_confirmation("Strong1!Password", "Strong2!Password")

    # RegisterSchema accepts omitted confirm_password and rejects mismatch or email inclusion
    ok = RegisterSchema(
        first_name="Nimal",
        last_name="Silva",
        email="nimal@iws.lk",
        phone="0771234567",
        role="CLIENT",
        district="Colombo",
        town="Nugegoda",
        password="Strong1!Password",
    )
    assert ok.password == "Strong1!Password"

    with pytest.raises(PydanticValidationError):
        RegisterSchema(
            first_name="Nimal",
            last_name="Silva",
            email="nimal@iws.lk",
            phone="0771234567",
            role="CLIENT",
            district="Colombo",
            town="Nugegoda",
            password="Strong1!Password",
            confirm_password="Mismatch1!Password",
        )

    with pytest.raises(PydanticValidationError):
        ResetPasswordSchema(
            token="tok",
            password="Strong1!Password",
            confirm_password="Other1!Password",
        )

    with pytest.raises(PydanticValidationError):
        ChangePasswordSchema(
            current_password="Old1!Password",
            new_password="Strong1!Password",
            confirm_password="Other1!Password",
        )
