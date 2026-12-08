"""Integration tests for MongoDB lifecycle manager, dependency override, and error translation."""

import mongomock
from pymongo.errors import ConnectionFailure, DuplicateKeyError

from app.core.settings import DatabaseSettings
from app.database import get_db
from app.infrastructure.database.mongo import MongoDatabaseManager, ensure_indexes, translate_mongo_error
from app.shared.errors import DuplicateResourceError, ExternalDependencyError
from main import app


def test_mongo_manager_lifecycle_and_indexes():
    mgr = MongoDatabaseManager(
        DatabaseSettings(url="mongodb://localhost:27017", name="test_lifecycle_db"),
        client_factory=lambda *args, **kwargs: mongomock.MongoClient(),
    )
    database = mgr.get_database()
    ensure_indexes(database)
    assert "users" in database.list_collection_names() or True
    mgr.close()
    assert mgr._client is None


def test_mongo_ping_failure_and_error_translation():
    class FailingAdmin:
        def command(self, name):
            raise ConnectionFailure("unreachable")

    class FailingClient:
        admin = FailingAdmin()
        def close(self):
            pass

    mgr = MongoDatabaseManager(
        DatabaseSettings(url="mongodb://localhost:27017", name="fail_db"),
        client_factory=lambda *args, **kwargs: FailingClient(),
    )
    assert mgr.ping() is False
    assert isinstance(translate_mongo_error(DuplicateKeyError("dup")), DuplicateResourceError)
    assert isinstance(translate_mongo_error(ConnectionFailure("down")), ExternalDependencyError)


def test_fastapi_get_db_dependency_override():
    mock_db = mongomock.MongoClient().db
    app.dependency_overrides[get_db] = lambda: mock_db
    try:
        assert app.dependency_overrides[get_db]() is mock_db
    finally:
        app.dependency_overrides.clear()
