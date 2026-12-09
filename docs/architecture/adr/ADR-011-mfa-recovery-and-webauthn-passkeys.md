# ADR-011: TOTP MFA, Single-Use Recovery Codes, and WebAuthn Passkey Architecture

- **Status:** Proposed (FEAT-004 Tasks `041`–`048`)
- **Context:** Single-factor passwords/OTPs expose accounts to credential stuffing and phishing. Users and admins require enterprise second-factor authentication (`TOTP` + recovery codes) and phishing-resistant `WebAuthn` passkeys without relying on third-party QR SaaS APIs or flawed sync-counter assumptions.
- **Decision:**
  1. **Isolated Partial Authentication:** First-factor login on MFA-enrolled accounts issues a short-lived, single-use `token_use="mfa_challenge"` challenge (stored hashed in `auth_tokens`), rejected by every business resource endpoint until second-factor verification completes.
  2. **TOTP (`pyotp`) + Authenticated Encryption:** Store TOTP seeds encrypted at rest via `AES-GCM` (`cryptography`) using dedicated key configuration, confirm enrollment only after valid TOTP code verification, enforce time-step replay rejection (`mfa_last_totp_step`), and generate provisioning QR SVGs strictly locally (never forwarding `otpauth://` secrets to external QR URLs).
  3. **Single-Use Hashed Recovery Codes:** Issue high-entropy recovery codes once at generation, store only cryptographic digests, consume codes atomically on redemption, require step-up/recent authentication to regenerate/disable MFA, and trigger user security notifications.
  4. **WebAuthn / Passkeys (`webauthn`):** Enforce CSPRNG single-use challenges bound to configured `RP_ID` and `RP_ORIGIN` with server-side attestation/assertion signature verification and user verification requirements. Store public keys and credential metadata in `passkey_credentials` without assuming monotonically increasing hardware sign counters across cloud-synced passkeys (`counter == 0` handled per WebAuthn spec).
- **Alternatives Considered:**
  - SMS-only MFA: rejected due to SIM-swap risk and external SMS gateway cost/latency.
  - External Google Charts / third-party QR image URLs: rejected because transmitting TOTP seeds to third parties leaks secret material.
- **Consequences & Limitations:** Automated E2E CI validates passkeys using Chromium WebAuthn virtual authenticators; physical roaming/platform biometric compatibility requires separate real-device QA outside headless CI.
- **Reversal Conditions:** Hardware attestation MDS enterprise policies may be enabled additively in `FEAT-016`/`FEAT-025` without changing credential schemas.
