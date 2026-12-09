#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
echo "Setting up IWS.LK local development environment (Linux/macOS)..."

cd "$ROOT_DIR/backend"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-dev.txt
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created backend/.env from .env.example — fill in non-default SECRET_KEY before running."
fi

cd "$ROOT_DIR/frontend"
npm ci
if [ ! -f ".env" ] && [ -f ".env.example" ]; then
  cp .env.example .env
fi

echo "Setup complete."
