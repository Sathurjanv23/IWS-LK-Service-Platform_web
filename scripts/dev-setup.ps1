$ErrorActionPreference = "Stop"
Write-Host "Setting up IWS.LK local development environment (Windows)..."

Push-Location "$PSScriptRoot\..\backend"
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created backend/.env from .env.example — fill in non-default SECRET_KEY before running."
}
Pop-Location

Push-Location "$PSScriptRoot\..\frontend"
npm ci
if (-not (Test-Path ".env") -and (Test-Path ".env.example")) {
    Copy-Item ".env.example" ".env"
}
Pop-Location

Write-Host "Setup complete."
