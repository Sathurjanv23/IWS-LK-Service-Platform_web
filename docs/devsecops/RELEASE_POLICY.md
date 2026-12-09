# Release Management Policy

## Versioning Standard
IWS.LK follows Semantic Versioning (`vMAJOR.MINOR.PATCH[-prerelease]`):
- **MAJOR:** Breaking API contract changes or incompatible schema migrations
- **MINOR:** Backward-compatible domain capabilities or DevSecOps features
- **PATCH:** Backward-compatible bug fixes and security patches

## Mandatory Release Promotion Gates
Before triggering `.github/workflows/release.yml` for any release candidate or production release:
1. All CI/CD workflows (`ci.yml`, `security.yml`, `container.yml`) must be green on the exact commit SHA.
2. Zero unapproved Critical or High vulnerabilities (`pip-audit`, `npm audit`, `Trivy`, `OWASP ZAP`).
3. Zero tracked secrets (`Gitleaks`) and verified SHA-256 artifact integrity checksums (`release-checksums.txt`; cryptographic Cosign/SLSA build attestations are not yet enabled in FEAT-003).
4. Owner sign-off required via manual `workflow_dispatch`; automatic tag triggers or blind production pushes are prohibited.
5. **Production Gate:** `SEC-001` (`SEC_001_OAUTH_ROTATED == "true"`) must be verified complete before generating a production release bundle.

## Immutable Release Bundles & Checksum Verification
Every release bundle includes container image tarballs, SCA report, exact Git commit SHA metadata (`release-metadata.txt`), and a SHA-256 checksum manifest (`release-checksums.txt`) verified via `sha256sum -c`. Checksums verify archive integrity only and do not constitute cryptographically signed provenance or Sigstore/SLSA attestations.
