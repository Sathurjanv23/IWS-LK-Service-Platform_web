"""
Secure Bootstrap Administrator Creation CLI Script for IWS.LK Platform.
Usage:
    cd backend
    python -m scripts.create_admin
"""

import sys
import getpass
from datetime import datetime

from app.database import users_collection, audit_collection
from app.utils.auth import hash_password
from app.schemas.user_schema import validate_password_strength


def create_bootstrap_admin():
    print("==================================================")
    print("      IWS.LK - Bootstrap Administrator Setup      ")
    print("==================================================")

    first_name = input("Enter Admin First Name: ").strip()
    if not first_name:
        print("Error: First name cannot be empty.")
        sys.exit(1)

    last_name = input("Enter Admin Last Name: ").strip()
    email = input("Enter Admin Email Address: ").strip().lower()

    if not email or "@" not in email:
        print("Error: A valid email address is required.")
        sys.exit(1)

    # Check for existing user
    existing = users_collection.find_one({"email": email})
    if existing:
        print(f"Error: A user with email '{email}' already exists. Overwrite is not permitted.")
        sys.exit(1)

    role_input = input("Select Role [1: SUPER_ADMIN (default), 2: ADMIN, 3: SUPPORT_ADMIN]: ").strip()
    role_map = {"1": "SUPER_ADMIN", "2": "ADMIN", "3": "SUPPORT_ADMIN", "": "SUPER_ADMIN"}
    admin_role = role_map.get(role_input, "SUPER_ADMIN")

    password = getpass.getpass("Enter Strong Admin Password (hidden): ").strip()
    confirm_password = getpass.getpass("Confirm Admin Password (hidden): ").strip()

    if password != confirm_password:
        print("Error: Passwords do not match.")
        sys.exit(1)

    try:
        validate_password_strength(password)
    except ValueError as exc:
        print(f"Password Error: {exc}")
        sys.exit(1)

    # Create secure admin user record
    hashed = hash_password(password)
    admin_doc = {
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "name": f"{first_name} {last_name}".strip(),
        "role": "ADMIN",
        "admin_role": admin_role,
        "status": "Active",
        "email_verified": True,
        "phone": "0770000000",
        "district": "Colombo",
        "town": "Colombo",
        "password": hashed,
        "failed_login_attempts": 0,
        "locked_until": None,
        "created_at": datetime.utcnow(),
        "created_by": "CLI_BOOTSTRAP",
    }

    result = users_collection.insert_one(admin_doc)

    # Insert audit record
    audit_collection.insert_one({
        "admin_id": str(result.inserted_id),
        "action": "BOOTSTRAP_ADMIN_CREATED",
        "email": email,
        "role": admin_role,
        "created_at": datetime.utcnow(),
    })

    print("\n==================================================")
    print(f" Success! Administrator '{email}' created.")
    print(f" Role: {admin_role}")
    print(f" You can now log in at http://localhost:5173/admin/login")
    print("==================================================")


if __name__ == "__main__":
    create_bootstrap_admin()
