# Architecture Decision Records (ADRs)

| ADR | Title | Status |
| --- | --- | --- |
| [ADR-001](./ADR-001-modular-monolith-first.md) | Modular Monolith Before Microservices Extraction | Accepted |
| [ADR-002](./ADR-002-domain-oriented-module-boundaries.md) | Domain-Oriented Module Boundaries | Accepted |
| [ADR-003](./ADR-003-mongodb-preservation.md) | MongoDB Preservation During Foundation Phase | Accepted |
| [ADR-004](./ADR-004-clean-architecture-dependency-direction.md) | Clean Architecture Dependency Direction | Accepted |
| [ADR-005](./ADR-005-explicit-dependency-composition.md) | Explicit Application Dependency Composition | Accepted |
| [ADR-006](./ADR-006-backward-compatible-migration.md) | Incremental Backward-Compatible Migration | Accepted |
| [ADR-007](./ADR-007-security-and-configuration-ownership.md) | Security and Configuration Ownership | Accepted |
| [ADR-008](./ADR-008-identity-session-and-token-architecture.md) | Identity Module Boundaries, JWT Migration, and Stateful Session Architecture | Proposed (FEAT-004) |
| [ADR-009](./ADR-009-password-hashing-and-legacy-migration.md) | Argon2id Password Hashing and Legacy bcrypt Migration | Proposed (FEAT-004) |
| [ADR-010](./ADR-010-browser-cookies-csrf-and-oauth.md) | Browser Credential Storage, CSRF Defense, and Hardened OAuth Linking | Proposed (FEAT-004) |
| [ADR-011](./ADR-011-mfa-recovery-and-webauthn-passkeys.md) | TOTP MFA, Single-Use Recovery Codes, and WebAuthn Passkey Architecture | Proposed (FEAT-004) |
| [ADR-012](./ADR-012-authorization-policy-engine.md) | Centralized Deny-by-Default Authorization Policy Engine inside Modular Monolith | Proposed (FEAT-005) |
| [ADR-013](./ADR-013-legacy-role-and-admin-subrole-reconciliation.md) | Legacy Role Mapping, `BUSINESS` Parity, and Granular `admin_role` Enforcement | Proposed (FEAT-005) |
| [ADR-014](./ADR-014-tenant-scope-and-fail-closed-boundaries.md) | Explicit Scope Taxonomy and Fail-Closed Tenant Readiness Boundaries | Proposed (FEAT-005) |
| [ADR-015](./ADR-015-multi-tenant-data-ownership.md) | Multi-Tenant Data Ownership & Additive `organization_id` Model | Proposed (FEAT-006) |
| [ADR-016](./ADR-016-future-postgresql-extraction-criteria.md) | Future PostgreSQL Extraction Criteria for Multi-Tenant Services | Proposed (FEAT-006) |
| [ADR-017](./ADR-017-tenant-context-and-rollback-policy.md) | Server-Derived Tenant Context Resolution and Safe Rollback Policy | Accepted (FEAT-006) |
| [ADR-018](./ADR-018-worker-profile-and-verification-boundaries.md) | Worker Profile & Verification Domain Boundaries | Proposed (FEAT-007) |
| [ADR-019](./ADR-019-private-evidence-storage-and-malware-boundary.md) | Private Verification Evidence Storage & Malware-Scan Boundary | Proposed (FEAT-007) |
| [ADR-020](./ADR-020-verification-badge-and-expiry-policy.md) | Verification Badge Derivation, Conflict-of-Interest & Expiry Policy | Proposed (FEAT-007) |
