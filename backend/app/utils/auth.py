"""
Authentication utilities: password hashing, JWT creation/verification,
FastAPI dependency for the current user.
Uses PyJWT[crypto] exclusively — python-jose and ecdsa have been removed.
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import jwt
from fastapi import Depends, Header, HTTPException
from jwt import ExpiredSignatureError, PyJWTError
from passlib.context import CryptContext

from app.config import settings
from app.database import users_collection

logger = logging.getLogger(__name__)

# ── Password hashing ──────────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    password = password.strip()
    # bcrypt silently truncates at 72 bytes — enforce limit explicitly
    if len(password.encode("utf-8")) > 72:
        password = password[:72]
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    plain = plain.strip()
    if len(plain.encode("utf-8")) > 72:
        plain = plain[:72]
    return pwd_context.verify(plain, hashed)


# ── Token creation ────────────────────────────────────────────────────────────

def create_access_token(
    user_id: str,
    email: str,
    role: str,
    expires_minutes: Optional[int] = None,
) -> str:
    """Create a signed JWT that embeds user_id, email, and role."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(
        minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {
        "sub": user_id,          # subject = user _id string
        "email": email,
        "role": role,
        "iss": "iws.lk",
        "iat": now,
        "exp": expires,
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


# ── Current-user dependency ───────────────────────────────────────────────────

def get_current_user(authorization: Optional[str] = Header(None)) -> dict:
    """
    FastAPI dependency that:
    1. Extracts and verifies the Bearer JWT.
    2. Looks up the full user document from MongoDB.
    3. Raises 401 for any auth failure.
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization format")

    token = authorization.split(" ", 1)[1]

    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    from bson import ObjectId
    from bson.errors import InvalidId
    try:
        user = users_collection.find_one({"_id": ObjectId(user_id)})
    except InvalidId:
        raise HTTPException(status_code=401, detail="Invalid token payload")

    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    if user.get("status") == "Suspended":
        raise HTTPException(status_code=403, detail="Your account has been suspended")

    return user


def require_roles(allowed_roles: List[str]):
    """Dependency factory — restricts an endpoint to specific roles."""
    allowed_upper = [r.upper() for r in allowed_roles]

    def _checker(current_user: dict = Depends(get_current_user)) -> dict:
        role = str(current_user.get("role", "")).upper()
        if role not in allowed_upper:
            raise HTTPException(status_code=403, detail="Access denied")
        return current_user

    return _checker
