import os
import secrets
import random
import smtplib
from email.mime.text import MIMEText
from datetime import datetime, timedelta
from typing import Optional, List

import bcrypt
import jwt
import requests
from bson import ObjectId
from bson.errors import InvalidId
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from pymongo import MongoClient


load_dotenv()

app = FastAPI(title="IWS.LK Backend")

# ---------------- Environment ----------------
MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "iws_db")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

SECRET_KEY = os.getenv("SECRET_KEY", "change_this_secret_key")
ALGORITHM = os.getenv("ALGORITHM", "HS256")

MAIL_USERNAME = os.getenv("MAIL_USERNAME")
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
MAIL_FROM = os.getenv("MAIL_FROM", MAIL_USERNAME)

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

# ---------------- CORS ----------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        FRONTEND_URL,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- MongoDB ----------------
client = MongoClient(MONGODB_URL)
db = client[DATABASE_NAME]

users_collection = db["users"]
tasks_collection = db["tasks"]
applications_collection = db["applications"]
notifications_collection = db["notifications"]
messages_collection = db["messages"]

# ---------------- Magic Login Temp Store ----------------
magic_tokens = {}


# ---------------- Helpers ----------------
def now_iso():
    return datetime.utcnow().isoformat()


def generate_otp():
    return str(random.randint(100000, 999999))


def send_email(to_email: str, subject: str, body: str):
    if not MAIL_USERNAME or not MAIL_PASSWORD:
        raise HTTPException(status_code=500, detail="Mail configuration missing")

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = MAIL_FROM
    msg["To"] = to_email

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(MAIL_USERNAME, MAIL_PASSWORD)
        server.sendmail(MAIL_FROM, to_email, msg.as_string())
        server.quit()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Email sending failed: {str(e)}")


def parse_object_id(id_value: str):
    try:
        return ObjectId(id_value)
    except InvalidId:
        raise HTTPException(status_code=400, detail="Invalid ID")


def serialize_user(user: dict):
    return {
        "id": str(user["_id"]),
        "first_name": user.get("first_name", ""),
        "last_name": user.get("last_name", ""),
        "name": f"{user.get('first_name', '')} {user.get('last_name', '')}".strip(),
        "email": user.get("email", ""),
        "role": user.get("role", ""),
        "phone": user.get("phone", ""),
        "district": user.get("district", ""),
        "town": user.get("town", ""),
        "status": user.get("status", "Pending"),
        "email_verified": user.get("email_verified", False),
        "created_at": user.get("created_at", ""),
    }


def serialize_task(task: dict, include_private: bool = False):
    data = {
        "id": str(task["_id"]),
        "title": task.get("title", ""),
        "category": task.get("category", ""),
        "budget": task.get("budget", ""),
        "location": task.get("location", ""),
        "description": task.get("description", ""),
        "status": task.get("status", "Open"),
        "town": task.get("town", ""),
        "district": task.get("district", ""),
        "address": task.get("address", ""),
        "urgency": task.get("urgency", "Not specified"),
        "ownerName": task.get("owner_name", "Client"),
        "assignedWorkerId": task.get("assigned_worker_id"),
        "assignedWorkerName": task.get("assigned_worker_name"),
        "createdAt": task.get("created_at", ""),
        "completedAt": task.get("completed_at", ""),
    }

    if include_private:
        data.update({
            "clientId": task.get("client_id"),
            "clientEmail": task.get("client_email", ""),
            "clientPhone": task.get("client_phone", ""),
            "contact_number": task.get("contact_number", ""),
        })

    return data


def serialize_application(application: dict):
    return {
        "id": str(application["_id"]),
        "taskId": application.get("task_id"),
        "workerId": application.get("worker_id"),
        "workerName": application.get("worker_name", ""),
        "workerEmail": application.get("worker_email", ""),
        "workerPhone": application.get("worker_phone", ""),
        "clientId": application.get("client_id"),
        "title": application.get("title", ""),
        "category": application.get("category", ""),
        "budget": application.get("budget", ""),
        "location": application.get("location", ""),
        "status": application.get("status", "APPLIED"),
        "appliedAt": application.get("applied_at", ""),
    }


