"""Unit tests for Task 039 privacy-redacted authentication audit log domain."""

from datetime import datetime, timezone

import pytest
from app.modules.identity.audit_domain import (
    AuthAuditEvent,
    AuthAuditEventType,
    AuthAuditOutcome,
    AuthAuditService,
    mask_email_for_audit,
    sanitize_audit_metadata,
)
from app.shared.errors import ValidationError


class _InMemoryAuditRepo:
    def __init__(self) -> None:
        self.events: list[AuthAuditEvent] = []

    def record_event(self, event: AuthAuditEvent) -> AuthAuditEvent:
        self.events.append(event)
        return event

    def list_for_user(self, user_id: str, *, limit: int = 50) -> list[AuthAuditEvent]:
        return [e for e in self.events if e.user_id == user_id][:limit]


def test_audit_service_masks_ip_email_and_sensitive_metadata():
    repo = _InMemoryAuditRepo()
    svc = AuthAuditService(repo, retention_days=90)

    ev = svc.log_event(
        event_type=AuthAuditEventType.LOGIN_SUCCESS,
        outcome=AuthAuditOutcome.SUCCESS,
        user_id="user-123",
        actor_role="client",
        session_id="sid-1",
        user_agent="Mozilla/5.0 (Windows NT 10.0) Chrome/126.0.0.0",
        ip_address="203.0.113.42",
        email="Nimal.Perera@iws.lk",
        metadata={
            "amr": ["pwd"],
            "access_token": "should-never-store",
            "password": "plaintext-leak",
            "otp_code": "123456",
            "suspicious": False,
        },
        now=datetime(2026, 12, 10, 4, 0, tzinfo=timezone.utc),
    )

    assert ev.actor_role == "CLIENT"
    assert ev.device_label == "Chrome on Windows"
    assert ev.ip_prefix == "203.0.113.0/24"
    assert "203.0.113.42" not in ev.ip_prefix
    assert ev.target_email_masked == "n***@iws.lk"
    assert "Nimal.Perera" not in (ev.target_email_masked or "")
    assert ev.metadata["amr"] == ["pwd"]
    assert ev.metadata["suspicious"] is False
    assert ev.metadata["access_token"] == "[masked]"
    assert ev.metadata["password"] == "[masked]"
    assert ev.metadata["otp_code"] == "[masked]"
    assert (ev.expires_at - ev.created_at).days == 90


def test_audit_helpers_validate_bounds():
    assert mask_email_for_audit("a@b.lk") == "a***@b.lk"
    assert mask_email_for_audit(None) is None
    assert sanitize_audit_metadata(None) == {}
    with pytest.raises(ValidationError):
        AuthAuditService(_InMemoryAuditRepo(), retention_days=0)
