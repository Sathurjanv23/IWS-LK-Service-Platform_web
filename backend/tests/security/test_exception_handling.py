"""Security and mapping tests for global exception handling."""

from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.bootstrap.app_factory import create_app
from app.core.settings import build_settings
from app.shared.errors import (
    AuthenticationError,
    AuthorizationError,
    InvalidStateTransitionError,
    NotFoundError,
)


def test_domain_exceptions_and_500_redaction():
    cfg = build_settings({"APP_ENV": "testing", "SECRET_KEY": "k" * 64})
    test_app = create_app(cfg, init_db_on_startup=False)

    class Item(BaseModel):
        count: int

    @test_app.get("/_test/not-found")
    def _nf():
        raise NotFoundError("Task missing")

    @test_app.get("/_test/auth")
    def _au():
        raise AuthenticationError("Token invalid")

    @test_app.get("/_test/forbidden")
    def _fb():
        raise AuthorizationError("Forbidden")

    @test_app.get("/_test/transition")
    def _tr():
        raise InvalidStateTransitionError("Cannot reopen")

    @test_app.get("/_test/crash")
    def _cr():
        raise RuntimeError("mongodb://admin:supersecret@10.0.0.1:27017/prod")

    @test_app.post("/api/v1/_test/validate")
    def _val(item: Item):
        return item

    client = TestClient(test_app, raise_server_exceptions=False)
    r_nf = client.get("/_test/not-found")
    assert r_nf.status_code == 404 and r_nf.json()["code"] == "resource_not_found"
    assert client.get("/_test/auth").status_code == 401
    assert client.get("/_test/forbidden").status_code == 403
    assert client.get("/_test/transition").status_code == 409

    r_val = client.post("/api/v1/_test/validate", json={"count": "bad"})
    assert r_val.status_code == 422
    assert r_val.json()["code"] == "validation_error"
    assert len(r_val.json()["validation_errors"]) == 1

    r_crash = client.get("/_test/crash")
    assert r_crash.status_code == 500
    assert "supersecret" not in r_crash.text
    assert "mongodb://" not in r_crash.text
    assert "RuntimeError" not in r_crash.text
    assert r_crash.json()["code"] == "internal_server_error"
