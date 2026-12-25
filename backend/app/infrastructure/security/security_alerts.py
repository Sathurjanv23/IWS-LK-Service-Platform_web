"""Infrastructure dispatcher for suspicious login detection and user security alerts."""

from __future__ import annotations

import html
import logging
from datetime import datetime, timezone
from typing import Any, Callable, List, Optional

from app.infrastructure.database.repositories.session_repository import MongoSessionRepository
from app.modules.identity.session_domain import DeviceMetadata
from app.modules.identity.suspicious_login import (
    KnownDeviceSnapshot,
    SuspiciousLoginAssessment,
    SuspiciousLoginContext,
    evaluate_suspicious_login,
)
from app.utils.helpers import send_email

logger = logging.getLogger(__name__)


def _default_send_email(to_email: str, subject: str, html_body: str) -> bool:
    return bool(send_email(to_email, subject, html_body))


def _persist_and_send_alert(
    *,
    db: Any,
    user: dict[str, Any],
    message: str,
    email_subject: str,
    html_body: str,
    now: datetime,
    extra_notification_fields: Optional[dict[str, Any]] = None,
    email_sender: Optional[Callable[[str, str, str], bool]] = None,
) -> None:
    """Persist an in-app SECURITY_ALERT notification and dispatch an isolated email."""
    user_id = str(user["_id"])
    ts = now.astimezone(timezone.utc)
    if db is not None:
        payload: dict[str, Any] = {
            "user_id": user_id,
            "message": message,
            "type": "SECURITY_ALERT",
            "read": False,
            "created_at": ts.isoformat(),
        }
        if extra_notification_fields:
            payload.update(extra_notification_fields)
        try:
            db["notifications"].insert_one(payload)
        except Exception as exc:
            logger.warning("Failed to record security alert notification for user %s: %s", user_id, exc)

    recipient = str(user.get("email") or "").strip()
    if recipient:
        sender = email_sender or _default_send_email
        try:
            sender(recipient, email_subject, html_body)
        except Exception as exc:
            logger.warning("Failed to dispatch security alert email for user %s: %s", user_id, exc)


def notify_security_event(
    *,
    db: Any,
    user: dict[str, Any],
    event_code: str,
    subject: str,
    message: str,
    device: Optional[DeviceMetadata] = None,
    now: Optional[datetime] = None,
    email_sender: Optional[Callable[[str, str, str], bool]] = None,
) -> None:
    """Notify user via in-app SECURITY_ALERT and email after sensitive account changes."""
    ts = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    extra: dict[str, Any] = {"event_code": event_code}
    details: List[str] = [f"<li>Action: {html.escape(message)}</li>"]
    if device is not None:
        extra["device_label"] = device.device_label
        extra["ip_prefix"] = device.ip_prefix
        details.append(f"<li>Device: {html.escape(device.device_label)}</li>")
        details.append(f"<li>Network: {html.escape(device.ip_prefix)}</li>")

    html_body = (
        "<p>An important security update occurred on your IWS.LK account:</p>"
        f"<ul>{''.join(details)}</ul>"
        "<p>If you did not perform this change, sign in immediately or contact support.</p>"
    )
    _persist_and_send_alert(
        db=db,
        user=user,
        message=message,
        email_subject=subject,
        html_body=html_body,
        now=ts,
        extra_notification_fields=extra,
        email_sender=email_sender,
    )


def assess_and_notify_login(
    *,
    db: Any,
    user: dict[str, Any],
    role: str,
    device: DeviceMetadata,
    prior_failed_attempts: int = 0,
    now: Optional[datetime] = None,
    email_sender: Optional[Callable[[str, str, str], bool]] = None,
) -> SuspiciousLoginAssessment:
    """Evaluate current login context against prior device history and emit alerts when novel."""
    user_id = str(user["_id"])
    session_repo = MongoSessionRepository(db)
    prior_sessions = session_repo.list_recent_for_user(user_id, limit=20)
    snapshots = [
        KnownDeviceSnapshot(
            device_label=s.device.device_label,
            ip_prefix=s.device.ip_prefix,
        )
        for s in prior_sessions
    ]

    assessment = evaluate_suspicious_login(
        SuspiciousLoginContext(
            role=role,
            current_device=device,
            prior_devices=snapshots,
            prior_failed_attempts=max(0, int(prior_failed_attempts or 0)),
        )
    )
    if not assessment.suspicious:
        return assessment

    ts = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    safe_device = html.escape(assessment.device_label)
    safe_prefix = html.escape(assessment.ip_prefix)
    safe_reasons = html.escape(", ".join(r.value for r in assessment.reasons))
    html_body = (
        "<p>A new sign-in to your IWS.LK account triggered a security notice:</p>"
        f"<ul><li>Device: {safe_device}</li>"
        f"<li>Network: {safe_prefix}</li>"
        f"<li>Signals: {safe_reasons}</li></ul>"
        "<p>If this was not you, revoke unfamiliar sessions and rotate your credentials immediately.</p>"
    )
    _persist_and_send_alert(
        db=db,
        user=user,
        message=assessment.message,
        email_subject="IWS.LK Security Alert: New Sign-In Detected",
        html_body=html_body,
        now=ts,
        extra_notification_fields={
            "reasons": [r.value for r in assessment.reasons],
            "risk_score": assessment.risk_score,
            "device_label": assessment.device_label,
            "ip_prefix": assessment.ip_prefix,
        },
        email_sender=email_sender,
    )

    return assessment
