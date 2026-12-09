# FEAT-003 Container & Supply Chain Report

## Container Hardening & Verification
- **Backend Image (`backend/Dockerfile`):** Pinned `python:3.12-slim`, applies OS security updates (`apt-get upgrade`) + `pip>=26.2` + `setuptools>=78.1.1`, drops privileges to `USER appuser` (`UID 10001`), exposes `HEALTHCHECK` on `/health/live`.
- **Frontend Image (`frontend/Dockerfile`):** Multi-stage build using `node:20-alpine` builder and `nginxinc/nginx-unprivileged:1.31.7-alpine` runtime (`apk upgrade --no-cache`, `USER 101`, `server_tokens off;`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `HEALTHCHECK`).
- **Compose Network Isolation (`docker-compose.yml`):** Places MongoDB on `iws-internal` (`internal: true`) without host port exposure while gating backend readiness on `service_healthy`.

## Supply Chain Controls
- **GitHub Actions Pinning:** All actions pinned to verified 40-char commit SHAs (`test_supply_chain_pinning.py`).
- **Binary Checksum Verification:** Gitleaks `v8.24.2` and Trivy `v0.77.0` verified with exact SHA-256 checksums before execution.
- **SBOM & Provenance:** `container.yml` emits `sbom-backend-container.cdx.json`, `sbom-frontend-container.cdx.json`, `sbom-repository-source.spdx.json`, and verified `provenance-sha256-checksums.txt`.
- **Dependabot (`.github/dependabot.yml`):** Weekly grouped updates across `pip` (`/backend` with ML semver-major guards), `npm` (`/frontend`, `/e2e`), `github-actions`, and `docker`.