def create_token(user: dict):
    payload = {
        "sub": user["email"],
        "role": user["role"],
        "exp": datetime.utcnow() + timedelta(hours=24),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(authorization: Optional[str] = Header(None)):
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization format")

    token = authorization.split(" ")[1]

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email = payload.get("sub")

        if not email:
            raise HTTPException(status_code=401, detail="Invalid token")

        user = users_collection.find_one({"email": email.lower()})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")

        return user

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


def require_roles(allowed_roles: List[str]):
    allowed_roles_upper = [role.upper() for role in allowed_roles]

    def role_checker(current_user: dict = Depends(get_current_user)):
        role = str(current_user.get("role", "")).upper()
        if role not in allowed_roles_upper:
            raise HTTPException(status_code=403, detail="Access denied")
        return current_user

    return role_checker


def create_notification(user_id: str, message: str, type_: str = "GENERAL"):
    if not user_id:
        return

    notifications_collection.insert_one({
        "user_id": user_id,
        "message": message,
        "type": type_,
        "read": False,
        "created_at": now_iso(),
    })


def notify_admins(message: str, type_: str = "ADMIN"):
    admins = users_collection.find({"role": "ADMIN"})
    for admin in admins:
        create_notification(str(admin["_id"]), message, type_)


def get_chat_fallback_reply(message: str, user_role: str):
    text = message.lower()

    if "post task" in text or "create task" in text or "task post" in text:
        return "To post a task, go to Client Dashboard > Post Task, fill the details, and submit."

    if "apply" in text or "job" in text:
        return "To apply for a job, open Available Tasks and click Apply."

    if "dashboard" in text:
        return f"Your {user_role.lower()} dashboard shows your stats, tasks, jobs, and activity."

    if "profile" in text:
        return "You can update your profile from the Profile page."

    return "AI is temporarily unavailable. I can still help with posting tasks, applying jobs, dashboard, profile, and notifications."


# ---------------- Models ----------------
class RegisterRequest(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: str
    role: str
    district: str
    town: str
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class VerifyOtpRequest(BaseModel):
    email: EmailStr
    otp: str


class ResendOtpRequest(BaseModel):
    email: EmailStr


class TaskRequest(BaseModel):
    title: str
    category: str
    budget: str
    location: str
    description: Optional[str] = ""
    town: Optional[str] = ""
    district: Optional[str] = ""
    address: Optional[str] = ""
    contact_number: Optional[str] = ""
    urgency: Optional[str] = "Not specified"


class UpdateProfileRequest(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    district: Optional[str] = None
    town: Optional[str] = None


class ChatRequest(BaseModel):
    message: str


class MagicLinkEmailRequest(BaseModel):
    email: EmailStr


class MagicLinkVerifyRequest(BaseModel):
    token: str


class MessageRequest(BaseModel):
    task_id: str
    receiver_id: str
    text: str


# ---------------- Root ----------------
@app.get("/")
def home():
    return {"message": "IWS.LK backend running successfully"}


# ---------------- Auth ----------------
@app.post("/auth/register")
def register_user(data: RegisterRequest):
    email = data.email.lower().strip()
    role = data.role.upper().strip()

    if role == "ADMIN":
        raise HTTPException(status_code=403, detail="Admin registration is not allowed")

    if role not in ["CLIENT", "WORKER"]:
        raise HTTPException(status_code=400, detail="Invalid role")

    existing_user = users_collection.find_one({"email": email})
    if existing_user:
        raise HTTPException(status_code=400, detail="User already exists")

    hashed_password = bcrypt.hashpw(data.password.encode("utf-8"), bcrypt.gensalt())

    otp = generate_otp()
    otp_expiry = datetime.utcnow() + timedelta(minutes=10)

    new_user = {
        "first_name": data.first_name.strip(),
        "last_name": data.last_name.strip(),
        "email": email,
        "phone": data.phone.strip(),
        "role": role,
        "district": data.district.strip(),
        "town": data.town.strip(),
        "password": hashed_password,
        "created_at": now_iso(),
        "status": "Pending",
        "email_verified": False,
        "otp": otp,
        "otp_expiry": otp_expiry,
    }

    result = users_collection.insert_one(new_user)

    send_email(
        email,
        "IWS.LK Email Verification OTP",
        f"Hello {new_user['first_name']},\n\n"
        f"Your IWS.LK verification OTP is: {otp}\n\n"
        f"This OTP will expire in 10 minutes.\n\n"
        f"Thank you,\nIWS.LK Team"
    )

    notify_admins(
        f"New {role} registered: {new_user['first_name']} {new_user['last_name']}",
        "USER"
    )

    return {
        "message": "Account created successfully. OTP sent to your email.",
        "user_id": str(result.inserted_id),
        "email": email,
        "requires_verification": True,
    }


@app.post("/auth/verify-otp")
def verify_otp(data: VerifyOtpRequest):
    email = data.email.lower().strip()
    otp = data.otp.strip()

    user = users_collection.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.get("email_verified", False):
        return {"message": "Email already verified"}

    saved_otp = user.get("otp")
    otp_expiry = user.get("otp_expiry")

    if not saved_otp or not otp_expiry:
        raise HTTPException(status_code=400, detail="OTP not found. Please resend OTP.")

    if datetime.utcnow() > otp_expiry:
        raise HTTPException(status_code=400, detail="OTP expired. Please resend OTP.")

    if saved_otp != otp:
        raise HTTPException(status_code=400, detail="Invalid OTP")

    users_collection.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "email_verified": True,
                "status": "Active",
                "verified_at": now_iso(),
            },
            "$unset": {
                "otp": "",
                "otp_expiry": "",
            },
        },
    )

    return {"message": "Email verified successfully. You can now login."}


