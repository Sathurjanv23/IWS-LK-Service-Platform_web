# 04 | Database architecture and data ownership

**Status:** Verified post-FEAT-004 baseline (MongoDB lifecycle + additive identity/session/MFA/passkey/audit collections).

## Confirmed Current Storage (`backend/app/infrastructure/database/mongo.py` & `app/database.py`)
Single MongoDB instance managed via `MongoDatabaseManager` (`connectTimeoutMS`, `serverSelectionTimeoutMS`, `maxPoolSize`, `minPoolSize`, graceful lifespan `close()`, and `get_db()` DI provider) with 12 legacy collections plus additive `files`, `idempotency_keys`, and 6 FEAT-004 identity/security collections:

| Collection | Purpose | Verified Indexes (`app/infrastructure/database/mongo.py:69-162`) | Ownership / Scope |
| --- | --- | --- | --- |
| `users` | Clients, workers, admins, credentials, MFA envelopes, OAuth links, skills/portfolio | `email` (unique), `normalized_email` (unique sparse), `google_id` (unique sparse), `(external_identities.provider, external_identities.provider_subject)` (unique sparse), `role`, `status`, `login_locked_until`, `(district, town)`, `average_rating` (-1) | User-owned; role-scoped |
| `auth_sessions` | Persistent stateful device sessions & opaque refresh token digests | `session_id` (unique), `user_id`, `token_family_id`, `refresh_token_digest` (unique sparse), `expires_at` (TTL `expireAfterSeconds=0`) | `user_id` owner; server-only digest |
| `auth_tokens` | Purpose/destination-bound HMAC-SHA256 one-time tokens (reset, magic, invite, OAuth/WebAuthn state, email change) | `token_hash` (unique), `(user_id, purpose)`, `expires_at` (TTL `expireAfterSeconds=0`) | Purpose/destination-bound atomic consumer |
| `auth_audit_logs` | Redacted authentication & security activity events | `(user_id, created_at -1)`, `(event_type, created_at -1)`, `expires_at` (TTL `expireAfterSeconds=0`) | User self-service & `ADMIN_ONLY` audit |
| `webauthn_credentials` | WebAuthn / FIDO2 passkey public keys & sign counters | `credential_id` (unique), `user_id` | `user_id` owner |
| `auth_rate_limits` | Atomic Mongo-backed rate-limit buckets | `bucket_key` (unique), `expires_at` (TTL `expireAfterSeconds=0`) | Endpoint/IP/target scoped |
| `auth_mfa_challenges` | Single-use MFA challenge JTI & attempt tracking | `jti` (unique), `expires_at` (TTL `expireAfterSeconds=0`) | Challenge `jti` / user bound |
| `tasks` | Service tasks & lifecycle state | `status`, `client_id`, `assigned_worker_id`, `category`, `district`, `created_at` (-1) | `client_id` owner + `assigned_worker_id` |
| `applications` | Worker bids/applications | `(task_id, worker_id)` (unique), `worker_id`, `client_id`, `status` | `worker_id` applicant / `client_id` task owner |
| `notifications` | User notifications | `user_id`, `read`, `created_at` (-1) | `user_id` scoped |
| `messages` | Task-scoped chat messages | `task_id`, `sender_id`, `created_at` | Task participants (`client_id` / `assigned_worker_id`) |
| `reviews` | Post-completion ratings | `(task_id, reviewer_id)` (unique), `reviewee_id` | Reviewer + reviewee |
| `tokens` | Magic links & reset tokens | `token` (unique), `email`, `expires_at` (TTL `expireAfterSeconds=0`) | Token holder |
| `job_otps` | Job start/complete OTPs | `(task_id, otp_type)`, `expires_at` (TTL `expireAfterSeconds=0`) | Task participants |
| `invoices` | Digital invoice records | `invoice_number` (unique), `task_id`, `client_id`, `worker_id` | Client + worker (no payment ledger yet) |
| `ai_predictions` | ML prediction logs & feedback | `prediction_type`, `created_at` (-1) | Platform / internal |
| `emergency_requests` | Emergency SOS dispatches | `client_id`, `status`, `created_at` (-1) | Client / admin |
| `audit_log` | Admin action audit trail | `admin_id`, `created_at` (-1) | Admin only |
| `files` | Private file authorization metadata (Inc 005) | `file_id`, `owner_id`, `task_id` | `owner_id`, `ADMIN`, or task participant |

## Planned Target Architecture & Deferred Decisions (FEAT-002+)
- **No secondary databases introduced during FEAT-001.** PostgreSQL (for ACID booking, tenant, and double-entry payment ledger), Redis (rate limits/session revocation/cache), and S3-compatible object storage (quarantined uploads) remain planned Architecture Decision Records (ADRs) for FEAT-002, FEAT-006, FEAT-011, and FEAT-014.
- **No multi-tenant `tenant_id` / `organization_id` fields exist yet** on `users`, `tasks`, or `applications` (assigned to FEAT-006).
