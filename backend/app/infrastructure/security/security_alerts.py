"""Infrastructure dispatcher for suspicious login detection and user security alerts."""

from __future__ import annotations

import html
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Optional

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
    if db is not None:
        try:
            db["notifications"].insert_one(
                {
                    "user_id": user_id,
                    "message": assessment.message,
                    "type": "SECURITY_ALERT",
                    "reasons": [r.value for r in assessment.reasons],
                    "risk_score": assessment.risk_score,
                    "device_label": assessment.device_label,
                    "ip_prefix": assessment.ip_prefix,
                    "read": False,
                    "created_at": ts.isoformat(),
                }
            )
        except Exception as exc:
            logger.warning("Failed to record security alert notification for user %s: %s", user_id, exc)

    recipient = str(user.get("email") or "").strip()
    if recipient:
        sender = email_sender or _default_send_email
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
        try:
            sender(recipient, "IWS.LK Security Alert: New Sign-In Detected", html_body)
        except Exception as exc:
            logger.warning("Failed to dispatch suspicious-login email for user %s: %s", user_id, exc)

    return assessment
