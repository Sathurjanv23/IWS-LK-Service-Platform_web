# Security Incident Response Runbook

## Severity Classification
- **SEV-1 (Critical):** Active credential leak, unauthenticated access to private files/admin data, exploited RCE, or tampered CI artifact.
- **SEV-2 (High):** Unapproved Critical/High CVE with reachable vector, broken RBAC check, or failed production readiness probe.
- **SEV-3 (Medium/Low):** Non-critical dependency advisory, hardening header warning, or non-production CI disruption.

## Credential Exposure Playbook (Applies to `SEC-001`)
1. **Contain & Freeze:** Block production deployments immediately (`SEC_001_OAUTH_ROTATED != "true"`).
2. **Revoke & Rotate:** Rotate the affected secret in its upstream provider console (Google Cloud Console for `SEC-001`, JWT signing keys via secret manager).
3. **Audit Access:** Review provider authentication/audit logs for anomalous activity during exposure window.
4. **Remediate & Scan:** Confirm plaintext removal (`scripts/run-secret-scan.py` & Gitleaks) and evaluate owner-authorized Git history scrubbing only if policy mandates.
5. **Post-Incident Review:** Update `docs/devsecops/SECURITY_EXCEPTION_REGISTER.md` and `docs/SECURITY_AUDIT.md`.
