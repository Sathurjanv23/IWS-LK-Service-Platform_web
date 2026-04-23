from fastapi import APIRouter, HTTPException
from app.schemas.user_schema import RegisterSchema, LoginSchema
from app.database import users_collection
from app.utils.auth import hash_password, verify_password, create_access_token
from app.config import settings

import secrets
import smtplib
from email.mime.text import MIMEText
from datetime import datetime, timedelta

router = APIRouter(prefix="/auth", tags=["Auth"])


# ---------------- REGISTER ----------------
@router.post("/register")
def register_user(user: RegisterSchema):
    existing_user = users_collection.find_one({"email": str(user.email).strip().lower()})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already exists")

    allowed_roles = ["ADMIN", "CLIENT", "WORKER"]
    role = str(user.role).strip().upper()

    if role not in allowed_roles:
        raise HTTPException(status_code=400, detail="Invalid role")

    user_data = {
        "first_name": user.first_name.strip(),
        "last_name": user.last_name.strip(),
        "email": str(user.email).strip().lower(),
        "phone": user.phone.strip(),
        "role": role,
        "district": user.district.strip(),
        "town": user.town.strip(),
        "password": hash_password(user.password),
    }

    result = users_collection.insert_one(user_data)

    return {
        "message": "User registered successfully",
        "user_id": str(result.inserted_id),
    }


# ---------------- LOGIN ----------------
@router.post("/login")
def login_user(user: LoginSchema):
    email = str(user.email).strip().lower()
    existing_user = users_collection.find_one({"email": email})

    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    if not verify_password(user.password, existing_user["password"]):
        raise HTTPException(status_code=401, detail="Invalid password")

    token = create_access_token(
        {
            "sub": existing_user["email"],   # IMPORTANT
            "role": existing_user["role"],
        }
    )

    return {
        "message": "Login successful",
        "token": token,
        "user": {
            "id": str(existing_user["_id"]),
            "email": existing_user["email"],
            "role": existing_user["role"],
            "first_name": existing_user["first_name"],
            "last_name": existing_user["last_name"],
            "phone": existing_user.get("phone", ""),
            "district": existing_user.get("district", ""),
            "town": existing_user.get("town", ""),
        },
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

    msg = MIMEText(
        f"Hello,\n\nClick the link below to login to IWS.LK:\n\n{login_link}\n\nThis link will expire in 10 minutes."
    )
    msg["Subject"] = "IWS.LK Magic Login Link"
    msg["From"] = settings.MAIL_FROM
    msg["To"] = email

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(settings.MAIL_USERNAME, settings.MAIL_PASSWORD)
        server.sendmail(settings.MAIL_FROM, email, msg.as_string())
        server.quit()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Email sending failed: {str(e)}")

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

    magic_expiry = existing_user.get("magic_expiry")
    if not magic_expiry or magic_expiry < datetime.utcnow():
        raise HTTPException(status_code=400, detail="Token expired")

    jwt_token = create_access_token(
        {
            "sub": existing_user["email"],   # IMPORTANT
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
        "user": {
            "id": str(existing_user["_id"]),
            "email": existing_user["email"],
            "role": existing_user["role"],
            "first_name": existing_user["first_name"],
            "last_name": existing_user["last_name"],
            "phone": existing_user.get("phone", ""),
            "district": existing_user.get("district", ""),
            "town": existing_user.get("town", ""),
        },
    }