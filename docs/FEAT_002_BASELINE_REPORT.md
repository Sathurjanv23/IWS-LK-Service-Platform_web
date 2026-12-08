# FEAT-002 Baseline Preflight Report

**Verified Starting `origin/main` SHA:** `3860d02dbd20896fd513ab79e8eff2e8369b3edc`  
**PR #11 (`fa676a1`):** `MERGED` | **PR #12 (`3860d02`):** `MERGED` | **Open PRs:** `0`

## Baseline Verification Results
- **Backend (`python -m pytest -p no:cacheprovider -q`):** **61 passed, 0 failed, 0 skipped** (6 warnings, `8.98s`).
- **Frontend ESLint (`npm run lint`):** **0 errors, 18 warnings** (exit `0`).
- **Frontend Production Build (`npm run build`):** **PASSED** (`vite build`, 1758 modules, `1.54s`).
- **Secret Scan (`git grep`):** **0 exposed secret patterns**.
- **Main CI (`48118441873`):** `completed / success`.

## SEC-006 Production Dependency Remediation
- Audited all references to `axios` and `firebase` across `frontend/src/`, `frontend/public/`, `frontend/index.html`, `frontend/vite.config.js`, `frontend/eslint.config.js`, and `frontend/.env.example`: **0 usages found** (API calls use native `fetch` in `frontend/src/services/api.js`).
- Removed genuinely unused `axios` and `firebase` (`npm uninstall axios firebase`, removing 105 packages) and updated `react-router-dom` within semver (`npm update react-router-dom`) without `--force`.
- **Result (`npm audit --omit=dev --json`):** Production vulnerabilities reduced from **9 (`1 critical, 7 high, 1 moderate`) -> 0 (`total: 0`)**.
- **Remaining Dev-Only Advisories:** 11 dev-tooling vulnerabilities (`1 critical, 8 high, 1 moderate, 1 low` in `cross-spawn`, `vite`, `@babel/core`, `postcss`, etc.) — not shipped in production `dist/`; scheduled for `FEAT-003` DevSecOps tooling upgrades.

## Production Deployment Blockers
- **SEC-001:** Google OAuth secret rotation remains pending owner confirmation in Google Cloud Console; production deployment remains **BLOCKED**.
