"""Tests verifying test database isolation, bounded timeouts, and safe mongomock fixtures."""

from app.config import settings


def test_test_environment_uses_isolated_db_and_bounded_timeouts():
    assert settings.DATABASE_NAME != "iws_db"
    assert settings.database.connect_timeout_ms <= 5000
    assert settings.database.server_selection_timeout_ms <= 5000


def test_isolated_mongo_db_fixture_has_indexes(isolated_mongo_db):
    idx_names = set(isolated_mongo_db["users"].index_information().keys())
    assert any("email" in name for name in idx_names)
    app_idx = set(isolated_mongo_db["applications"].index_information().keys())
    assert any("task_id" in name for name in app_idx)