@app.post("/auth/resend-otp")
def resend_otp(data: ResendOtpRequest):
    email = data.email.lower().strip()

    user = users_collection.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.get("email_verified", False):
        return {"message": "Email already verified"}

    otp = generate_otp()
    otp_expiry = datetime.utcnow() + timedelta(minutes=10)

    users_collection.update_one(
        {"email": email},
        {"$set": {"otp": otp, "otp_expiry": otp_expiry}},
    )

    send_email(
        email,
        "IWS.LK New Verification OTP",
        f"Hello,\n\nYour new OTP is: {otp}\n\nThis OTP will expire in 10 minutes."
    )

    return {"message": "New OTP sent successfully"}


@app.post("/auth/login")
def login_user(data: LoginRequest):
    user = users_collection.find_one({"email": data.email.lower().strip()})

    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    stored_password = user.get("password")

    if not stored_password:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if isinstance(stored_password, str):
        stored_password = stored_password.encode("utf-8")

    if not bcrypt.checkpw(data.password.encode("utf-8"), stored_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    if not user.get("email_verified", False):
        raise HTTPException(status_code=403, detail="Please verify your email before login")

    token = create_token(user)

    return {
        "message": "Login successful",
        "token": token,
        "access_token": token,
        "user": serialize_user(user),
    }


@app.get("/auth/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return serialize_user(current_user)


@app.post("/auth/send-magic-link")
def send_magic_link(data: MagicLinkEmailRequest):
    email = data.email.lower().strip()

    user = users_collection.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if not user.get("email_verified", False):
        raise HTTPException(status_code=403, detail="Please verify your email first")

    token = secrets.token_urlsafe(32)
    magic_tokens[token] = {
        "email": email,
        "expires": datetime.utcnow() + timedelta(minutes=10),
    }

    magic_link = f"{FRONTEND_URL}/magic-login?token={token}"

    send_email(
        email,
        "IWS.LK Magic Login Link",
        f"Hello,\n\nClick this link to login:\n{magic_link}\n\nThis link expires in 10 minutes."
    )

    return {"message": "Magic link sent successfully. Check your email."}


@app.post("/auth/verify-magic-link")
def verify_magic_link(data: MagicLinkVerifyRequest):
    token = data.token.strip()

    if token not in magic_tokens:
        raise HTTPException(status_code=400, detail="Invalid token")

    record = magic_tokens[token]

    if record["expires"] < datetime.utcnow():
        del magic_tokens[token]
        raise HTTPException(status_code=400, detail="Token expired")

    user = users_collection.find_one({"email": record["email"]})
    if not user:
        del magic_tokens[token]
        raise HTTPException(status_code=404, detail="User not found")

    jwt_token = create_token(user)
    del magic_tokens[token]

    return {
        "message": "Magic link login successful",
        "token": jwt_token,
        "access_token": jwt_token,
        "user": serialize_user(user),
    }


# ---------------- Profile ----------------
@app.put("/user/profile")
def update_profile(
    data: UpdateProfileRequest,
    current_user: dict = Depends(get_current_user)
):
    update_data = {}

    if data.first_name is not None:
        update_data["first_name"] = data.first_name.strip()
    if data.last_name is not None:
        update_data["last_name"] = data.last_name.strip()
    if data.phone is not None:
        update_data["phone"] = data.phone.strip()
    if data.district is not None:
        update_data["district"] = data.district.strip()
    if data.town is not None:
        update_data["town"] = data.town.strip()

    if not update_data:
        raise HTTPException(status_code=400, detail="No profile data provided")

    users_collection.update_one({"_id": current_user["_id"]}, {"$set": update_data})

    updated_user = users_collection.find_one({"_id": current_user["_id"]})
    return {"message": "Profile updated successfully", "user": serialize_user(updated_user)}


# ---------------- Client Routes ----------------
@app.get("/client/dashboard")
def client_dashboard(current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))):
    client_id = str(current_user["_id"])

    query = {} if current_user.get("role") == "ADMIN" else {"client_id": client_id}
    client_tasks = list(tasks_collection.find(query))

    return {
        "stats": {
            "tasksPosted": len(client_tasks),
            "openTasks": sum(1 for t in client_tasks if t.get("status") == "Open"),
            "assignedTasks": sum(1 for t in client_tasks if t.get("status") == "Assigned"),
            "completedTasks": sum(1 for t in client_tasks if t.get("status") == "Completed"),
            "pendingApplications": applications_collection.count_documents(
                {} if current_user.get("role") == "ADMIN" else {
                    "client_id": client_id,
                    "status": "APPLIED",
                }
            ),
        }
    }


