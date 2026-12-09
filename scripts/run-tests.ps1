$ErrorActionPreference = "Stop"
$Root = Resolve-Path "$PSScriptRoot\.."

Push-Location "$Root\backend"
$env:APP_ENV = "testing"
$env:SECRET_KEY = "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes"
$env:OTP_PEPPER = "test-pepper-key-that-is-at-least-64-characters-long-for-ci-testing"
$env:MONGODB_URL = "mongodb://localhost:27017"
$env:DATABASE_NAME = "test_iws_db"
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider -v
Pop-Location

Push-Location "$Root\frontend"
npm test
npm run lint
npm run build
Pop-Location
