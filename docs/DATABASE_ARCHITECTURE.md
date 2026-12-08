# 04 | Database architecture and data ownership

**Status:** Verified baseline inventory (FEAT-001 Increment 008).

## Confirmed Current Storage (`backend/app/database.py`)
Single MongoDB instance (`client = MongoClient(settings.MONGODB_URL)`, database `settings.DATABASE_NAME`, default `iws_db`) with 12 core collections + `files` metadata collection introduced in Increment 005:

| Collection | Purpose | Verified Indexes (`database.py:31-110`) | Ownership / Scope |
| --- | --- | --- | --- |
| `users` | Clients, workers, admins, skills, portfolio, certificates | `email` (unique), `role`, `status`, `(district, town)`, `average_rating` (-1) | User-owned; role-scoped |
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
