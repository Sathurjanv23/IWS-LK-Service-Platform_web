# Bounded Context Map & Dependency Matrix

## Context Classification
| Bounded Context | Status | Data Ownership (MongoDB Collections) | Module Location |
| --- | --- | --- | --- |
| Identity & Access | Implemented | `users`, `tokens` | `app/modules/identity/` |
| Worker Profiles | Implemented | `users` (worker subdocuments: `skills`, `portfolio`, `certificates`) | `app/modules/workers/` |
| Service Marketplace | Implemented | Read-only projection of `tasks`, `users` | `app/modules/marketplace/` |
| Jobs & Task Lifecycle | Implemented | `tasks`, `applications`, `job_otps`, `invoices`, `emergency_requests` | `app/modules/jobs/` |
| Notifications & Chat | Implemented | `notifications`, `messages` | `app/modules/notifications/` |
| Trust, Reviews & Files | Implemented | `reviews`, `files` | `app/modules/trust/` |
| Administration | Implemented | `audit_log` | `app/modules/administration/` |
| AI & Machine Learning | Implemented | `ai_predictions` + `.joblib` artifacts | `app/ml/` |
| Organizations / Tenancy | Planned (`FEAT-006`) | Future `organizations`, `memberships` | Not implemented |
| Booking & Slot Scheduling | Planned (`FEAT-011`) | Future `bookings` | Not implemented |
| Payments & Ledger | Planned (`FEAT-014`) | Future ledger tables | Not implemented |

## Legacy Cross-Collection Exceptions (Tracked for Incremental Migration)
- `worker_routes.py` & `client_routes.py` still share `users_collection`, `tasks_collection`, and `applications_collection` directly via legacy route modules; incremental migration moves write paths behind typed repository contracts (`Inc 007`–`008`).
