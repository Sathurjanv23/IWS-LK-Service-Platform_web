# 04 | Database architecture and data ownership

**Status:** Verified post-FEAT-006 baseline (MongoDB lifecycle + identity/authz + multi-tenant organization collections & additive sparse scoping).

## Confirmed Current Storage (`backend/app/infrastructure/database/mongo.py` & `app/database.py`)
Single MongoDB instance managed via `MongoDatabaseManager` (`connectTimeoutMS`, `serverSelectionTimeoutMS`, `maxPoolSize`, `minPoolSize`, graceful lifespan `close()`, and `get_db()` DI provider) with 12 legacy collections, `files`/`idempotency_keys`, 6 FEAT-004 identity collections, 3 FEAT-005 authorization collections, and 5 FEAT-006 multi-tenant collections:

| Collection | Purpose | Verified Indexes (`app/infrastructure/database/mongo.py:69-162`) | Ownership / Scope |
| --- | --- | --- | --- |
| `users` | Clients, workers, admins, credentials, MFA envelopes, OAuth links, skills/portfolio | `email` (unique), `normalized_email` (unique sparse), `google_id` (unique sparse), `(external_identities.provider, external_identities.provider_subject)` (unique sparse), `role`, `status`, `login_locked_until`, `(district, town)`, `average_rating` (-1) | User-owned; role-scoped |
| `auth_sessions` | Persistent stateful device sessions & opaque refresh token digests | `session_id` (unique), `user_id`, `token_family_id`, `refresh_token_digest` (unique sparse), `active_organization_id` (sparse), `expires_at` (TTL `expireAfterSeconds=0`) | `user_id` owner; server-only digest |
| `auth_tokens` | Purpose/destination-bound HMAC-SHA256 one-time tokens (reset, magic, invite, OAuth/WebAuthn state, email change) | `token_hash` (unique), `(user_id, purpose)`, `expires_at` (TTL `expireAfterSeconds=0`) | Purpose/destination-bound atomic consumer |
| `auth_audit_logs` | Redacted authentication & security activity events | `(user_id, created_at -1)`, `(event_type, created_at -1)`, `expires_at` (TTL `expireAfterSeconds=0`) | User self-service & `ADMIN_ONLY` audit |
| `webauthn_credentials` | WebAuthn / FIDO2 passkey public keys & sign counters | `credential_id` (unique), `user_id` | `user_id` owner |
| `auth_rate_limits` | Atomic Mongo-backed rate-limit buckets | `bucket_key` (unique), `expires_at` (TTL `expireAfterSeconds=0`) | Endpoint/IP/target scoped |
| `auth_mfa_challenges` | Single-use MFA challenge JTI & attempt tracking | `jti` (unique), `expires_at` (TTL `expireAfterSeconds=0`) | Challenge `jti` / user bound |
| `tasks` | Service tasks & lifecycle state | `status`, `client_id`, `assigned_worker_id`, `category`, `district`, `created_at` (-1), `(organization_id, status, created_at -1)` (sparse) | `client_id` owner + `assigned_worker_id` + optional `organization_id` |
| `applications` | Worker bids/applications | `(task_id, worker_id)` (unique), `worker_id`, `client_id`, `status`, `(organization_id, task_id)` (sparse) | `worker_id` applicant / `client_id` task owner + optional `organization_id` |
| `notifications` | User notifications | `user_id`, `read`, `created_at` (-1) | `user_id` scoped |
| `messages` | Task-scoped chat messages | `task_id`, `sender_id`, `created_at` | Task participants (`client_id` / `assigned_worker_id`) |
| `reviews` | Post-completion ratings | `(task_id, reviewer_id)` (unique), `reviewee_id` | Reviewer + reviewee |
| `tokens` | Magic links & reset tokens | `token` (unique), `email`, `expires_at` (TTL `expireAfterSeconds=0`) | Token holder |
| `job_otps` | Job start/complete OTPs | `(task_id, otp_type)`, `expires_at` (TTL `expireAfterSeconds=0`) | Task participants |
| `invoices` | Digital invoice records | `invoice_number` (unique), `task_id`, `client_id`, `worker_id` | Client + worker (no payment ledger yet) |
| `ai_predictions` | ML prediction logs & feedback | `prediction_type`, `created_at` (-1) | Platform / internal |
| `emergency_requests` | Emergency SOS dispatches | `client_id`, `status`, `created_at` (-1) | Client / admin |
| `audit_log` | Admin action audit trail | `admin_id`, `created_at` (-1) | Admin only |
| `files` | Private file authorization metadata (Inc 005 / FEAT-006) | `file_id`, `owner_id`, `task_id`, `(organization_id, owner_id)` (sparse) | `owner_id`, `ADMIN`, task participant, or verified org member |
| `authz_role_grants` | Persistent RBAC role/permission overrides | `grant_id` (unique), `active_grant_key` (unique sparse), `user_id`, `role_id`, `expires_at` | `SUPER_ADMIN` governance |
| `authz_audit_logs` | Redacted authorization decisions & grant audits | `event_id` (unique), actor/target indexes, `expires_at` (TTL) | Platform `ADMIN_ONLY` audit |
| `authz_policy_meta` | Monotonic policy version counter | `meta_key` (unique) | Internal resolver cache |
| `organizations` | Multi-tenant organization workspaces & lifecycle state | `organization_id` (unique), `slug` (unique), `(owner_user_id, status)`, `(status, updated_at -1)` | Server-derived `TenantContext` + platform admin oversight |
| `organization_settings` | Tenant policy visibility, locale, retention & export defaults | `organization_id` (unique) | Organization `owner`/`admin` + server enforcement |
| `organization_members` | Tenant memberships, roles (`owner`/`admin`/`member`/`viewer`) & last-owner locks | `member_id` (unique), `(organization_id, user_id)` (unique), `active_member_key` (unique sparse), `(user_id, status)`, `(organization_id, role, status)` | Tenant-scoped membership proof (`MongoTenantProofProvider`) |
| `organization_invitations` | HMAC-SHA256 hashed multi-tenant invitations with TTL & resend caps | `invite_id` (unique), `token_hash` (unique), `active_pending_key` (unique sparse), `(invited_email, status, expires_at)`, `(organization_id, status, created_at -1)` | Token hash at rest; verified email / org admin |
| `organization_audit_logs` | Redacted tenant security, switch, invite, lifecycle & support-access events | `event_id` (unique), `(organization_id, occurred_at -1)`, `(actor_user_id, occurred_at -1)`, `(organization_id, event_type, occurred_at -1)` | Organization `owner`/`admin` & platform oversight |

## Planned Target Architecture & Deferred Decisions (`FEAT-007+` / `FEAT-024`)
- **Clean MongoDB Foundation Preserved (`ADR-015..017`):** Multi-tenant `organization_id` fields remain additive and optional so legacy Personal Mode records (`organization_id = None`) continue functioning identically (`migrate_org_tenants.py --dry-run` / `--rollback`). Future PostgreSQL criteria (ACID booking/payment ledgers `FEAT-011`/`FEAT-014`) remain documented in `ADR-016`.
