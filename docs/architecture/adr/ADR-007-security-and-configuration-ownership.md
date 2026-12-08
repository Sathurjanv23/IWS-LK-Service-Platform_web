# ADR-007: Security and Configuration Ownership

- **Status:** Accepted
- **Context:** FEAT-001 resolved `SEC-001`–`SEC-004` and established config validation, authenticated file access, and CORS allowlists.
- **Decision:** Centralize typed, environment-aware configuration (`dev`, `test`, `staging`, `prod`), fail-fast production checks, secret redaction in logs/errors, and centralized security boundary enforcement inside `core/` and `infrastructure/security/`.
- **Alternatives Considered:** Scattered `os.getenv` lookups across modules (rejected: error-prone and hard to audit).
- **Consequences:** Production misconfigurations fail immediately at startup; sensitive values cannot leak into logs or responses.
- **Reversal Conditions:** External KMS/Secrets Manager integration in `FEAT-003`/`FEAT-025` will extend the configuration provider without relaxing validation.