@app.get("/client/tasks")
def get_client_tasks(current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))):
    client_id = str(current_user["_id"])
    query = {} if current_user.get("role") == "ADMIN" else {"client_id": client_id}

    tasks = []
    for task in tasks_collection.find(query).sort("created_at", -1):
        tasks.append(serialize_task(task, include_private=True))

    return tasks


@app.get("/tasks/my-tasks")
def get_my_tasks(current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))):
    return get_client_tasks(current_user)


@app.post("/client/tasks")
def create_task_client_route(
    data: TaskRequest,
    current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))
):
    return create_task_common(data, current_user)


@app.post("/tasks/")
def create_task_general_route(
    data: TaskRequest,
    current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))
):
    return create_task_common(data, current_user)


def create_task_common(data: TaskRequest, current_user: dict):
    title = data.title.strip()
    category = data.category.strip()
    budget = str(data.budget).strip()
    location = data.location.strip()
    description = data.description.strip() if data.description else ""

    if not title:
        raise HTTPException(status_code=400, detail="Title is required")
    if not category:
        raise HTTPException(status_code=400, detail="Category is required")
    if not budget:
        raise HTTPException(status_code=400, detail="Budget is required")
    if not description:
        raise HTTPException(status_code=400, detail="Description is required")

    owner_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()

    new_task = {
        "title": title,
        "category": category,
        "budget": budget,
        "location": location,
        "description": description,
        "town": data.town.strip() if data.town else current_user.get("town", ""),
        "district": data.district.strip() if data.district else current_user.get("district", ""),
        "address": data.address.strip() if data.address else "",
        "contact_number": data.contact_number.strip() if data.contact_number else current_user.get("phone", ""),
        "urgency": data.urgency.strip() if data.urgency else "Not specified",

        "status": "Open",
        "client_id": str(current_user["_id"]),
        "client_email": current_user.get("email", ""),
        "client_phone": current_user.get("phone", ""),
        "owner_name": owner_name or "Client",

        "assigned_worker_id": None,
        "assigned_worker_name": None,
        "created_at": now_iso(),
    }

    result = tasks_collection.insert_one(new_task)

    notify_admins(f"New task posted: {new_task['title']}", "TASK")

    return {
        "message": "Task created successfully",
        "id": str(result.inserted_id),
        "task": serialize_task({**new_task, "_id": result.inserted_id}, include_private=True),
    }


