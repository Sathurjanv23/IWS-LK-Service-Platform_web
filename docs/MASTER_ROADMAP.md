# 10 | Master feature roadmap

**Status:** Updated with verified FEAT-006 merge (`PR #205–#246` merged in `main` @ `5c751ea`, `6/6` CI green) and FEAT-007 initiation.

## Delivery sequence
Validated against existing FastAPI/React/MongoDB modular monolith. Cross-cutting security, privacy, testing, accessibility and observability start immediately. Dependencies and readiness gates take precedence over numbering.
| ID | Main feature | Exit evidence |
| --- | --- | --- |
| FEAT-001 | Repository audit & gap analysis | **MERGED** (`fa676a1` / `3860d02`): Baseline, SEC-001–004, CI green |
| FEAT-002 | Enterprise architecture foundation | **MERGED** (`bd0b483` / `01f7558`): Clean Architecture monolith, `/api/v1`, DI, logging, Docker, AST tests |
| FEAT-003 | CI/CD & DevSecOps foundation | **MERGED** (`f789078` / `462fca1`): Modular CI/Security/Container/Release workflows, Gitleaks/Bandit/SCA/Trivy/SBOM/ZAP/Playwright E2E gates |
| FEAT-004 | Identity & authentication | **MERGED** (`c5db319`): `PyJWT[crypto]`, `15m` access + stateful `auth_sessions` rotation, `Argon2id` (`SEC-005`), `HttpOnly` cookies + CSRF, OIDC PKCE, AES-GCM TOTP + recovery + WebAuthn passkeys, lockouts, audit logs, React `AuthContext` |
| FEAT-005 | Authorization & permissions | **MERGED** (`PR #174–#204`, `598249e`): Centralized `AuthorizationPolicyEngine`, `BUSINESS` client parity, `admin_role` sub-role least privilege, IDOR remediation, OpenAPI/AST route policy gate & `AdminAuthorizationPanel` |
| FEAT-006 | Multi-tenant organization foundation | **MERGED** (`PR #205–#246`, `5c751ea`): `organizations/`, Mongo tenant indexes & repositories, HMAC invites + SMTP adapter, `MongoTenantProofProvider` fail-closed `TenantContext`, scoped tasks/apps/private files, `/admin/organizations*`, React switcher/workspace/members/invites/settings/audit/oversight UI, `388` CI pytest (`87.23%` cov) & `13/13` Playwright E2E |
| FEAT-007 | Worker profile & verification | **IN_PROGRESS** (from `5c751ea`): Verified worker profiles, multilingual skills, portfolio, qualifications, private evidence, reviewer queue & public allowlist projection |
| FEAT-008 | Service catalog & marketplace | Search, category, location, visibility |
| FEAT-009 | Job & application management | State machine, eligibility, selection |
| FEAT-010 | Quotation & contract management | Versioned terms, acceptance, audit |
| FEAT-011 | Booking & scheduling | Atomic slot holds, conflicts, rescheduling |
| FEAT-012 | Real-time communication | Participant-scoped chat, delivery |
| FEAT-013 | Notification & background jobs | Outbox, retry, preferences, DLQ |
| FEAT-014 | Payments, billing & ledger | Provider sandbox, signed events, reconciliation |
| FEAT-015 | Reviews, trust & disputes | Evidence, moderation, appeals |
| FEAT-016 | Enterprise admin portal | Scoped admin tools, reports, audit |
| FEAT-017 | AI/ML foundation | Data governance, registry, evaluation |
| FEAT-018 | Matching & multilingual NLP | Ranking and language benchmarks |
| FEAT-019 | Fair price prediction | Baseline, uncertainty, model monitoring |
| FEAT-020 | Fraud & trust intelligence | Human review and precision/recall |
| FEAT-021 | Demand & skill intelligence | Backtests and explainable guidance |
| FEAT-022 | Analytics & subscriptions | Reports, entitlements, billing |
| FEAT-023 | Mobile application | Secure native client, accessibility |
| FEAT-024 | Microservices extraction & scale | Measured extraction, resilience, contracts |
| FEAT-025 | Production readiness & deployment | SLOs, restore, security, release approval |
## Phase dependencies
01 Foundation: 001-006; 02 Marketplace: 007-013; 03 Commercial: 014-016; 04 Intelligence: 017-021; 05 Expansion: 022-023; 06 Production: 024-025. Do not start real payments without authorization and provider/legal verification. A feature is complete only after its merged evidence, tests and documented acceptance are verified.
