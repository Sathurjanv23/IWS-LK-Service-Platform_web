from fastapi import APIRouter, HTTPException
from app.schemas.user_schema import RegisterSchema, LoginSchema
from app.database import users_collection
from app.utils.auth import hash_password, verify_password, create_access_token

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register")
def register_user(user: RegisterSchema):
    existing_user = users_collection.find_one({"email": str(user.email)})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already exists")

    user_data = {
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": str(user.email),
        "phone": user.phone,
        "role": user.role,
        "district": user.district,
        "town": user.town,
        "password": hash_password(user.password),
    }

    result = users_collection.insert_one(user_data)

    return {
        "message": "User registered successfully",
        "user_id": str(result.inserted_id),
    }


@router.post("/login")
def login_user(user: LoginSchema):
    existing_user = users_collection.find_one({"email": str(user.email)})
    if not existing_user:
        raise HTTPException(status_code=404, detail="User not found")

    if not verify_password(user.password, existing_user["password"]):
        raise HTTPException(status_code=401, detail="Invalid password")

    token = create_access_token(
        {
            "email": existing_user["email"],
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
            "town": existing_user.get("town", ""),
        },
    }