"""SMTP outbound delivery adapter implementing InviteDeliveryPort without logging raw tokens."""

from __future__ import annotations

import logging
from typing import Callable

from app.modules.organizations.invitations import InviteDeliveryPort, OrganizationInviteEntity
from app.utils.helpers import send_email

logger = logging.getLogger(__name__)


class SmtpInviteDeliveryAdapter(InviteDeliveryPort):
    """Dispatches organization invitation emails using URL fragments so secrets stay out of query logs."""

    def __init__(
        self,
        *,
        frontend_url: str,
        email_sender: Callable[..., bool] | None = None,
    ) -> None:
        self._frontend_url = (frontend_url or "http://localhost:5173").rstrip("/")
        self._email_sender = email_sender or send_email

    def send_organization_invite(
        self,
        *,
        invitation: OrganizationInviteEntity,
        organization_name: str,
        raw_token: str,
        invited_by_name: str,
    ) -> bool:
        invite_link = f"{self._frontend_url}/accept-org-invite#token={raw_token}"
        subject = f"IWS.LK — Invitation to join {organization_name}"
        body = (
            f"Hello,\n\n"
            f"{invited_by_name} invited you to join '{organization_name}' as '{invitation.role.value}' on IWS.LK.\n\n"
            f"Accept your invitation securely in your browser:\n{invite_link}\n\n"
            f"This invitation expires at {invitation.expires_at.isoformat()}."
        )
        try:
            return bool(
                self._email_sender(
                    to_email=invitation.invited_email,
                    subject=subject,
                    body=body,
                    raise_on_error=False,
                )
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed dispatching organization invite email %s: %s", invitation.invite_id, exc)
            return False
