# Master Project Status

**Last Updated:** 2026-12-26  
**Verified `origin/main` SHA:** `09bc3b22839562c6944dfae687285730f56e4927` (`PR #174`–`PR #203` merged cleanly into `main`)  
**FEAT-005 Cumulative Implementation Head:** `feat/005-030-e2e-authorization-workflows` (`a94f1e12a59c1f1c93eeb03dd817d6132d610f48`, `PR #203`, **MERGED**, `6/6` CI checks passing)  
**Final FEAT-005 Closure Branch:** `feat/005-031-final-assurance-and-docs` (targets `main`)

## Feature Progress
| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| FEAT-001 | Repository audit & gap analysis + baseline closure | **MERGED** | PR #11 (`fa676a1`) & PR #12 (`3860d02`) merged in `main` |
| FEAT-002 | Enterprise architecture foundation | **MERGED** | PR #34 (`bd0b483`) merged in `main` (`01f7558`) |
| FEAT-003 | CI/CD & DevSecOps foundation | **MERGED** | PR #73 (`f789078`) & PR #97 (`462fca1`) merged in `main` |
| FEAT-004 | Enterprise identity, authentication, session & account security | **MERGED** | `PR #98–#155`, `#164–#173` merged cleanly in `main` (`c5db319`) |
| FEAT-005 | Enterprise authorization & permission management | **COMPLETE — PRs `#174–#203` MERGED (`09bc3b2`); TASK `031` CLOSURE PR READY** | `335` pytest (`85.60%` cov in CI `51888608859`), `22/22` contract, `25/25` FE unit (`95.43%` line), `0` ESLint errors/warnings, `0` Ruff/Mypy/Bandit issues (`107` files / `20,473` LOC), `11/11` Playwright Chromium E2E (`11.8s` on CI), `0` npm vulns |
| FEAT-006 | Multi-tenant workspaces & organizations | **READY AFTER TASK `031` MERGE** | `ScopeType.ORGANIZATION` fail-closed contracts implemented ahead of `FEAT-006`; merge Task `031` closure PR before starting `FEAT-006` |

## Remaining Blockers & Operational Risks
1. **Production Blocker (`SEC-001`):** Owner rotation of exposed pre-PR#2 Google OAuth secret in Google Cloud Console still pending (`deploy-staging.yml` & `release.yml` enforce block when `SEC_001_OAUTH_ROTATED != 'true'`).
2. **Time-Bound Dependency Exception (`CVE-2026-137940`):** `pillow==13.0.0` (`fix_versions=[]`) exception (`PENDING_OWNER_APPROVAL`, expires `2027-03-31`) mitigated via `PIL.ImageMath` absence and strict `JPEG`/`PNG`/`WEBP` decoder allowlist (`PR #164`). Requires explicit owner sign-off or upstream upgrade. (`PYSEC-2026-4298` `python-jose` and `PYSEC-2026-1325` `ecdsa` were eliminated cleanly in FEAT-004 Task `009` via `PyJWT[crypto]==2.15.1`.)
3. **Remediated Auth Debt (`SEC-005`):** Silent 72-byte `bcrypt` truncation resolved in FEAT-004 (`Argon2id` primary + UTF-8 policy + legacy `<=72B` verifier + atomic CAS login rehash).
4. **Remaining DAST Medium Finding (`ZAP 90003`):** FastAPI's built-in `/docs` Swagger UI loads `cdn.jsdelivr.net` assets without SRI attributes (`1` backend Medium alert; frontend `0` Mediums; backend CSP & anti-clickjacking enforced). Disabling public `/docs` in production or self-hosting Swagger UI stays outside FEAT-004 scope.
5. **Local Windows `vite build` Binary Policy:** Windows Application Control blocks native `rolldown-binding.win32-x64-msvc.node`; GitHub Actions Linux `Frontend CI` and containerized Linux builds (`Container Build & Runtime Gate`) are verified green (`PR #172`).
6. **Build Integrity vs Signed Provenance:** CI generates CycloneDX/SPDX SBOMs verified by `sha256sum` checksums; cryptographically signed Sigstore/Cosign or SLSA build attestations are not yet enabled.
