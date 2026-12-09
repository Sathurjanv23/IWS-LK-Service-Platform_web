# FEAT-003 Pull Request Manifest

**Starting `origin/main` SHA:** `01f7558d247e22ee8df237ec191a092d29867efe`  
**Current `origin/main` SHA (after manual merges #37–#48):** `935301c`  

| PR # | Branch | Target | Head SHA | Scope | Status |
| --- | --- | --- | --- | --- | --- |
| #37 | `feat/003-01-baseline-preflight` | `main` | `078295f` | Inc 001: Preflight & planning | `MERGED` |
| #38 | `feat/003-02-development-environment` | `01` | `629a16a` | Inc 002: Dev setup & dependency split | `MERGED` |
| #39 | `feat/003-03-database-test-infrastructure` | `02` | `264bc87` | Inc 003: Mongo isolation & markers | `MERGED` |
| #40 | `feat/003-04-frontend-dependency-security` | `03` | `0b99717` | Inc 004: Safe npm audit fix (`0` vulns) | `MERGED` |
| #41 | `feat/003-05-python-dependency-security` | `04` | `dc3b9e1` | Inc 005: `pip-audit` remediation (`24 -> 2`) | `MERGED` |
| #42 | `feat/003-06-backend-quality` | `05` | `8083664` | Inc 006: Ruff, Mypy ratchet & warning fix | `MERGED` |
| #43 | `feat/003-07-frontend-quality` | `06` | `4e8f04a` | Inc 007: Resolved 18 ESLint warnings | `MERGED` |
| #44 | `feat/003-08-secret-scanning` | `07` | `b06dd6b` | Inc 008: Gitleaks v8.24.2 & self-tests | `MERGED` |
| #45 | `feat/003-09-sast-security` | `08` | `17e8aa9` | Inc 009: Bandit SAST & `B110` fix | `MERGED` |
| #46 | `feat/003-10-sca-security` | `09` | `02cedcf` | Inc 010: SCA gate & exception register | `MERGED` |
| #47 | `feat/003-11-testing-coverage` | `10` | `60d7113` | Inc 011: Pytest (`60%`) & Node coverage | `MERGED` |
| #48 | `feat/003-12-api-contract-testing` | `11` | `a1b02de` | Inc 012: 189 OpenAPI contract checks | `MERGED` |
| #49 | `feat/003-13-e2e-testing` | `12` | `dfd94c6` | Inc 013: Playwright Chromium suite | `OPEN` (`e2e-ci` missing mongo fixed in `#50`) |
| #50 | `feat/003-13-e2e-ci-remediation` | `13` | `08c2c9e` | Inc 013b: Added `mongo:7` service to `e2e-ci` | `OPEN` (`PASS` 5/5 jobs) |
| #51 | `feat/003-14-container-verification` | `13b` | `9698df3` | Inc 014: Docker runtime Compose gate | `OPEN` (`PASS` 6/6 jobs) |
| #52 | `feat/003-15-container-security` | `14` | `7720e7c` | Inc 015: Trivy v0.77.0 container/IaC gate | `OPEN` (CLI flag fixed in `#53`) |
| #53 | `feat/003-15-trivy-flag-fix` | `15` | `502c2a4` | Inc 015b: Fixed `trivy config` CLI flags | `OPEN` (`DS-0002` fixed in `#54`) |
| #54 | `feat/003-15-dockerfile-user-fix` | `15b` | `0fdbb15` | Inc 015c: Added `USER 101` in frontend Dockerfile | `OPEN` (Alpine CVEs fixed in `#55`) |
| #55 | `feat/003-15-container-cve-fix` | `15c` | `acd27fa` | Inc 015d: Patched OS & `setuptools` CVEs | `OPEN` (`PASS` 6/6 jobs) |
| #56 | `feat/003-16-supply-chain-sbom` | `15d` | `edad34f` | Inc 016: SHA-pinned Actions & SBOMs | `OPEN` (`PASS` 6/6 jobs) |
| #57 | `feat/003-17-dast-security` | `16` | `dae502a` | Inc 017: OWASP ZAP DAST baseline gate | `OPEN` (ZAP `20020` fixed in `#59`) |
| #59 | `feat/003-17-dast-nginx-fix` | `17` | `ddb1d00` | Inc 017b: Nginx `1.31.7-alpine` + `server_tokens off` | `OPEN` (`PASS` 6/6 jobs) |
| #60 | `feat/003-18-dependabot-governance` | `17b` | `5d8c7f7` | Inc 018: Dependabot 5 ecosystems | `OPEN` (`PASS` 6/6 jobs) |
| #61 | `feat/003-19-ci-orchestration` | `18` | `fc8735b` | Inc 019: Modular CI/Security/Container workflows | `OPEN` (`PASS` 6/6 jobs) |
| #62 | `feat/003-20-repository-governance` | `19` | `66c1bbc` | Inc 020: CODEOWNERS, PR template, SECURITY.md | `OPEN` (`PASS` 6/6 jobs) |
| #63 | `feat/003-21-staging-deployment` | `20` | `ab4fcc9` | Inc 021: Env matrix, smoke check, staging gate | `OPEN` (`PASS` 6/6 jobs) |
| #64 | `feat/003-22-release-rollback` | `21` | `4dee6f3` | Inc 022: Semantic release workflow & rollback | `OPEN` (CI running/passing) |
| #66 | `feat/003-23-devsecops-docs` | `22` | `4c56857` | Inc 023: Complete `docs/devsecops/` suite | `OPEN` (CI running/passing) |
| #67 | `feat/003-24-final-verification` | `23` | Pending commit | Inc 024: Final closure & verification reports | Pending push |
| #68 | `feat/003-24-final-verification` | `main` | Pending commit | Cumulative Integration PR for FEAT-003 | Pending push |

> **Superseded Duplicate PRs (Not Auto-Closed per Policy):** `#58` (`feat/003-04-frontend-dependency-security -> main`, superseded by merged `#40`) and `#65` (`feat/003-08-secret-scanning -> main`, superseded by merged `#44`).
