# Automated Security Gates

| Layer | Tool / Script | Scope | Failure Policy | Report Artifact |
| --- | --- | --- | --- | --- |
| Secret Scanning | `gitleaks v8.24.2` + `scripts/run-secret-scan.py` | Full working tree (including `docs/`, `tests/`) + PR commit diff + synthetic self-test | Fails on any non-allowlisted match | `gitleaks-history-redacted` (non-gating historical audit) |
| Python SAST | `bandit -c pyproject.toml -r app main.py` | All backend Python code (`app/`, `main.py`) | Fails on any unresolved issue | `bandit-sast-report` |
| JS Static Quality | `eslint . --max-warnings 0` + `@eslint/js` | All frontend JSX/JS modules | Fails on `>0` errors or warnings | Job console output |
| SCA Policy Gate | `scripts/run-sca-audit.py` (`pip-audit` + `npm audit`) | PyPI env + npm full (prod + dev) + npm prod | Fails on unapproved vulns or expired exceptions | `sca-audit-report` |
| IaC & Container Vulns | `trivy v0.77.0` (`config` + `image`) | Dockerfiles, `docker-compose.yml`, built images | Fails on `HIGH`/`CRITICAL` IaC or fixable `CRITICAL` image CVEs | `trivy-and-sbom-provenance` |
| SBOM & Integrity Checksums | `trivy image --format cyclonedx`, `trivy fs --format spdx-json` | Both Docker images & repo source | Verified via `sha256sum -c provenance-sha256-checksums.txt` (SHA-256 digest integrity; **not** cryptographically signed SLSA build provenance or Cosign attestations) | `trivy-and-sbom-provenance` |
| DAST Baseline | `ghcr.io/zaproxy/zaproxy:stable` + `scripts/evaluate-zap-report.py` | Ephemeral Compose backend (`/docs`) and frontend (`/`) on `127.0.0.1` | Fails on any `High` (`riskcode >= 3`) alert | `owasp-zap-dast-reports` |

## Private Repository Limitations & Controls

Because the repository is private, GitHub Advanced Security CodeQL / SARIF upload APIs are not required; Bandit, Trivy, Gitleaks, and ZAP emit JSON/HTML artifacts directly into CI workflow artifacts (`retention-days: 14`).
