"""Database infrastructure compatibility exports."""

from app.database import client, create_indexes, db

__all__ = ["client", "db", "create_indexes"]
