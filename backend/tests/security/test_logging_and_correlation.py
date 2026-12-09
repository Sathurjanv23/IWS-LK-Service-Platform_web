"""Security tests for structured logging redaction, correlation ID validation, and log injection prevention."""

import json
import logging

from app.bootstrap.app_factory import create_app
from app.core.settings import build_settings
from app.infrastructure.observability.logging import JsonLogFormatter, redact_sensitive, sanitize_correlation_id
from fastapi.testclient import TestClient


def test_secret_redaction_and_log_injection_sanitization():
    raw = "Authorization=Bearer eyJhbGciOiJIUzI1NiJ9.abc password=MySecret123 otp=998877\nFAKE LOG"
    redacted = redact_sensitive(raw)
    assert "eyJhbGciOiJIUzI1NiJ9" not in redacted
    assert "MySecret123" not in redacted
    assert "998877" not in redacted
    assert "\n" not in redacted
    assert "***REDACTED***" in redacted

    record = logging.LogRecord("test", logging.INFO, __file__, 1, "secret=top_secret", (), None)
    formatted = json.loads(JsonLogFormatter().format(record))
    assert "top_secret" not in formatted["message"]


def test_correlation_id_middleware_and_validation():
    cfg = build_settings({"APP_ENV": "testing", "SECRET_KEY": "k" * 64})
    app = create_app(cfg, init_db_on_startup=False)

    @app.get("/_test/cid")
    def _cid():
        return {"ok": True}

    client = TestClient(app)
    res_valid = client.get("/_test/cid", headers={"X-Correlation-ID": "req-12345"})
    assert res_valid.status_code == 200
    assert res_valid.headers["x-correlation-id"] == "req-12345"

    # Reject log-injection attempt in X-Correlation-ID and generate safe UUID
    assert sanitize_correlation_id("bad\nid") is None
    res_bad = client.get("/_test/cid", headers={"X-Correlation-ID": "bad id;evil"})
    assert res_bad.headers["x-correlation-id"] != "bad id;evil"
    assert len(res_bad.headers["x-correlation-id"]) >= 32