@app.get("/client/tasks/{task_id}/applications")
def get_applications_for_task(
    task_id: str,
    current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if current_user.get("role") != "ADMIN" and task.get("client_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")

    applications = []
    for app_item in applications_collection.find({"task_id": task_id}).sort("applied_at", -1):
        applications.append(serialize_application(app_item))

    return applications


@app.put("/client/applications/{application_id}/accept")
def accept_application(
    application_id: str,
    current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))
):
    application = applications_collection.find_one({"_id": parse_object_id(application_id)})
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    if current_user.get("role") != "ADMIN" and application.get("client_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")

    task_id = application.get("task_id")
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    applications_collection.update_one(
        {"_id": application["_id"]},
        {"$set": {"status": "ACCEPTED"}}
    )

    applications_collection.update_many(
        {"task_id": task_id, "_id": {"$ne": application["_id"]}},
        {"$set": {"status": "REJECTED"}}
    )

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {
            "$set": {
                "status": "Assigned",
                "assigned_worker_id": application.get("worker_id"),
                "assigned_worker_name": application.get("worker_name"),
            }
        }
    )

    create_notification(
        application.get("worker_id"),
        f"Your application for '{application.get('title')}' was accepted.",
        "APPLICATION"
    )

    return {"message": "Application accepted successfully"}


@app.put("/client/applications/{application_id}/reject")
def reject_application(
    application_id: str,
    current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))
):
    application = applications_collection.find_one({"_id": parse_object_id(application_id)})
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")

    if current_user.get("role") != "ADMIN" and application.get("client_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")

    applications_collection.update_one(
        {"_id": application["_id"]},
        {"$set": {"status": "REJECTED"}}
    )

    create_notification(
        application.get("worker_id"),
        f"Your application for '{application.get('title')}' was rejected.",
        "APPLICATION"
    )

    return {"message": "Application rejected successfully"}


@app.get("/client/top-workers")
def get_top_workers(current_user: dict = Depends(require_roles(["CLIENT", "ADMIN"]))):
    workers = []

    for worker in users_collection.find({"role": "WORKER"}).limit(5):
        workers.append({
            "id": str(worker["_id"]),
            "name": f"{worker.get('first_name', '')} {worker.get('last_name', '')}".strip(),
            "district": worker.get("district", ""),
            "town": worker.get("town", ""),
            "skill": "General Service",
            "rating": 4.5,
        })

    return workers


# ---------------- Worker Routes ----------------
@app.get("/worker/dashboard")
def worker_dashboard(current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))):
    worker_id = str(current_user["_id"])

    return {
        "stats": {
            "availableJobs": tasks_collection.count_documents({"status": "Open"}),
            "appliedJobs": applications_collection.count_documents({"worker_id": worker_id}),
            "assignedJobs": tasks_collection.count_documents({
                "assigned_worker_id": worker_id,
                "status": "Assigned",
            }),
            "completedJobs": tasks_collection.count_documents({
                "assigned_worker_id": worker_id,
                "status": "Completed",
            }),
            "averageRating": 4.8,
        }
    }


@app.get("/worker/tasks")
def get_worker_tasks(current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))):
    tasks = []

    for task in tasks_collection.find({"status": "Open"}).sort("created_at", -1):
        tasks.append(serialize_task(task, include_private=False))

    return tasks


@app.get("/tasks/")
def get_public_tasks(current_user: Optional[str] = Header(None)):
    tasks = []

    for task in tasks_collection.find({"status": "Open"}).sort("created_at", -1):
        tasks.append(serialize_task(task, include_private=False))

    return tasks


@app.post("/worker/tasks/{task_id}/apply")
def apply_for_task(
    task_id: str,
    current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.get("status") != "Open":
        raise HTTPException(status_code=400, detail="Task is not open for applications")

    worker_id = str(current_user["_id"])

    if task.get("client_id") == worker_id:
        raise HTTPException(status_code=400, detail="You cannot apply for your own task")

    existing_application = applications_collection.find_one({
        "task_id": task_id,
        "worker_id": worker_id,
    })

    if existing_application:
        raise HTTPException(status_code=400, detail="You already applied for this task")

    worker_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()

    new_application = {
        "task_id": task_id,
        "worker_id": worker_id,
        "worker_name": worker_name,
        "worker_email": current_user.get("email", ""),
        "worker_phone": current_user.get("phone", ""),
        "client_id": task.get("client_id"),
        "title": task.get("title", ""),
        "category": task.get("category", ""),
        "budget": task.get("budget", ""),
        "location": task.get("location", ""),
        "status": "APPLIED",
        "applied_at": now_iso(),
    }

    applications_collection.insert_one(new_application)

    create_notification(
        task.get("client_id"),
        f"{worker_name} applied for your task '{task.get('title')}'.",
        "APPLICATION"
    )

    notify_admins(f"{worker_name} applied for task '{task.get('title')}'.", "APPLICATION")

    return {"message": "Applied successfully"}


@app.post("/tasks/{task_id}/apply")
def apply_for_task_alias(
    task_id: str,
    current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))
):
    return apply_for_task(task_id, current_user)


