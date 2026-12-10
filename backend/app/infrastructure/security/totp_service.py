"""TOTP provisioning, local SVG QR rendering, and replay-safe verification."""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional, Sequence, Tuple

import pyotp
import segno

from app.infrastructure.security.aesgcm_cipher import SecretEnvelopeCipher
from app.modules.identity.mfa_domain import compute_totp_slot, normalize_totp_code


@dataclass(frozen=True)
class TotpProvisioningBundle:
    """Ephemeral setup payload returned once during authenticated TOTP enrollment."""

    otpauth_uri: str
    qr_svg: str
    manual_entry: str


class TotpService:
    """Manages encrypted TOTP secrets, local SVG QR codes, and single-use time-slot checks."""

    def __init__(self, master_key_material: str, *, issuer: str = "IWS.LK") -> None:
        self._cipher = SecretEnvelopeCipher(master_key_material)
        self._issuer = issuer.strip() or "IWS.LK"

    def generate_provisioning(
        self,
        *,
        user_id: str,
        email: str,
    ) -> Tuple[str, TotpProvisioningBundle]:
        """Generate a new encrypted TOTP secret and local SVG QR provisioning payload."""
        raw_base32 = pyotp.random_base32()
        encrypted_envelope = self._cipher.encrypt_text(raw_base32, associated_data=user_id)
        otpauth_uri = pyotp.TOTP(raw_base32).provisioning_uri(
            name=email.strip().lower(),
            issuer_name=self._issuer,
        )
        qr = segno.make(otpauth_uri, error="m")
        svg_markup = str(qr.svg_inline(scale=5, border=2))
        bundle = TotpProvisioningBundle(
            otpauth_uri=otpauth_uri,
            qr_svg=svg_markup,
            manual_entry=raw_base32,
        )
        return encrypted_envelope, bundle

    def verify_matching_slot(
        self,
        *,
        user_id: str,
        encrypted_envelope: str,
        raw_code: str,
        used_slots: Sequence[int] = (),
        now: Optional[datetime] = None,
        valid_window: int = 1,
    ) -> Optional[int]:
        """Verify a 6-digit TOTP code against unused slots; return matched slot or None."""
        candidate = normalize_totp_code(raw_code)
        raw_base32 = self._cipher.decrypt_text(encrypted_envelope, associated_data=user_id)
        totp = pyotp.TOTP(raw_base32)

        ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        current_slot = compute_totp_slot(int(ref.timestamp()), period=30)
        consumed = {int(s) for s in used_slots}

        offsets = [0]
        for step in range(1, max(0, valid_window) + 1):
            offsets.extend((-step, step))

        for offset in offsets:
            slot = current_slot + offset
            expected = totp.at(slot * 30)
            if hmac.compare_digest(candidate, expected):
                if slot in consumed:
                    return None
                return slot
        return None
