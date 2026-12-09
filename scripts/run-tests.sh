#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT_DIR/backend"
export APP_ENV=testing
export SECRET_KEY="${SECRET_KEY:-test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes}"
export OTP_PEPPER="${OTP_PEPPER:-test-pepper-key-that-is-at-least-64-characters-long-for-ci-testing}"
export MONGODB_URL="${MONGODB_URL:-mongodb://localhost:27017}"
export DATABASE_NAME="${DATABASE_NAME:-test_iws_db}"
.venv/bin/python -m pytest -p no:cacheprovider -v

cd "$ROOT_DIR/frontend"
npm test
npm run lint
npm run build
