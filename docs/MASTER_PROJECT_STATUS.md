# Master Project Status

**Last Updated:** 2026-12-09  
**Starting FEAT-003 `origin/main` SHA:** `01f7558d247e22ee8df237ec191a092d29867efe` (`PR #34`)  
**Current `origin/main` SHA:** `935301cb574bb9eca6df11539a0cda7eed305d66` (`PR #37` only; `#38–#48` were merged into stacked feature branches, not `main`)  
**FEAT-003 Latest Corrective Head:** `feat/003-28-exception-approval-governance` (`6231758`, `PR #72`, `6/6` green)  
**FEAT-003 Final Documentation Closure Branch:** `feat/003-29-final-assurance-docs` (targets `main`)

## Feature Progress
| ID | Feature | Status | Notes |
| --- | --- | --- | --- |
| FEAT-001 | Repository audit & gap analysis + baseline closure | **MERGED** | PR #11 (`fa676a1`) & PR #12 (`3860d02`) merged in `main` |
| FEAT-002 | Enterprise architecture foundation | **MERGED** | PR #34 (`bd0b483`) merged in `main` (`01f7558`) |
| FEAT-003 | CI/CD & DevSecOps foundation | **READY_FOR_REVIEW** (`#37` in `main`; `#38–#48` in stack; `#50, #51, #55, #56, #59–#64, #66, #68–#72` + final doc PR open targeting `main`, all green) | `116/116` pytest (`61.52%`), `5/5` FE tests, `3/3` E2E, `0` lint warns, `0` Trivy CVEs/IaC, ZAP `0` High / `1` Med (Swagger `90003` SRI) |
| FEAT-004 | Identity & authentication | **READY AFTER MANUAL MERGE OF FEAT-003** | Await manual merge of `#50–#72` + final doc PR into `main` before starting FEAT-004 |

## Remaining Blockers & Operational Risks
1. **Production Blocker (`SEC-001`):** Owner rotation of exposed Google OAuth secret in Google Cloud Console still pending (`deploy-staging.yml` & `release.yml` enforce block when `SEC_001_OAUTH_ROTATED != 'true'`).
2. **Low-Severity Auth Debt (`SEC-005`):** Bcrypt 72-byte limit assigned to `FEAT-004`.
3. **Time-Bound JWT Dependency Exceptions (`PENDING_OWNER_APPROVAL`):** `python-jose==3.5.0` (`PYSEC-2026-4298`) & `ecdsa==0.19.2` (`PYSEC-2026-1325`) have no upstream fix; mitigated via `HS256`-only allowlist until `FEAT-004` (`expires 2027-03-31`). Owner approval signature remains pending.
4. **Remaining DAST Medium Finding (`ZAP 90003`):** FastAPI's built-in `/docs` Swagger UI loads `cdn.jsdelivr.net` assets without SRI attributes (`1` backend Medium alert; frontend `0` Mediums after Nginx CSP in PR `#70`; backend CSP & anti-clickjacking fixed in PR `#71`). Disabling public `/docs` in production or self-hosting Swagger UI assets stays outside FEAT-003 scope.
5. **Local Windows `vite build` Binary Policy:** Windows Application Control blocks native `rolldown-binding.win32-x64-msvc.node`; containerized Linux production builds (`docker build ./frontend`) and GitHub Actions Linux builds are verified green.
6. **Build Integrity vs Signed Provenance:** CI generates CycloneDX/SPDX SBOMs verified by `sha256sum` checksums; cryptographically signed Sigstore/Cosign or SLSA build attestations are not yet enabled.
