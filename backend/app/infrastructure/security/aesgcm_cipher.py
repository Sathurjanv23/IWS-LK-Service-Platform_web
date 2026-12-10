"""AES-256-GCM authenticated encryption envelope for sensitive MFA secrets."""

from __future__ import annotations

import base64
import os
from typing import Optional

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from app.shared.errors import AuthenticationError, ValidationError

_ENVELOPE_PREFIX = "v1"
_HKDF_SALT = b"iws-lk-mfa-envelope-salt-v1"
_HKDF_INFO = b"iws-lk-totp-aes256gcm-v1"


def _derive_aes256_key(master_material: str) -> bytes:
    cleaned = (master_material or "").strip()
    if len(cleaned) < 16:
        raise ValidationError("MFA encryption master key material is too short")
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=_HKDF_SALT,
        info=_HKDF_INFO,
    )
    return hkdf.derive(cleaned.encode("utf-8"))


class SecretEnvelopeCipher:
    """Encrypts and authenticates MFA TOTP secrets with per-user AAD binding."""

    def __init__(self, master_material: str) -> None:
        self._aesgcm = AESGCM(_derive_aes256_key(master_material))

    def encrypt_text(self, plaintext: str, *, associated_data: Optional[str] = None) -> str:
        if not plaintext:
            raise ValidationError("Plaintext secret cannot be empty")
        nonce = os.urandom(12)
        aad = associated_data.encode("utf-8") if associated_data else None
        sealed = self._aesgcm.encrypt(nonce, plaintext.encode("utf-8"), aad)
        nonce_b64 = base64.urlsafe_b64encode(nonce).decode("ascii")
        sealed_b64 = base64.urlsafe_b64encode(sealed).decode("ascii")
        return f"{_ENVELOPE_PREFIX}.{nonce_b64}.{sealed_b64}"

    def decrypt_text(self, envelope: str, *, associated_data: Optional[str] = None) -> str:
        parts = (envelope or "").strip().split(".")
        if len(parts) != 3 or parts[0] != _ENVELOPE_PREFIX:
            raise AuthenticationError("Invalid encrypted MFA secret envelope")
        try:
            nonce = base64.urlsafe_b64decode(parts[1].encode("ascii"))
            sealed = base64.urlsafe_b64decode(parts[2].encode("ascii"))
            if len(nonce) != 12 or not sealed:
                raise AuthenticationError("Invalid encrypted MFA secret envelope")
            aad = associated_data.encode("utf-8") if associated_data else None
            plaintext = self._aesgcm.decrypt(nonce, sealed, aad)
            return plaintext.decode("utf-8")
        except (ValueError, InvalidTag, UnicodeDecodeError) as exc:
            raise AuthenticationError("Unable to authenticate encrypted MFA secret") from exc
