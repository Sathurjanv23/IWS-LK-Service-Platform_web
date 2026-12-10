"""WebAuthn registration and attestation ceremony service using py_webauthn 3.x."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, Optional, Tuple

import webauthn
from webauthn.helpers import (
    base64url_to_bytes,
    bytes_to_base64url,
    options_to_json_dict,
)
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorSelectionCriteria,
    CredentialDeviceType,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from app.core.settings import EnterpriseSettings
from app.modules.identity.webauthn_domain import PasskeyCredentialEntity
from app.shared.errors import AuthenticationError


class PasskeyCeremonyService:
    """Executes WebAuthn option generation and cryptographic attestation verification."""

    def begin_registration(
        self,
        *,
        user_id: str,
        email: str,
        display_name: str,
        existing_credentials: Iterable[PasskeyCredentialEntity],
        cfg: EnterpriseSettings,
    ) -> Tuple[Dict[str, Any], str]:
        exclude = [
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(item.credential_id))
            for item in existing_credentials
        ]
        options = webauthn.generate_registration_options(
            rp_id=cfg.WEBAUTHN_RP_ID,
            rp_name=cfg.WEBAUTHN_RP_NAME,
            user_id=user_id.encode("utf-8"),
            user_name=email,
            user_display_name=display_name or email,
            attestation=AttestationConveyancePreference.NONE,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.PREFERRED,
                user_verification=UserVerificationRequirement.PREFERRED,
            ),
            exclude_credentials=exclude or None,
        )
        challenge_b64 = bytes_to_base64url(options.challenge)
        return dict(options_to_json_dict(options)), challenge_b64

    def complete_registration(
        self,
        *,
        credential_payload: Dict[str, Any],
        expected_challenge_b64: str,
        user_id: str,
        device_name: Optional[str],
        cfg: EnterpriseSettings,
        now: Optional[datetime] = None,
    ) -> PasskeyCredentialEntity:
        try:
            expected_challenge = base64url_to_bytes(expected_challenge_b64)
            verified = webauthn.verify_registration_response(
                credential=credential_payload,
                expected_challenge=expected_challenge,
                expected_rp_id=cfg.WEBAUTHN_RP_ID,
                expected_origin=list(cfg.WEBAUTHN_ORIGINS),
                require_user_verification=False,
            )
        except (WebAuthnException, ValueError, TypeError) as exc:
            raise AuthenticationError(f"Passkey registration verification failed: {exc}") from exc

        raw_response = credential_payload.get("response")
        transports_raw = raw_response.get("transports") if isinstance(raw_response, dict) else ()
        transports = tuple(str(item) for item in (transports_raw or ()) if item)
        clean_name = (device_name or "").strip()[:80] or "Passkey"
        ts = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)

        return PasskeyCredentialEntity(
            credential_id=bytes_to_base64url(verified.credential_id),
            user_id=user_id,
            public_key_b64=bytes_to_base64url(verified.credential_public_key),
            sign_count=int(verified.sign_count),
            transports=transports,
            device_name=clean_name,
            backup_eligible=(verified.credential_device_type == CredentialDeviceType.MULTI_DEVICE),
            backup_state=bool(verified.credential_backed_up),
            aaguid=str(verified.aaguid or ""),
            created_at=ts,
        )

    def begin_authentication(
        self,
        *,
        allow_credentials: Iterable[PasskeyCredentialEntity] = (),
        cfg: EnterpriseSettings,
    ) -> Tuple[Dict[str, Any], str]:
        allow = [
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(item.credential_id))
            for item in allow_credentials
        ]
        options = webauthn.generate_authentication_options(
            rp_id=cfg.WEBAUTHN_RP_ID,
            allow_credentials=allow or None,
            user_verification=UserVerificationRequirement.PREFERRED,
        )
        challenge_b64 = bytes_to_base64url(options.challenge)
        return dict(options_to_json_dict(options)), challenge_b64

    def complete_authentication(
        self,
        *,
        credential_payload: Dict[str, Any],
        expected_challenge_b64: str,
        stored_credential: PasskeyCredentialEntity,
        cfg: EnterpriseSettings,
    ) -> int:
        raw_response = credential_payload.get("response")
        user_handle_b64 = (
            str(raw_response.get("userHandle") or "").strip()
            if isinstance(raw_response, dict)
            else ""
        )
        if user_handle_b64:
            try:
                decoded_user_id = base64url_to_bytes(user_handle_b64).decode("utf-8")
            except (ValueError, UnicodeDecodeError) as exc:
                raise AuthenticationError("Invalid passkey user handle encoding.") from exc
            if decoded_user_id != stored_credential.user_id:
                raise AuthenticationError("Passkey credential user handle mismatch.")

        try:
            expected_challenge = base64url_to_bytes(expected_challenge_b64)
            stored_pub_key = base64url_to_bytes(stored_credential.public_key_b64)
            verified = webauthn.verify_authentication_response(
                credential=credential_payload,
                expected_challenge=expected_challenge,
                expected_rp_id=cfg.WEBAUTHN_RP_ID,
                expected_origin=list(cfg.WEBAUTHN_ORIGINS),
                credential_public_key=stored_pub_key,
                credential_current_sign_count=stored_credential.sign_count,
                require_user_verification=False,
            )
        except (WebAuthnException, ValueError, TypeError) as exc:
            raise AuthenticationError(f"Passkey authentication verification failed: {exc}") from exc

        return int(verified.new_sign_count)
