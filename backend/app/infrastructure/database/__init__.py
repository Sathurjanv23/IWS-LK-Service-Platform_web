"""Database infrastructure exports (pure, no back-import to app.database)."""

from app.infrastructure.database.mongo import (
    MongoDatabaseManager,
    ensure_indexes,
    translate_mongo_error,
)

__all__ = [
    "MongoDatabaseManager",
    "ensure_indexes",
    "translate_mongo_error",
]
