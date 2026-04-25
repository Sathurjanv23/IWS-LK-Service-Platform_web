from fastapi import APIRouter, HTTPException
from app.schemas.user_schema import RegisterSchema, LoginSchema
from app.database import users_collection
from app.utils.auth import hash_password, verify_password, create_access_token
from app.config import settings

import re
import random
import secrets
import smtplib
from email.mime.text import MIMEText
from datetime import datetime, timedelta

router = APIRouter(prefix="/auth", tags=["Auth"])

# ✅ Only this email can register as Admin
ALLOWED_ADMIN_EMAIL = "admin@gmail.com"   # <-- unga admin email ah inga podunga


# ---------------- EMAIL HELPER ----------------
def send_email(to_email: str, subject: str, body: str):
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = settings.MAIL_FROM
    msg["To"] = to_email

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
        server.sendmail(settings.MAIL_FROM, to_email, msg.as_string())
        server.quit()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Email sending failed: {str(e)}")


# ---------------- PASSWORD VALIDATION ----------------
def validate_password(password: str):
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters long")
    if not re.search(r"[A-Z]", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one uppercase letter")
    if not re.search(r"[a-z]", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one lowercase letter")
    if not re.search(r"\d", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one number")
    if not re.search(r"[@$!%*?&]", password):
        raise HTTPException(status_code=400, detail="Password must contain at least one special character")


def generate_otp():
    return str(random.randint(100000, 999999))


def serialize_user(existing_user):
    return {
        "id": str(existing_user["_id"]),
        "email": existing_user["email"],
        "role": existing_user["role"],
        "first_name": existing_user["first_name"],
        "last_name": existing_user["last_name"],
        "phone": existing_user.get("phone", ""),
        "district": existing_user.get("district", ""),
        "town": existing_user.get("town", ""),
        "email_verified": existing_user.get("email_verified", False),
    }


# ---------------- REGISTER WITH OTP ----------------
@router.post("/register")
def register_user(user: RegisterSchema):
    email = str(user.email).strip().lower()

    existing_user = users_collection.find_one({"email": email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already exists")

    allowed_roles = ["ADMIN", "CLIENT", "WORKER"]
    role = str(user.role).strip().upper()

    if role not in allowed_roles:
        raise HTTPException(status_code=400, detail="Invalid role")

    # ✅ Admin restriction
    if role == "ADMIN":
        if email != ALLOWED_ADMIN_EMAIL.lower():
            raise HTTPException(
                status_code=403,
                detail="Only the authorized admin email can register as Admin"
            )

        existing_admin = users_collection.find_one({"role": "ADMIN"})
        if existing_admin:
            raise HTTPException(
                status_code=400,
                detail="Admin account already exists"
            )

    validate_password(user.password)

    otp = generate_otp()
    otp_expiry = datetime.utcnow() + timedelta(minutes=10)

    user_data = {
        "first_name": user.first_name.strip(),
        "last_name": user.last_name.strip(),
        "email": email,
        "phone": user.phone.strip(),
        "role": role,
        "district": user.district.strip(),
        "town": user.town.strip(),
        "password": hash_password(user.password),
        "created_at": datetime.utcnow(),
        "status": "Pending",
        "email_verified": False,
        "otp": otp,
        "otp_expiry": otp_expiry,
    }

    result = users_collection.insert_one(user_data)

    send_email(
        email,
        "IWS.LK Email Verification OTP",
        f"Hello {user.first_name},\n\n"
        f"Your IWS.LK verification OTP is:\n\n"
        f"{otp}\n\n"
        f"This OTP will expire in 10 minutes.\n\n"
        f"Thank you,\nIWS.LK Team"
    )

    return {
        "message": "User registered successfully. Please verify your email using the OTP sent to your email.",
        "user_id": str(result.inserted_id),
        "email": email,
        "requires_verification": True,
    }


# ---------------- VERIFY OTP ----------------
@router.post("/verify-otp")
def verify_otp(data: dict):
    email = data.get("email", "").strip().lower()
    otp = data.get("otp", "").strip()

    if not email:
        raise HTTPException(status_code=400, detail="Email is required")

    if not otp:
        raise HTTPException(status_code=400, detail="OTP is required")

    existing_user = users_collection.find_one({"email": email})
    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    if existing_user.get("email_verified"):
        return {"message": "Email already verified"}

    saved_otp = existing_user.get("otp")
    otp_expiry = existing_user.get("otp_expiry")

    if not saved_otp or not otp_expiry:
        raise HTTPException(status_code=400, detail="OTP not found. Please resend OTP.")

    if otp_expiry < datetime.utcnow():
        raise HTTPException(status_code=400, detail="OTP expired. Please resend OTP.")

    if saved_otp != otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")

    users_collection.update_one(
        {"_id": existing_user["_id"]},
        {
            "$set": {
                "email_verified": True,
                "status": "Active",
                "verified_at": datetime.utcnow(),
            },
            "$unset": {
                "otp": "",
                "otp_expiry": "",
            },
        },
    )

    return {"message": "Email verified successfully. You can now login."}


# ---------------- RESEND OTP ----------------
@router.post("/resend-otp")
def resend_otp(data: dict):
    email = data.get("email", "").strip().lower()

    if not email:
        raise HTTPException(status_code=400, detail="Email is required")

    existing_user = users_collection.find_one({"email": email})
    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    if existing_user.get("email_verified"):
        return {"message": "Email already verified"}

    otp = generate_otp()
    otp_expiry = datetime.utcnow() + timedelta(minutes=10)

    users_collection.update_one(
        {"email": email},
        {
            "$set": {
                "otp": otp,
                "otp_expiry": otp_expiry,
            }
        },
    )

    send_email(
        email,
        "IWS.LK New Verification OTP",
        f"Hello,\n\n"
        f"Your new IWS.LK verification OTP is:\n\n"
        f"{otp}\n\n"
        f"This OTP will expire in 10 minutes."
    )

    return {"message": "New OTP sent successfully"}


# ---------------- LOGIN ----------------
@router.post("/login")
def login_user(user: LoginSchema):
    email = str(user.email).strip().lower()
    existing_user = users_collection.find_one({"email": email})

    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    if not verify_password(user.password, existing_user["password"]):
        raise HTTPException(status_code=401, detail="Invalid password")

    if not existing_user.get("email_verified", False):
        raise HTTPException(
            status_code=403,
            detail="Please verify your email before login"
        )

    token = create_access_token(
        {
            "sub": existing_user["email"],
            "role": existing_user["role"],
        }
    )

    return {
        "message": "Login successful",
        "token": token,
        "access_token": token,
        "user": serialize_user(existing_user),
    }


# ---------------- SEND MAGIC LINK ----------------
@router.post("/send-magic-link")
def send_magic_link(data: dict):
    email = data.get("email", "").strip().lower()

    if not email:
        raise HTTPException(status_code=400, detail="Email is required")

    existing_user = users_collection.find_one({"email": email})
    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    if not existing_user.get("email_verified", False):
        raise HTTPException(status_code=403, detail="Please verify your email before using magic login")

    token = secrets.token_urlsafe(32)
    expiry = datetime.utcnow() + timedelta(minutes=10)

    users_collection.update_one(
        {"email": email},
        {
            "$set": {
                "magic_token": token,
                "magic_expiry": expiry,
            }
        },
    )

    login_link = f"{settings.FRONTEND_URL}/magic-login?token={token}"

    send_email(
        email,
        "IWS.LK Magic Login Link",
        f"Hello,\n\n"
        f"Click the link below to login to IWS.LK:\n\n"
        f"{login_link}\n\n"
        f"This link will expire in 10 minutes."
    )

    return {"message": "Magic link sent successfully"}


# ---------------- VERIFY MAGIC LINK ----------------
@router.post("/verify-magic-link")
def verify_magic_link(data: dict):
    token = data.get("token", "").strip()

    if not token:
        raise HTTPException(status_code=400, detail="Token is required")

    existing_user = users_collection.find_one({"magic_token": token})
    if not existing_user:
        raise HTTPException(status_code=400, detail="Invalid token")

    if not existing_user.get("email_verified", False):
        raise HTTPException(status_code=403, detail="Please verify your email before login")

    magic_expiry = existing_user.get("magic_expiry")
    if not magic_expiry or magic_expiry < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Token expired")

    jwt_token = create_access_token(
        {
            "sub": existing_user["email"],
            "role": existing_user["role"],
        }
    )

    users_collection.update_one(
        {"_id": existing_user["_id"]},
        {
            "$unset": {
                "magic_token": "",
                "magic_expiry": "",
            }
        },
    )

    return {
        "message": "Magic link login successful",
        "token": jwt_token,
        "access_token": jwt_token,
        "user": serialize_user(existing_user),
    }


# ---------------- FORGOT PASSWORD ----------------
@router.post("/forgot-password")
def forgot_password(data: dict):
    email = data.get("email", "").strip().lower()

    if not email:
        raise HTTPException(status_code=400, detail="Email is required")

    existing_user = users_collection.find_one({"email": email})
    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    token = secrets.token_urlsafe(32)
    expiry = datetime.utcnow() + timedelta(minutes=10)

    users_collection.update_one(
        {"email": email},
        {
            "$set": {
                "reset_token": token,
                "reset_expiry": expiry,
            }
        },
    )

    reset_link = f"{settings.FRONTEND_URL}/reset-password?token={token}"

    send_email(
        email,
        "IWS.LK Password Reset Link",
        f"Hello,\n\n"
        f"Click the link below to reset your IWS.LK password:\n\n"
        f"{reset_link}\n\n"
        f"This link will expire in 10 minutes.\n\n"
        f"If you did not request this, please ignore this email."
    )

    return {"message": "Password reset link sent successfully"}


# ---------------- RESET PASSWORD ----------------
@router.post("/reset-password")
def reset_password(data: dict):
    token = data.get("token", "").strip()
    new_password = data.get("password", "").strip()

    if not token:
        raise HTTPException(status_code=400, detail="Token is required")

    if not new_password:
        raise HTTPException(status_code=400, detail="New password is required")

    validate_password(new_password)

    existing_user = users_collection.find_one({"reset_token": token})
    if not existing_user:
        raise HTTPException(status_code=400, detail="Invalid reset token")

    reset_expiry = existing_user.get("reset_expiry")
    if not reset_expiry or reset_expiry < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Reset token expired")

    users_collection.update_one(
        {"_id": existing_user["_id"]},
        {
            "$set": {
                "password": hash_password(new_password),
                "updated_at": datetime.utcnow(),
            },
            "$unset": {
                "reset_token": "",
                "reset_expiry": "",
            },
        },
    )

    return {"message": "Password reset successfully"}