"""Global pytest isolation fixtures and MongoDB lifecycle cleanup."""

import os
import mongomock
import pytest

# Guarantee tests never run with default production DB name or fail missing test signing key
os.environ.setdefault("APP_ENV", "testing")
os.environ.setdefault("DATABASE_NAME", "test_iws_db")
os.environ.setdefault(
    "SECRET_KEY",
    "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
)
os.environ.setdefault(
    "OTP_PEPPER",
    "test-pepper-key-that-is-at-least-64-characters-long-for-ci-testing",
)
os.environ.setdefault("DB_CONNECT_TIMEOUT_MS", "3000")
os.environ.setdefault("DB_SERVER_SELECTION_TIMEOUT_MS", "3000")


@pytest.fixture(scope="session", autouse=True)
def close_mongo_manager_after_tests():
    """Ensure global MongoClient connections are closed cleanly at session end."""
    yield
    try:
        from app.database import db_manager
        db_manager.close()
    except Exception:
        pass


@pytest.fixture()
def isolated_mongo_db():
    """Fresh per-test mongomock database with required enterprise indexes."""
    from app.infrastructure.database.mongo import ensure_indexes
    db = mongomock.MongoClient().db
    ensure_indexes(db)
    return db
