# Master Project Status

**Last Updated:** 2026-12-25  
**Verified `origin/main` SHA:** `f074c81fad99c70ac1491f0df6e53210b0a30292` (`PR #171` merged; includes `PR #98–#155` & `#164–#171`)  
**FEAT-004 Cumulative Implementation Head:** `feat/004-063-e2e-auth-workflows` (`7f18de2fffdd05ed3f95b2f5aeb9857d917b3a15`, `PR #172`, `6/6` CI checks passing)  
**Final FEAT-004 Closure Branch:** `feat/004-064-final-assurance-and-docs` (targets `main`)

## Feature Progress
| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| FEAT-001 | Repository audit & gap analysis + baseline closure | **MERGED** | PR #11 (`fa676a1`) & PR #12 (`3860d02`) merged in `main` |
| FEAT-002 | Enterprise architecture foundation | **MERGED** | PR #34 (`bd0b483`) merged in `main` (`01f7558`) |
| FEAT-003 | CI/CD & DevSecOps foundation | **MERGED** | PR #73 (`f789078`) & PR #97 (`462fca1`) merged in `main` |
| FEAT-004 | Enterprise identity, authentication, session & account security | **COMPLETE — READY FOR FINAL MANUAL MERGES** (`PR #172` + Task `064` PR) | `256` pytest (`77.95%`), `13/13` contract, `19/19` FE unit (`98.87%` line), `0` ESLint errors/warnings, `0` Ruff/Mypy/Bandit issues (`91` files / `15,314` LOC), `7/7` Playwright Chromium E2E (`10.4s` on CI), `0` npm vulns |
| FEAT-005 | Authorization & permissions | **READY AFTER PR #172 + TASK 064 MERGE** | Merge open PR `#172` and Task `064` closure PR in order before starting `FEAT-005` |

## Remaining Blockers & Operational Risks
1. **Production Blocker (`SEC-001`):** Owner rotation of exposed pre-PR#2 Google OAuth secret in Google Cloud Console still pending (`deploy-staging.yml` & `release.yml` enforce block when `SEC_001_OAUTH_ROTATED != 'true'`).
2. **Time-Bound Dependency Exception (`CVE-2026-137940`):** `pillow==13.0.0` (`fix_versions=[]`) exception (`PENDING_OWNER_APPROVAL`, expires `2027-03-31`) mitigated via `PIL.ImageMath` absence and strict `JPEG`/`PNG`/`WEBP` decoder allowlist (`PR #164`). Requires explicit owner sign-off or upstream upgrade. (`PYSEC-2026-4298` `python-jose` and `PYSEC-2026-1325` `ecdsa` were eliminated cleanly in FEAT-004 Task `009` via `PyJWT[crypto]==2.15.1`.)
3. **Remediated Auth Debt (`SEC-005`):** Silent 72-byte `bcrypt` truncation resolved in FEAT-004 (`Argon2id` primary + UTF-8 policy + legacy `<=72B` verifier + atomic CAS login rehash).
4. **Remaining DAST Medium Finding (`ZAP 90003`):** FastAPI's built-in `/docs` Swagger UI loads `cdn.jsdelivr.net` assets without SRI attributes (`1` backend Medium alert; frontend `0` Mediums; backend CSP & anti-clickjacking enforced). Disabling public `/docs` in production or self-hosting Swagger UI stays outside FEAT-004 scope.
5. **Local Windows `vite build` Binary Policy:** Windows Application Control blocks native `rolldown-binding.win32-x64-msvc.node`; GitHub Actions Linux `Frontend CI` and containerized Linux builds (`Container Build & Runtime Gate`) are verified green (`PR #172`).
6. **Build Integrity vs Signed Provenance:** CI generates CycloneDX/SPDX SBOMs verified by `sha256sum` checksums; cryptographically signed Sigstore/Cosign or SLSA build attestations are not yet enabled.