@app.get("/worker/applications")
def get_worker_applications(current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))):
    worker_id = str(current_user["_id"])
    applications = []

    for app_item in applications_collection.find({"worker_id": worker_id}).sort("applied_at", -1):
        applications.append(serialize_application(app_item))

    return applications


@app.get("/tasks/my-applications")
def get_worker_applications_alias(current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))):
    return get_worker_applications(current_user)


@app.get("/worker/assigned-jobs")
def get_assigned_jobs(current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))):
    worker_id = str(current_user["_id"])
    jobs = []

    for task in tasks_collection.find({"assigned_worker_id": worker_id}).sort("created_at", -1):
        task_data = serialize_task(task, include_private=True)
        task_data["clientName"] = task.get("owner_name", "Client")
        jobs.append(task_data)

    return jobs


@app.put("/worker/jobs/{task_id}/complete")
def mark_job_complete(
    task_id: str,
    current_user: dict = Depends(require_roles(["WORKER", "ADMIN"]))
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if current_user.get("role") != "ADMIN" and task.get("assigned_worker_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")

    tasks_collection.update_one(
        {"_id": task["_id"]},
        {"$set": {"status": "Completed", "completed_at": now_iso()}}
    )

    create_notification(
        task.get("client_id"),
        f"Task '{task.get('title')}' was marked as completed.",
        "TASK"
    )

    return {"message": "Job marked as complete"}


# ---------------- Admin Routes ----------------
@app.get("/admin/dashboard")
def admin_dashboard(current_user: dict = Depends(require_roles(["ADMIN"]))):
    return {
        "stats": {
            "totalUsers": users_collection.count_documents({}),
            "totalClients": users_collection.count_documents({"role": "CLIENT"}),
            "totalWorkers": users_collection.count_documents({"role": "WORKER"}),
            "totalAdmins": users_collection.count_documents({"role": "ADMIN"}),
            "totalTasks": tasks_collection.count_documents({}),
            "openTasks": tasks_collection.count_documents({"status": "Open"}),
            "assignedTasks": tasks_collection.count_documents({"status": "Assigned"}),
            "completedTasks": tasks_collection.count_documents({"status": "Completed"}),
            "totalApplications": applications_collection.count_documents({}),
        }
    }


@app.get("/admin/users")
def get_all_users(current_user: dict = Depends(require_roles(["ADMIN"]))):
    users = []

    for user in users_collection.find().sort("created_at", -1):
        users.append(serialize_user(user))

    return users


@app.get("/admin/tasks")
def get_all_tasks(current_user: dict = Depends(require_roles(["ADMIN"]))):
    tasks = []

    for task in tasks_collection.find().sort("created_at", -1):
        tasks.append(serialize_task(task, include_private=True))

    return tasks


@app.get("/admin/applications")
def get_all_applications(current_user: dict = Depends(require_roles(["ADMIN"]))):
    applications = []

    for app_item in applications_collection.find().sort("applied_at", -1):
        applications.append(serialize_application(app_item))

    return applications


# ---------------- Notifications ----------------
@app.get("/notifications")
def get_notifications(current_user: dict = Depends(get_current_user)):
    user_id = str(current_user["_id"])
    notifications = []

    for item in notifications_collection.find({"user_id": user_id}).sort("created_at", -1):
        notifications.append({
            "id": str(item["_id"]),
            "message": item.get("message", ""),
            "type": item.get("type", ""),
            "read": item.get("read", False),
            "createdAt": item.get("created_at", ""),
        })

    return notifications


@app.put("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user)
):
    notification = notifications_collection.find_one({"_id": parse_object_id(notification_id)})
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    if notification.get("user_id") != str(current_user["_id"]):
        raise HTTPException(status_code=403, detail="Access denied")

    notifications_collection.update_one(
        {"_id": notification["_id"]},
        {"$set": {"read": True}}
    )

    return {"message": "Notification marked as read"}


# ---------------- AI ChatBot (OLLAMA + FALLBACK) ----------------
@app.post("/chat/")
def chat_with_bot(data: ChatRequest, current_user: dict = Depends(get_current_user)):
    message = data.message.strip()

    if not message:
        raise HTTPException(status_code=400, detail="Message required")

    user_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()
    user_role = current_user.get("role", "USER")

    # Get latest open tasks as context for the assistant
    tasks = list(tasks_collection.find({"status": "Open"}).sort("created_at", -1).limit(5))

    context = ""
    for task in tasks:
        context += (
            f"Title: {task.get('title', '')}\n"
            f"Category: {task.get('category', '')}\n"
            f"Budget: Rs.{task.get('budget', '')}\n"
            f"District: {task.get('district', '')}\n"
            f"Town: {task.get('town', '')}\n\n"
        )

    prompt = f"""
You are IWS.LK AI Assistant for a Sri Lankan service marketplace.

User details:
Name: {user_name or 'Unknown'}
Role: {user_role}

Available open jobs:
{context or 'No open jobs available right now.'}

User message:
{message}

Reply clearly and practically. You can reply in English, Tamil, or Sinhala based on the user's message.
"""

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
            },
            timeout=30,
        )

        if response.status_code != 200:
            return {"reply": get_chat_fallback_reply(message, user_role)}

        result = response.json()
        reply = result.get("response", "").strip()

        if not reply:
            return {"reply": get_chat_fallback_reply(message, user_role)}

        return {"reply": reply}

    except Exception as e:
        print("Ollama chat error:", str(e))
        return {"reply": get_chat_fallback_reply(message, user_role)}


