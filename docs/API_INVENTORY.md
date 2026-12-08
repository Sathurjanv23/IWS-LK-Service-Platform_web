# 05 | API inventory and contract standard

**Status:** Verified post-FEAT-002 inventory (`/api/v1` + legacy parity).

## Verified FastAPI Routers & Endpoints (`backend/app/bootstrap/app_factory.py` & `app/api/v1/router.py`)
| Router / Prefix | Source File | Key Endpoints | Auth / Role Dependency |
| --- | --- | --- | --- |
| `/api/v1` | `backend/app/api/v1/router.py` | `GET/PUT /api/v1/user/profile`, `GET /api/v1/tasks/available`, `POST /api/v1/tasks`, plus `/api/v1/*` mounts of all 12 domain routers | `get_actor_context`, `IdentityProfileService`, `TaskApplicationService`, `PaginationQuery` (`max 100`) |
| Health Probes | `backend/app/infrastructure/observability/health.py` | `GET /`, `GET /health`, `GET /health/live`, `GET /health/ready`, `GET /health/startup`, `GET /health/diagnostics` | Public probes (no secrets leaked); `/health/diagnostics` requires `ADMIN`/`SUPER_ADMIN` |
| File Endpoints | `backend/main.py` | `GET /uploads/profile-photos/{filename}`, `GET /uploads/private/{file_id}` | `get_current_user` (+ ownership/admin/task-participant on `/uploads/private/{file_id}`) |
| `/auth` | `backend/app/routes/auth_routes.py` | `POST /register`, `POST /verify-otp`, `POST /resend-otp`, `POST /login`, `GET /me`, `POST /send-magic-link`, `POST /verify-magic-link`, `POST /forgot-password`, `POST /reset-password`, `POST /admin/login`, `POST /admin/accept-invite`, `GET /google/url`, `GET /google/login`, `GET /google/callback` | Public for auth entrypoints (rate-limited via `slowapi`); `GET /me` requires `get_current_user` |
| `/user` | `backend/app/routes/user_routes.py` | `GET /profile`, `PUT /profile`, `POST /profile-photo`, `DELETE /profile-photo`, `PUT /change-password`, `GET /assigned-jobs`, `GET /dashboard/worker`, `GET /dashboard/client` | `get_current_user` |
| `/worker` | `backend/app/routes/worker_routes.py` | `GET/PUT /profile`, `POST /skills`, `DELETE /skills/{skill_name}`, `POST /portfolio`, `DELETE /portfolio/{item_id}`, `POST /certificates`, `PUT /availability`, `GET /dashboard`, `GET /jobs`, `GET /assigned-jobs`, `GET /applications`, `POST /tasks/{task_id}/apply`, `POST /jobs/{task_id}/progress`, `POST /jobs/{task_id}/request-completion`, `POST /jobs/{task_id}/dispute` | `WORKER` or `ADMIN` (`WORKER_OR_ADMIN`) |
| `/client` | `backend/app/routes/client_routes.py` | `GET /dashboard`, `GET/POST /tasks`, `GET /tasks/{task_id}/applications`, `PUT /applications/{application_id}/accept`, `PUT /applications/{application_id}/reject`, `GET /top-workers` | `CLIENT` / `get_current_user` |
| `/tasks` | `backend/app/routes/task_routes.py` | `POST /`, `GET /available`, `GET /`, `GET /my-tasks`, `GET/PUT/DELETE /{task_id}`, `PUT /{task_id}/cancel`, `PUT /{task_id}/confirm-completion`, `PUT /{task_id}/worker-complete`, `GET /{task_id}/applications`, `POST /{task_id}/otp/generate`, `POST /{task_id}/otp/verify`, `GET /{task_id}/invoice` | `get_current_user` + role/ownership checks |
| `/applications` | `backend/app/routes/application_routes.py` | `POST /`, `GET /my-applications`, `PUT /{application_id}/accept`, `PUT /{application_id}/reject` | `get_current_user` + role/ownership checks |
| `/notifications` | `backend/app/routes/notification_routes.py` | `GET /`, `PUT /{notification_id}/read`, `PUT /read-all`, `GET /unread-count` | `get_current_user` (user-scoped) |
| `/chat` | `backend/app/routes/chat_routes.py` | `POST /send`, `GET /{task_id}`, `POST /bot` | `get_current_user` (task participant check on task chat) |
| `/reviews` | `backend/app/routes/review_routes.py` | `POST /`, `GET /user/{user_id}`, `GET /task/{task_id}` | `get_current_user` |
| `/recommendations` | `backend/app/routes/recommendation_routes.py` | `GET /jobs`, `GET /top-workers` | `get_current_user` |
| `/ai` | `backend/app/routes/ai_routes.py` | `POST /task-understanding`, `POST /price-estimate`, `POST /worker-recommendations`, `GET /trust-score/{user_id}`, `POST /sentiment-analysis`, `GET /demand-forecast`, `GET /skill-recommendations`, `POST /emergency-match` | Public on NLP/pricing/forecast; `get_current_user` on recommendations/emergency |
| `/admin` | `backend/app/routes/admin_routes.py` | `GET /dashboard`, `GET /users`, `PUT /users/{user_id}/suspend`, `PUT /users/{user_id}/activate`, `GET /tasks`, `PUT /tasks/{task_id}/cancel`, `GET /applications`, `GET /reviews`, `GET /audit-log`, `GET /top-workers`, `GET /admins`, `POST /invite`, `PUT /admins/{admin_id}/role`, `PUT /admins/{admin_id}/status` | `ADMIN` / `SUPER_ADMIN` |

## Gaps vs Target Enterprise API Contract (Deferred to FEAT-002+)
- Routes are unversioned (`/auth/...` rather than `/api/v1/...`).
- No `/auth/refresh`, `/auth/logout` revocation, `/organizations/*`, `/bookings/*`, or `/payments/*` routes exist yet.
- `/health/ready` readiness probe checking MongoDB connectivity is not yet separated from liveness `/health`.
