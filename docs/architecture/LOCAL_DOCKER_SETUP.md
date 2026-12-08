# Local Enterprise Docker Infrastructure

## Security & Architecture Controls
- **Non-root containers:** `backend` runs as UID `10001` (`appuser`); `frontend` uses `nginxinc/nginx-unprivileged:1.27-alpine` (`8080`).
- **Private database network:** `mongodb` (`mongo:7`) is attached ONLY to the `internal: true` Docker network (`iws-internal`) and is not bound to any public host port by default.
- **No embedded production secrets:** Supply real secrets via `backend/.env` or environment variables at runtime; never bake `.env` files into images.
- **Standalone MongoDB note:** Single-node `mongo:7` is suitable for local development; replica-set initialization is required before enabling multi-document ACID transactions (`CONSISTENCY_AND_OUTBOX.md`).

## Startup Commands & Verification Note
```bash
docker compose config
docker compose up --build
```
- **Verified locally:** `docker compose config --quiet` passed (`exit 0`, Docker Compose v5.3.1 / Docker 29.6.2).
- **Runtime image build note:** Local `docker compose build` failed to pull upstream base images (`registry-1.docker.io` TLS handshake timeout in local network); image runtime verification requires Docker Hub connectivity.