# ---------------- User-to-User Chat ----------------
@app.post("/chat/send")
def send_message(
    data: MessageRequest,
    current_user: dict = Depends(get_current_user)
):
    receiver = users_collection.find_one({"_id": parse_object_id(data.receiver_id)})
    if not receiver:
        raise HTTPException(status_code=404, detail="Receiver not found")

    task = tasks_collection.find_one({"_id": parse_object_id(data.task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    current_user_id = str(current_user["_id"])
    role = current_user.get("role")

    allowed = False

    if role == "ADMIN":
        allowed = True
    elif task.get("client_id") == current_user_id:
        allowed = True
    elif task.get("assigned_worker_id") == current_user_id:
        allowed = True
    else:
        application = applications_collection.find_one({
            "task_id": data.task_id,
            "worker_id": current_user_id,
        })
        if application:
            allowed = True

    if not allowed:
        raise HTTPException(status_code=403, detail="Access denied")

    text = data.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Message text required")

    message_doc = {
        "task_id": data.task_id,
        "sender_id": current_user_id,
        "receiver_id": data.receiver_id,
        "text": text,
        "created_at": now_iso(),
    }

    messages_collection.insert_one(message_doc)

    sender_name = f"{current_user.get('first_name', '')} {current_user.get('last_name', '')}".strip()

    create_notification(
        data.receiver_id,
        f"New message from {sender_name or 'User'}",
        "CHAT"
    )

    return {"message": "Message sent successfully"}


@app.get("/chat/{task_id}")
def get_messages(
    task_id: str,
    current_user: dict = Depends(get_current_user)
):
    task = tasks_collection.find_one({"_id": parse_object_id(task_id)})
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    user_id = str(current_user["_id"])
    role = current_user.get("role")

    allowed = False

    if role == "ADMIN":
        allowed = True
    elif task.get("client_id") == user_id:
        allowed = True
    elif task.get("assigned_worker_id") == user_id:
        allowed = True
    else:
        application = applications_collection.find_one({
            "task_id": task_id,
            "worker_id": user_id,
        })
        if application:
            allowed = True

    if not allowed:
        raise HTTPException(status_code=403, detail="Access denied")

    messages = []

    query = {"task_id": task_id}
    if role != "ADMIN":
        query["$or"] = [
            {"sender_id": user_id},
            {"receiver_id": user_id},
        ]

    for msg in messages_collection.find(query).sort("created_at", 1):
        messages.append({
            "id": str(msg["_id"]),
            "senderId": msg.get("sender_id"),
            "receiverId": msg.get("receiver_id"),
            "text": msg.get("text"),
            "createdAt": msg.get("created_at"),
        })

    return messages