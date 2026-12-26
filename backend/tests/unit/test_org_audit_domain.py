"""Unit tests for organization audit events, actor/scope redaction, and query isolation contracts."""

from datetime import datetime, timezone

import pytest
from app.modules.organizations.audit import (
    OrgAuditEvent,
    OrgAuditEventType,
    OrgAuditQuery,
    OrgAuditRepository,
    mask_email_for_audit,
    redact_org_audit_metadata,
)
from app.shared.errors import ValidationError


def test_redact_org_audit_metadata_strips_tokens_emails_and_secrets():
    assert mask_email_for_audit("Sathurjan.Dev@IWS.LK") == "S***@iws.lk"
    redacted = redact_org_audit_metadata(
        {
            "invite_token": "raw-invite-value-123",
            "token_hash": "abcd1234",
            "authorization": "Bearer synthetic-test-header-value",
            "invited_email": "NewMember@Example.com",
            "note": "Contacted alice.smith@domain.lk about role update",
            "nested": {"otp_pepper": "top-secret", "role": "admin"},
            "new_role": "admin",
        }
    )
    assert redacted["invite_token"] == "[REDACTED]"
    assert redacted["token_hash"] == "[REDACTED]"
    assert redacted["authorization"] == "[REDACTED]"
    assert redacted["invited_email"] == "N***@example.com"
    assert "alice.smith@" not in redacted["note"]
    assert "a***@domain.lk" in redacted["note"]
    assert redacted["nested"]["otp_pepper"] == "[REDACTED]"
    assert redacted["nested"]["role"] == "admin"


def test_org_audit_event_serialization_and_query_bounds():
    ts = datetime(2026, 12, 26, 15, 0, tzinfo=timezone.utc)
    evt = OrgAuditEvent(
        event_id="oae-1",
        organization_id="org-1",
        event_type=OrgAuditEventType.INVITE_CREATED,
        actor_user_id="u-owner",
        target_resource_id="inv-1",
        correlation_id="cid-99",
        occurred_at=ts,
        metadata={"invited_email": "worker@iws.lk", "raw_token": "must-redact"},
    )
    record = evt.to_record()
    assert record["organization_id"] == "org-1"
    assert record["event_type"] == "invite_created"
    assert record["metadata"]["invited_email"] == "w***@iws.lk"
    assert record["metadata"]["raw_token"] == "[REDACTED]"

    q = OrgAuditQuery(organization_id="org-1", page=2, page_size=50, event_type=OrgAuditEventType.MEMBER_JOINED)
    assert q.offset == 50
    with pytest.raises(ValidationError):
        OrgAuditEvent(
            event_id="",
            organization_id="org-1",
            event_type=OrgAuditEventType.TENANT_CREATED,
            actor_user_id="u1",
        )
    with pytest.raises(ValueError):
        OrgAuditQuery(organization_id="org-1", page=1, page_size=200)
    assert isinstance(OrgAuditRepository, object)
